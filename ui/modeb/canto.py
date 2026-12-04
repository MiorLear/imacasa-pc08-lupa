"""Vista C (canto): perfil aparente de la hoja y medidas de arco y relieve local.

No es un modelo entrenado: es medición geométrica en píxeles (la ruta propuesta
para geometría). Los umbrales se fijan con familias de entrenamiento.
"""
import cv2
import numpy as np
from scipy.ndimage import median_filter, uniform_filter1d

WIDTH = 1376
HALF = 70        # semiventana vertical alrededor de la línea de la hoja (px)
BG_GAP = 42      # filas de fondo usadas por encima/debajo, separadas de la hoja


def normalize(rgb):
    h, w = rgb.shape[:2]
    s = WIDTH / w
    return cv2.resize(rgb, (WIDTH, round(h * s)), interpolation=cv2.INTER_AREA), s


def profile(rgb):
    """Devuelve dict con xs, y_top, y_bot (px de la imagen normalizada) o None."""
    g = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    h, w = g.shape
    # 1) Línea de la hoja: estructura horizontal delgada y oscura.
    bh = cv2.morphologyEx(g, cv2.MORPH_BLACKHAT, cv2.getStructuringElement(cv2.MORPH_RECT, (1, 31)))
    r0, r1 = int(.2 * h), int(.8 * h)
    col_max = bh[r0:r1].max(axis=0)
    col_arg = bh[r0:r1].argmax(axis=0) + r0
    on = col_max > 25
    # Tramo continuo más largo (cerrando huecos cortos).
    on = uniform_filter1d(on.astype(float), 31) > 0.3
    best, cur, start = (0, 0, 0), 0, 0
    for x in range(w):
        if on[x]:
            if cur == 0:
                start = x
            cur += 1
            if cur > best[0]:
                best = (cur, start, x)
        else:
            cur = 0
    if best[0] < 0.3 * w:
        return None
    x0, x1 = best[1], best[2]
    xs = np.arange(x0, x1 + 1)
    yc = col_arg[xs].astype(float)
    good = col_max[xs] > 25
    c = np.polyfit(xs[good], yc[good], 2) if good.sum() > 20 else np.polyfit(xs, yc, 1)
    center = np.polyval(c, xs)
    # 2) Fondo por columna interpolado entre filas encima y debajo de la hoja.
    y_top = np.full(len(xs), np.nan); y_bot = np.full(len(xs), np.nan)
    for k, x in enumerate(xs):
        cy = int(round(center[k]))
        a0, a1 = max(0, cy - HALF), max(1, cy - BG_GAP)
        b0, b1 = min(h - 1, cy + BG_GAP), min(h, cy + HALF)
        if a1 <= a0 or b1 <= b0:
            continue
        above, below = np.median(g[a0:a1, x]), np.median(g[b0:b1, x])
        rows = np.arange(a1, b0)
        bg = above + (below - above) * (rows - a1) / max(1, b0 - a1)
        obj = np.abs(g[a1:b0, x] - bg) > 18
        # Persistencia: al menos 4 filas seguidas, para no tomar textura del fondo.
        run = obj[:-3] & obj[1:-2] & obj[2:-1] & obj[3:]
        if run.any():
            idx = np.flatnonzero(run)
            y_top[k], y_bot[k] = rows[idx[0]], rows[idx[-1] + 3]
    ok = ~np.isnan(y_top)
    if ok.sum() < 0.5 * len(xs):
        return None
    y_top = np.interp(xs, xs[ok], y_top[ok]); y_bot = np.interp(xs, xs[ok], y_bot[ok])
    return dict(xs=xs, y_top=y_top, y_bot=y_bot)


def measures(p):
    """Medidas sobre el borde superior del cuerpo de la hoja (sin espiga).

    arc: flecha (sagitta) de una parábola ajustada al borde suavizado a gran
         escala entre el 15 % y el 80 % de la longitud. Un afinamiento uniforme
         hacia la punta no tiene curvatura; un arco longitudinal sí.
    bump: elevación local del borde respecto a su versión de gran escala.
    """
    n_all = len(p['xs'])
    n_body = int(0.80 * n_all)
    xs, yt = p['xs'][:n_body], p['y_top'][:n_body]
    yts = median_filter(yt, size=15, mode='nearest')
    large = median_filter(yts, size=241, mode='nearest')
    i0 = int(0.15 * n_all)
    xf = xs[i0:].astype(float); xm = xf.mean()
    c = np.polyfit((xf - xm) / 1000, large[i0:], 2)
    q = np.polyval(c, (xs.astype(float) - xm) / 1000)
    L = (xf[-1] - xf[0]) / 1000
    sag = float(c[0] * L * L / 4)                     # >0: el centro sube (imagen: y menor)
    chord = np.interp(xs, [xf[0], xf[-1]], [q[i0], q[-1]])
    arc = np.where(np.arange(n_body) >= i0, chord - q, 0.0)
    local = uniform_filter1d(large - yts, 15)
    return dict(arc=arc, bump=local, arc_max=sag, bump_max=float(local.max()), support=(0.0, 0.0))


def boxes(p, m, arc_thr, bump_thr):
    """Cajas [x0,y0,x1,y1,label,score] a partir de las medidas y los umbrales."""
    n_body = len(m['arc'])
    xs, yt, yb = p['xs'][:n_body], p['y_top'][:n_body], p['y_bot'][:n_body]
    out = []
    if m['arc_max'] >= arc_thr:
        sel = m['arc'] >= 0.25 * m['arc_max']
        if sel.any():
            i0, i1 = np.flatnonzero(sel)[[0, -1]]
            i0 = min(i0, int(0.05 * len(xs)))  # el arco arranca en el apoyo de la punta
            out.append([int(xs[i0]), int(yt[i0:i1 + 1].min() - 4), int(xs[i1]), int(yb[i0:i1 + 1].max() + 4),
                        'ENCONCHADO', float(m['arc_max'])])
    if m['bump_max'] >= bump_thr:
        k = int(np.argmax(m['bump']))
        sel = m['bump'] >= 0.35 * m['bump_max']
        lab = np.cumsum(np.r_[0, np.diff(sel.astype(int)) != 0])
        run = np.flatnonzero((lab == lab[k]) & sel)
        i0, i1 = run[0], run[-1]
        out.append([int(xs[i0]) - 6, int(yt[i0:i1 + 1].min() - 6), int(xs[i1]) + 6, int(yb[i0:i1 + 1].max() + 6),
                    'AMPOLLADA', float(m['bump_max'])])
    return out
