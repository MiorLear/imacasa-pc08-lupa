"""Vistas intermedias del modo (b) para mostrar en la UI qué filtros se aplicaron.

No cambia el contrato de /predict: recalcula las mismas etapas que `infer.py`
(segmentación, parches, mapas de filtro, perfil del canto) y las devuelve como
imágenes JPEG en base64, listas para un <img src="data:...">.
"""
import base64

import cv2
import numpy as np

from .canto import boxes as canto_boxes
from .canto import measures, profile
from .canto import normalize as canto_normalize
from .features import _maps, tiles_for_image

MAX_W = 960
RED = (229, 72, 43)
CYAN = (34, 190, 230)

# Mapas de la vista S que se muestran (clave en _maps, título, lectura).
SURFACE_MAPS = [
    ('bh15', 'Black-hat 15 px', 'Resalta zonas más oscuras que su entorno: golpes, huellas y picaduras.'),
    ('th15', 'Top-hat 15 px', 'Resalta zonas más claras que su entorno: rayas brillantes y rebabas.'),
    ('hp6', 'Paso alto (σ 6)', 'Textura fina que queda al quitar la iluminación de fondo.'),
    ('grad', 'Gradiente (Sobel)', 'Intensidad de bordes; un golpe corta el pulido con bordes nuevos.'),
    ('vert', 'Dirección del pulido', 'Fracción de vetas verticales; el pulido normal es horizontal.'),
    ('chroma', 'Croma (color)', 'Saturación de color; detecta quemado o manchas de óxido.'),
]


def _jpeg(rgb, quality=82):
    h, w = rgb.shape[:2]
    if w > MAX_W:
        rgb = cv2.resize(rgb, (MAX_W, round(h * MAX_W / w)), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode('.jpg', cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, quality])
    return 'data:image/jpeg;base64,' + base64.b64encode(buf.tobytes()).decode()


def _heat(values, mask=None, cmap=cv2.COLORMAP_INFERNO):
    """Mapa escalar -> color, estirado entre los percentiles 1 y 99 dentro de la hoja."""
    v = values.astype(np.float32)
    ref = v[mask] if mask is not None and mask.any() else v
    lo, hi = np.percentile(ref, 1), np.percentile(ref, 99)
    u8 = (np.clip((v - lo) / max(1e-6, hi - lo), 0, 1) * 255).astype(np.uint8)
    col = cv2.cvtColor(cv2.applyColorMap(u8, cmap), cv2.COLOR_BGR2RGB)
    if mask is not None:
        col[~mask] = (col[~mask] * 0.25).astype(np.uint8)
    return col


