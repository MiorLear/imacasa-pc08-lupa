"""Descriptores por parche (vista S) para detección y localización (modo b)."""
import cv2
import numpy as np

from .blade import blade_mask_s, blade_only, normalize

TILE = 64
STRIDE = 32
MIN_COVER = 0.4
FEATURE_VERSION = 'pc08-tiles-0.2'
ERODE = 6
SHOULDER = 40


def _maps(rgb):
    lab = cv2.cvtColor(rgb.astype(np.float32) / 255, cv2.COLOR_RGB2LAB)
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    g = gray.astype(np.float32)
    maps = {'L': lab[:, :, 0], 'a': lab[:, :, 1], 'b': lab[:, :, 2],
            'chroma': np.hypot(lab[:, :, 1], lab[:, :, 2])}
    for k in (7, 15, 31):
        se = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
        maps[f'bh{k}'] = cv2.morphologyEx(gray, cv2.MORPH_BLACKHAT, se).astype(np.float32)
    maps['th15'] = cv2.morphologyEx(gray, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))).astype(np.float32)
    maps['hp2'] = np.abs(g - cv2.GaussianBlur(g, (0, 0), 2))
    maps['hp6'] = np.abs(g - cv2.GaussianBlur(g, (0, 0), 6))
    gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)
    maps['grad'] = cv2.magnitude(gx, gy)
    # Estructura: el pulido normal es horizontal; golpes, huellas y mal pulido
    # rompen esa dirección. Coherencia y fracción vertical del tensor.
    jxx = cv2.GaussianBlur(gx * gx, (0, 0), 3)
    jyy = cv2.GaussianBlur(gy * gy, (0, 0), 3)
    jxy = cv2.GaussianBlur(gx * gy, (0, 0), 3)
    tr = jxx + jyy + 1e-6
    maps['coh'] = np.sqrt((jxx - jyy) ** 2 + 4 * jxy ** 2) / tr
    maps['vert'] = jxx / tr  # gradiente horizontal = vetas verticales
    maps['lap'] = np.abs(cv2.Laplacian(g, cv2.CV_32F))
    return maps


STATS = {'L': ('mean', 'std'), 'a': ('mean',), 'b': ('mean',), 'chroma': ('mean', 'p95'),
         'bh7': ('mean', 'p95'), 'bh15': ('mean', 'p95'), 'bh31': ('mean', 'p95'), 'th15': ('mean', 'p95'),
         'hp2': ('mean', 'p95'), 'hp6': ('mean', 'p95'), 'grad': ('mean', 'p95'),
         'coh': ('mean',), 'vert': ('mean',), 'lap': ('mean', 'p95')}
NAMES = [f'{k}_{s}' for k, ss in STATS.items() for s in ss]


def tiles_for_image(image_rgb):
    """Devuelve rgb normalizada, máscara, cajas de parche [x0,y0,x1,y1] y matriz de descriptores.

    Columnas: absolutos + relativos (menos la mediana de los parches de la misma
    hoja) + posición vertical relativa dentro de la hoja (0 lomo, 1 filo).
    """
    rgb, scale = normalize(image_rgb)
    mask = blade_only(blade_mask_s(rgb))
    h, w = mask.shape
    # El borde de la pieza (punta, hombro del talón) responde fuerte a todos los
    # filtros sin ser defecto: se describen solo píxeles a ERODE px del contorno y
    # se deja un margen al final del cuerpo, donde la hoja se une a la espiga.
    inner = cv2.erode(mask.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * ERODE + 1, 2 * ERODE + 1))).astype(bool)
    xs_m = np.flatnonzero(mask.any(axis=0))
    if len(xs_m):
        inner[:, max(0, xs_m[-1] - SHOULDER):] = False
    maps = _maps(rgb)
    ys_any = np.flatnonzero(mask.any(axis=1))
    boxes, rows, ypos = [], [], []
    if len(ys_any) == 0:
        return rgb, scale, mask, np.zeros((0, 4), int), np.zeros((0, 3 * len(NAMES) + 1))
    col_top = np.where(mask.any(axis=0), mask.argmax(axis=0), -1)
    col_bot = np.where(mask.any(axis=0), h - 1 - mask[::-1].argmax(axis=0), -1)
    for y in range(0, h - TILE + 1, STRIDE):
        for x in range(0, w - TILE + 1, STRIDE):
            if mask[y:y + TILE, x:x + TILE].mean() < MIN_COVER:
                continue
            m = inner[y:y + TILE, x:x + TILE]
            if m.sum() < 0.15 * TILE * TILE:
                continue
            vals = []
            for k, ss in STATS.items():
                v = maps[k][y:y + TILE, x:x + TILE][m]
                for s in ss:
                    vals.append(v.mean() if s == 'mean' else v.std() if s == 'std' else np.percentile(v, 95))
            cx = x + TILE // 2
            t, b = col_top[cx], col_bot[cx]
            yp = ((y + TILE / 2) - t) / max(1, b - t) if t >= 0 else 0.5
            boxes.append([x, y, x + TILE, y + TILE]); rows.append(vals); ypos.append(yp)
    x = np.array(rows, np.float64)
    med = np.median(x, axis=0, keepdims=True)
    rel = x - med
    mad = np.median(np.abs(rel), axis=0, keepdims=True) * 1.4826 + 1e-6
    relz = np.clip(rel / mad, -50, 50)
    feats = np.hstack([x, rel, relz, np.array(ypos)[:, None]])
    return rgb, scale, mask, np.array(boxes, int), feats


FEATURE_NAMES = NAMES + ['rel_' + n for n in NAMES] + ['z_' + n for n in NAMES] + ['ypos']
N = len(NAMES)
FEATURE_SETS = {
    'abs_rel': list(range(0, 2 * N)) + [3 * N],
    'rel': list(range(N, 2 * N)) + [3 * N],
    'relz': list(range(2 * N, 3 * N)) + [3 * N],
    'rel_relz': list(range(N, 3 * N)) + [3 * N],
}
