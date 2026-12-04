"""Inferencia del modo (b): imagen RGB -> respuesta con el contrato de /predict.

Pipeline:
  1. Vista: clasificador global S/C (view.py).
  2. S (superficie): hoja segmentada -> parches 64x64 -> probabilidad de defecto
     por parche -> cabeza de imagen sobre la distribución de parches -> veredicto;
     las cajas son las regiones conexas de parches calientes.
  3. C (canto): perfil del borde superior -> flecha del arco y relieve local ->
     veredicto por umbral; cajas en el tramo del arco o del bulto.
  4. Cajas de vuelta a píxeles de la imagen recibida, en formato [x, y, w, h].

`confidence` es el margen respecto al umbral de decisión reescalado a 0.5-1.0;
no es una probabilidad calibrada (pocos datos y sintéticos).
"""
import json
from pathlib import Path

import cv2
import joblib
import numpy as np

from .canto import boxes as canto_boxes
from .canto import measures, profile
from .canto import normalize as canto_normalize
from .features import FEATURE_VERSION, TILE, tiles_for_image
from .view import VIEW_VERSION, view_features

MODE = 'b'


def aggregate(shape, tile_boxes, scores):
    """Descriptores de imagen a partir de las puntuaciones de sus parches."""
    s = np.sort(scores)[::-1] if len(scores) else np.zeros(1)
    hot = np.zeros(shape, np.uint8)
    for b, v in zip(tile_boxes, scores):
        if v >= 0.8:
            hot[b[1]:b[3], b[0]:b[2]] = 1
    n, _, st, _ = cv2.connectedComponentsWithStats(hot, 8)
    largest = st[1:, cv2.CC_STAT_AREA].max() / (TILE * TILE) if n > 1 else 0.0
    return [s[0], s[:3].mean(), s[:5].mean(), (s >= 0.5).mean(), (s >= 0.8).mean(), (s >= 0.9).sum(), np.log1p(largest)]


def hot_regions(tile_boxes, scores, shape, thr):
    """Regiones conexas de parches con puntuación >= thr: [x0, y0, x1, y1, score]."""
    hot = np.zeros(shape, np.uint8)
    for b, s in zip(tile_boxes, scores):
        if s >= thr:
            hot[b[1]:b[3], b[0]:b[2]] = 1
    n, lab, stats, _ = cv2.connectedComponentsWithStats(hot, 8)
    out = []
    for i in range(1, n):
        x, y, w, h, _ = stats[i]
        inside = [s for b, s in zip(tile_boxes, scores) if s >= thr and lab[(b[1] + b[3]) // 2, (b[0] + b[2]) // 2] == i]
        out.append([int(x), int(y), int(x + w), int(y + h), float(max(inside) if inside else thr)])
    return out


def margin_confidence(value, threshold):
    """0.5 en el umbral, 1.0 en el extremo (value en [0, 1])."""
    if value >= threshold:
        return 0.5 + 0.5 * (value - threshold) / max(1e-6, 1 - threshold)
    return 0.5 + 0.5 * (threshold - value) / max(1e-6, threshold)


def to_xywh(box, scale, size):
    """[x0,y0,x1,y1] en la imagen normalizada -> [x,y,w,h] en la imagen recibida."""
    w, h = size
    x0, y0 = max(0, round(box[0] / scale)), max(0, round(box[1] / scale))
    x1, y1 = min(w, round(box[2] / scale)), min(h, round(box[3] / scale))
    return [int(x0), int(y0), int(max(1, x1 - x0)), int(max(1, y1 - y0))]


class Predictor:
    """Paquete de modelos versionado (manifest.json + artefactos con sha256)."""

    def __init__(self, root):
        self.root = Path(root)
        self.manifest = json.loads((self.root / 'manifest.json').read_text(encoding='utf-8'))
        self.s = joblib.load(self.root / 'model_S.joblib')
        self.c = json.loads((self.root / 'model_C.json').read_text(encoding='utf-8'))
        self.view = joblib.load(self.root / 'model_view.joblib')
        if self.s['feature_version'] != FEATURE_VERSION:
            raise ValueError(f"model_S usa {self.s['feature_version']}, el código {FEATURE_VERSION}")
        if self.manifest['view_version'] != VIEW_VERSION:
            raise ValueError('model_view no coincide con el código de vista')

    @property
    def version(self):
        return self.manifest['version']

    def detect_view(self, rgb):
        p = float(self.view.predict_proba(view_features(rgb)[None])[0, 1])
        return ('C' if p >= 0.5 else 'S'), p

    def predict(self, rgb, view=None):
        """rgb: arreglo HxWx3 uint8 ya orientado. Devuelve el contrato sin inference_ms."""
        size = [int(rgb.shape[1]), int(rgb.shape[0])]
        p_c = None
        if view is None:
            view, p_c = self.detect_view(rgb)
        out = self._surface(rgb, size) if view == 'S' else self._canto(rgb, size)
        out['view'] = view
        out['view_confidence'] = None if p_c is None else round(max(p_c, 1 - p_c), 4)
        return out

    def _result(self, defect, confidence, dets, size):
        return {'verdict': 'DEFECTO' if defect else 'OK', 'confidence': round(float(min(1.0, max(0.0, confidence))), 4),
                'mode': MODE, 'detections': dets if defect else [], 'image_size': size}

    def _surface(self, rgb, size):
        b = self.s
        _, scale, mask, tiles, feats = tiles_for_image(rgb)
        if len(tiles) == 0:
            # Sin hoja segmentada no hay evidencia; se responde OK con confianza mínima.
            return self._result(False, 0.5, [], size)
        scores = b['detector'].predict_proba(feats[:, b['columns']])[:, 1]
        p = float(b['image_head'].predict_proba(np.array([aggregate(mask.shape, tiles, scores)]))[0, 1])
        thr = b['image_threshold']
        defect = p >= thr
        regions = hot_regions(tiles, scores, mask.shape, b['box_threshold']) if defect else []
        if defect and not regions:
            k = int(np.argmax(scores))
            regions = [[*map(int, tiles[k]), float(scores[k])]]
        dets = [{'bbox': to_xywh(r, scale, size), 'score': round(float(r[4]), 4)} for r in sorted(regions, key=lambda r: -r[4])]
        return self._result(defect, margin_confidence(p, thr), dets, size)

    def _canto(self, rgb, size):
        n, scale = canto_normalize(rgb)
        p = profile(n)
        if p is None:
            return self._result(False, 0.5, [], size)
        m = measures(p)
        at, bt = self.c['arc_threshold_px'], self.c['bump_threshold_px']
        found = canto_boxes(p, m, at, bt)
        ratio = max(m['arc_max'] / at, m['bump_max'] / bt)
        # Razón medida/umbral llevada a [0, 1] con el umbral en 0.5.
        r01 = min(1.0, max(0.0, ratio / 2))
        dets = [{'bbox': to_xywh(f, scale, size), 'score': round(min(1.0, 0.5 * f[5] / (at if f[4] == 'ENCONCHADO' else bt)), 4)}
                for f in found]
        return self._result(bool(found), margin_confidence(r01, 0.5), dets, size)
