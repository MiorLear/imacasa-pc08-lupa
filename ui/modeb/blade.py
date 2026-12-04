"""Segmentación de la hoja (vista S) sin etiquetas: fondo uniforme vs. pieza."""
import cv2
import numpy as np

WIDTH = 1376


def normalize(image_rgb):
    """Escala a ancho fijo (conserva proporción)."""
    h, w = image_rgb.shape[:2]
    s = WIDTH / w
    return cv2.resize(image_rgb, (WIDTH, round(h * s)), interpolation=cv2.INTER_AREA), s


def blade_mask_s(rgb):
    """Máscara de la hoja en vista superior.

    Modela el fondo con una superficie suave (blur grande del borde hacia dentro)
    y marca como pieza lo que se aparta en Lab o en textura; conserva el mayor
    componente y rellena huecos para no perder defectos oscuros o coloreados.
    """
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    h, w = lab.shape[:2]
    # Fondo: estimado por mediana muy grande en baja resolución (la hoja es delgada).
    small = cv2.resize(lab, (w // 8, h // 8), interpolation=cv2.INTER_AREA)
    bg = np.stack([cv2.medianBlur(np.ascontiguousarray(small[:, :, c]).astype(np.uint8), 31) for c in range(3)], 2).astype(np.float32)
    bg = cv2.resize(bg, (w, h), interpolation=cv2.INTER_LINEAR)
    diff = np.linalg.norm((lab - bg) * np.array([1.0, 1.5, 1.5]), axis=2)
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    edges = cv2.Canny(cv2.GaussianBlur(gray, (5, 5), 0), 30, 90)
    edges = cv2.dilate(edges, np.ones((5, 5), np.uint8))
    t = max(12.0, cv2.threshold(np.clip(diff, 0, 255).astype(np.uint8), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[0])
    m = ((diff > t) | (edges > 0)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (41, 41)))
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    n, cc, stats, _ = cv2.connectedComponentsWithStats(m, 8)
    if n <= 1:
        return np.zeros((h, w), bool)
    areas = stats[1:, cv2.CC_STAT_AREA]
    keep = 1 + np.flatnonzero(areas >= 0.05 * areas.max())
    m = np.isin(cc, keep)
    # Hoja horizontal: en cada columna, todo lo que está entre el borde superior
    # (lomo) y el inferior (filo) es pieza. Así zonas parecidas al fondo (reflejos,
    # quemado, defectos) no quedan fuera aunque toquen el contorno.
    out = np.zeros((h, w), bool)
    cols = np.flatnonzero(m.any(axis=0))
    tops = np.array([np.flatnonzero(m[:, x])[0] for x in cols], float)
    bots = np.array([np.flatnonzero(m[:, x])[-1] for x in cols], float)
    # El lomo es casi recto: se ajusta una recta robusta al borde superior de la
    # hoja (sin la espiga) y se completan las columnas donde el borde no se vio.
    span = cols[-1] - cols[0]
    body = cols < cols[0] + 0.83 * span
    line = None
    if body.sum() > 50:
        xs, ys = cols[body].astype(float), tops[body]
        # Envolvente superior: se reajusta con los puntos por encima de la recta,
        # porque cuando el lomo no se detecta el borde visto cae más abajo (bisel).
        keep = np.ones(len(xs), bool)
        for _ in range(8):
            a, b = np.polyfit(xs[keep], ys[keep], 1)
            r = ys - (a * xs + b)
            new_keep = r <= 2.0
            if new_keep.sum() < 0.15 * len(xs) or (new_keep == keep).all():
                break
            keep = new_keep
        line = (a, b)
    for x, t, bt, inb in zip(cols, tops, bots, body):
        if line is not None and inb:
            t = min(t, line[0] * x + line[1])
        out[int(max(0, t)):int(bt) + 1, x] = True
    out = cv2.morphologyEx(out.astype(np.uint8), cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))).astype(bool)
    return out


def blade_only(mask, tang_fraction=0.17):
    """Quita la espiga (extremo derecho) para no evaluar las perforaciones."""
    ys, xs = np.where(mask)
    if len(xs) == 0:
        return mask
    x0, x1 = xs.min(), xs.max()
    cut = x1 - round((x1 - x0) * tang_fraction)
    out = mask.copy()
    out[:, cut:] = False
    return out