def _boxes(rgb, boxes, color=RED, labels=None):
    out = rgb.copy()
    lw = max(2, out.shape[1] // 400)
    for i, b in enumerate(boxes):
        x0, y0, x1, y1 = map(int, b[:4])
        cv2.rectangle(out, (x0, y0), (x1, y1), color, lw)
        tag = labels[i] if labels else f'R{i + 1}'
        if tag:
            # Etiquetas alternas arriba/abajo de la caja para que no se encimen.
            fs, th = min(0.9, 0.35 * lw), max(1, lw - 1)
            ty = max(16, y0 - 8) if i % 2 == 0 else min(out.shape[0] - 6, y1 + 22)
            cv2.putText(out, tag, (x0, ty), cv2.FONT_HERSHEY_SIMPLEX, fs, color, th, cv2.LINE_AA)
    return out


def _panel(key, title, desc, rgb):
    return {'key': key, 'title': title, 'desc': desc, 'image': _jpeg(rgb)}


def surface(rgb, predictor):
    b = predictor.s
    n, _, mask, tiles, feats = tiles_for_image(rgb)
    panels = [_panel('original', 'Original normalizada', 'Imagen recibida, reescalada al ancho de trabajo del modelo.', n)]
    if len(tiles) == 0:
        panels.append(_panel('segmentacion', 'Segmentación de la hoja', 'No se encontró la hoja; no hay parches que evaluar.', n))
        return panels
    over = n.copy()
    over[mask] = (0.55 * over[mask] + 0.45 * np.array(CYAN)).astype(np.uint8)
    cnts, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(over, cnts, -1, CYAN, 2)
    panels.append(_panel('segmentacion', 'Segmentación de la hoja',
                         'Máscara de la hoja sin la espiga; solo esta zona se analiza.', over))
    scores = b['detector'].predict_proba(feats[:, b['columns']])[:, 1]
    prob = np.zeros(mask.shape, np.float32)
    for t, s in zip(tiles, scores):
        sub = prob[t[1]:t[3], t[0]:t[2]]
        np.maximum(sub, s, out=sub)
    heat = cv2.cvtColor(cv2.applyColorMap((prob * 255).astype(np.uint8), cv2.COLORMAP_TURBO), cv2.COLOR_BGR2RGB)
    mix = n.copy()
    mix[mask] = (0.45 * n[mask] + 0.55 * heat[mask]).astype(np.uint8)
    hot = [t for t, s in zip(tiles, scores) if s >= b['box_threshold']]
    mix = _boxes(mix, hot, color=(255, 255, 255), labels=[''] * len(hot))
    panels.append(_panel('parches', f'Probabilidad por parche ({len(tiles)} parches 64×64)',
                         f'Azul = normal, rojo = sospechoso. Recuadros blancos: parches sobre el umbral de caja '
                         f'({b["box_threshold"]:.2f}). Máximo {scores.max():.2f}.', mix))
    maps = _maps(n)
    for key, title, desc in SURFACE_MAPS:
        panels.append(_panel(key, title, desc, _heat(maps[key], mask)))
    return panels


def canto(rgb, predictor):
    n, _ = canto_normalize(rgb)
    panels = [_panel('original', 'Original normalizada', 'Imagen recibida, reescalada al ancho de trabajo del canto.', n)]
    g = cv2.cvtColor(n, cv2.COLOR_RGB2GRAY)
    bh = cv2.morphologyEx(g, cv2.MORPH_BLACKHAT, cv2.getStructuringElement(cv2.MORPH_RECT, (1, 31)))
    panels.append(_panel('bh_linea', 'Black-hat vertical 1×31', 'Estructura horizontal delgada y oscura: ubica la línea de la hoja.',
                         _heat(bh.astype(np.float32))))
    p = profile(n)
    if p is None:
        panels.append(_panel('perfil', 'Perfil del borde', 'No se encontró un perfil continuo de la hoja.', n))
        return panels
    m = measures(p)
    at, bt = predictor.c['arc_threshold_px'], predictor.c['bump_threshold_px']
    over = n.copy()
    pts_t = np.stack([p['xs'], p['y_top']], 1).astype(np.int32)
    pts_b = np.stack([p['xs'], p['y_bot']], 1).astype(np.int32)
    cv2.polylines(over, [pts_t], False, CYAN, 2, cv2.LINE_AA)
    cv2.polylines(over, [pts_b], False, (250, 204, 21), 2, cv2.LINE_AA)
    found = canto_boxes(p, m, at, bt)
    over = _boxes(over, found, labels=[f[4].lower() for f in found])
    panels.append(_panel('perfil', 'Perfil del borde',
                         'Cian: borde superior medido columna a columna. Amarillo: borde inferior. Rojo: tramo fuera de tolerancia.', over))
    panels.append(_panel('medidas', 'Arco y relieve vs umbral',
                         f'Flecha del arco {m["arc_max"]:.1f} px (umbral {at:.1f}) · relieve local {m["bump_max"]:.1f} px (umbral {bt:.1f}).',
                         _chart(m, at, bt)))
    return panels


def _chart(m, at, bt, w=900, h=320):
    """Gráfico simple de las curvas de arco y relieve a lo largo de la hoja."""
    img = np.full((h, w, 3), 250, np.uint8)
    pad = 36
    arc, bump = np.asarray(m['arc']), np.asarray(m['bump'])
    top = max(at, bt, float(arc.max(initial=0)), float(bump.max(initial=0))) * 1.25 or 1
    bottom = min(0.0, float(arc.min(initial=0)), float(bump.min(initial=0)))

    def y(v):
        return int(h - pad - (v - bottom) / (top - bottom) * (h - 2 * pad))

    def x(i, nn):
        return int(pad + i / max(1, nn - 1) * (w - 2 * pad))

    cv2.line(img, (pad, y(0)), (w - pad, y(0)), (180, 180, 180), 1)
    for thr, col, name, lx in ((at, (11, 31, 68), 'umbral arco', pad + 8), (bt, (200, 80, 30), 'umbral relieve', w - pad - 130)):
        cv2.line(img, (pad, y(thr)), (w - pad, y(thr)), col, 1, cv2.LINE_AA)
        cv2.putText(img, name, (lx, y(thr) - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.45, col, 1, cv2.LINE_AA)
    cv2.putText(img, 'arco', (pad + 8, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (11, 31, 68), 2, cv2.LINE_AA)
    cv2.putText(img, 'relieve local', (pad + 70, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 80, 30), 2, cv2.LINE_AA)
    for series, col in ((arc, (11, 31, 68)), (bump, (200, 80, 30))):
        pts = np.array([[x(i, len(series)), y(v)] for i, v in enumerate(series)], np.int32)
        cv2.polylines(img, [pts], False, col, 2, cv2.LINE_AA)
    cv2.putText(img, 'posicion a lo largo de la hoja', (w // 2 - 120, h - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (90, 90, 90), 1, cv2.LINE_AA)
    cv2.putText(img, 'px', (6, pad), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (90, 90, 90), 1, cv2.LINE_AA)
    return img


def explain(rgb, view, predictor):
    """rgb HxWx3 uint8 -> lista de paneles {key, title, desc, image}."""
    return surface(rgb, predictor) if view == 'S' else canto(rgb, predictor)
