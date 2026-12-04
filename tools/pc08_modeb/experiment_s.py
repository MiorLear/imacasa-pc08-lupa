"""Experimento modo (b) vista S: veredicto OK/DEFECTO + cajas, por parches.

Partición bloqueada ANTES de entrenar (familias completas del lote 4):
  prueba S = sg_s12, sg_s13. El resto es entrenamiento; la selección de modelo y
  de umbral se hace solo con validación cruzada leave-one-family-out.
Las cajas de referencia son las anotaciones propuestas por el generador
(revisadas visualmente por el equipo para el lote 4); no son ground truth de planta.
"""
import argparse
import hashlib
import json
import sys
import time
import unicodedata
from pathlib import Path

import cv2
import joblib
import numpy as np
from PIL import Image, ImageDraw, ImageOps
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.neighbors import NearestNeighbors
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ui"))
from modeb.features import FEATURE_NAMES, FEATURE_SETS, FEATURE_VERSION, TILE, tiles_for_image  # noqa: E402

SEED = 1729
TEST_GROUPS = ['sg_s12', 'sg_s13']
CLASSES = ['GOLPE', 'HUELLA', 'PORO', 'ONDULADO_LOMO', 'MAL_PULIDO', 'QUEMADA']


def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFD', s.casefold()) if unicodedata.category(c) != 'Mn')


def code(label):
    v = norm(label)
    for p, c in [('golpe', 'GOLPE'), ('huella', 'HUELLA'), ('poro', 'PORO'), ('ondulado', 'ONDULADO_LOMO'),
                 ('mal pulido', 'MAL_PULIDO'), ('hoja ampollada/quemada', 'QUEMADA'), ('quemad', 'QUEMADA')]:
        if v.startswith(p):
            return c
    return None


def iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0])); iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / u if u else 0.0


def inter(a, b):
    return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))


def make_model(kind):
    if kind == 'logistic':
        return make_pipeline(StandardScaler(), LogisticRegression(C=0.3, class_weight='balanced', max_iter=4000, random_state=SEED))
    if kind == 'rf':
        return RandomForestClassifier(n_estimators=400, min_samples_leaf=3, class_weight='balanced_subsample',
                                      max_features='sqrt', n_jobs=-1, random_state=SEED)
    if kind == 'hgb':
        return HistGradientBoostingClassifier(max_depth=4, learning_rate=0.06, max_iter=300, l2_regularization=1.0,
                                              class_weight='balanced', random_state=SEED)
    raise ValueError(kind)


class KnnAnomaly:
    """Distancia media a los k parches normales más cercanos (solo OK para ajustar)."""

    def __init__(self, k=5):
        self.k = k

    def fit(self, x, y):
        normal = x[y == 0]
        self.scaler = StandardScaler().fit(normal)
        self.nn = NearestNeighbors(n_neighbors=self.k).fit(self.scaler.transform(normal))
        d, _ = self.nn.kneighbors(self.scaler.transform(normal))
        self.ref = np.percentile(d.mean(axis=1), [50, 99.5])
        return self

    def predict_proba(self, x):
        d, _ = self.nn.kneighbors(self.scaler.transform(x))
        s = (d.mean(axis=1) - self.ref[0]) / max(1e-6, self.ref[1] - self.ref[0])
        p = 1 / (1 + np.exp(-4 * (s - 1)))
        return np.stack([1 - p, p], 1)


def fit(kind, x, y):
    if kind == 'knn':
        return KnnAnomaly().fit(x, y)
    return make_model(kind).fit(x, y)


def score_map(shape, boxes, scores):
    acc = np.zeros(shape, np.float32); cnt = np.zeros(shape, np.float32)
    for (x0, y0, x1, y1), s in zip(boxes, scores):
        acc[y0:y1, x0:x1] += s; cnt[y0:y1, x0:x1] += 1
    return np.where(cnt > 0, acc / np.maximum(cnt, 1), 0)


def predict_boxes(boxes, scores, shape, thr, min_tiles=1):
    """Agrupa parches sobre el umbral en regiones y devuelve cajas [x0,y0,x1,y1,score]."""
    hot = np.zeros(shape, np.uint8)
    for b, s in zip(boxes, scores):
        if s >= thr:
            hot[b[1]:b[3], b[0]:b[2]] = 1
    n, lab, stats, _ = cv2.connectedComponentsWithStats(hot, 8)
    out = []
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        if area < min_tiles * TILE * TILE * 0.99:
            continue
        inside = [s for b, s in zip(boxes, scores) if s >= thr and lab[(b[1] + b[3]) // 2, (b[0] + b[2]) // 2] == i]
        out.append([int(x), int(y), int(x + w), int(y + h), float(max(inside) if inside else thr)])
    return out


def load(dataset):
    manifest = json.loads((dataset / 'manifest.json').read_text(encoding='utf-8'))
    ann = {}
    for a in manifest.get('proposed_annotations', []):
        ann.setdefault(a['id'], []).extend(a['regions'])
    items = []
    for r in manifest['images']:
        if r['view'] != 'S':
            continue
        labels = [code(l) for l in r['labels'] if norm(l) != 'ok']
        with Image.open(dataset / r['file']) as im:
            arr = np.asarray(ImageOps.exif_transpose(im).convert('RGB'))
        rgb, scale, mask, boxes, feats = tiles_for_image(arr)
        gt = []
        for reg in ann.get(r['id'], []):
            c = code(reg['label'])
            gt.append([*(round(v * scale) for v in reg['bbox_xyxy']), c])
        items.append(dict(id=r['id'], group=r['split_group'], labels=sorted(set(labels)), defect=bool(labels),
                          annotated=bool(gt) or not labels, gt=gt, rgb=rgb, mask=mask, boxes=boxes, x=feats))
    return manifest, items


def tile_labels(item):
    """1 = defecto, 0 = normal, -1 = ignorar (solape parcial o defecto sin caja)."""
    n = len(item['boxes'])
    if not item['defect']:
        return np.zeros(n, int), np.full(n, '', object)
    if not item['gt']:
        return np.full(n, -1), np.full(n, '', object)
    y = np.zeros(n, int); cls = np.full(n, '', object)
    area = TILE * TILE
    for i, b in enumerate(item['boxes']):
        best = 0; bc = ''
        for g in item['gt']:
            it = inter(b, g[:4]); garea = max(1, (g[2] - g[0]) * (g[3] - g[1]))
            frac = max(it / area, it / garea)
            if frac > best:
                best, bc = frac, g[4]
        if best >= 0.25:
            y[i] = 1; cls[i] = bc
        elif best > 0.02:
            y[i] = -1
    return y, cls


def evaluate_images(items, scores_by_id, thr):
    res = []
    for it in items:
        s = scores_by_id[it['id']]
        pred = predict_boxes(it['boxes'], s, it['mask'].shape, thr)
        r = dict(id=it['id'], defect=it['defect'], labels=it['labels'], max_score=float(s.max()) if len(s) else 0.0,
                 verdict='DEFECTO' if pred else 'OK', n_boxes=len(pred), boxes=pred, gt=it['gt'])
        if it['gt']:
            hits = []
            for g in it['gt']:
                ious = [iou(p[:4], g[:4]) for p in pred]
                cover = [inter(p[:4], g[:4]) / max(1, (g[2] - g[0]) * (g[3] - g[1])) for p in pred]
                hits.append(dict(cls=g[4], iou=max(ious, default=0.0), cover=max(cover, default=0.0)))
            r['gt_hits'] = hits
            r['box_precision'] = (sum(any(inter(p[:4], g[:4]) > 0 for g in it['gt']) for p in pred) / len(pred)) if pred else None
        res.append(r)
    return res


def summarize(res):
    d = [r for r in res if r['defect']]; ok = [r for r in res if not r['defect']]
    tp = sum(r['verdict'] == 'DEFECTO' for r in d); fp = sum(r['verdict'] == 'DEFECTO' for r in ok)
    out = dict(images=len(res), defect_images=len(d), ok_images=len(ok),
               sensitivity=tp / len(d) if d else None, false_alarm_rate=fp / len(ok) if ok else None,
               specificity=1 - fp / len(ok) if ok else None)
    y = [r['defect'] for r in res]; s = [r['max_score'] for r in res]
    out['auroc_image'] = float(roc_auc_score(y, s)) if len(set(y)) == 2 else None
    hits = [h for r in res for h in r.get('gt_hits', [])]
    if hits:
        out['gt_boxes'] = len(hits)
        out['loc_hit_iou10'] = float(np.mean([h['iou'] >= 0.10 for h in hits]))
        out['loc_hit_iou30'] = float(np.mean([h['iou'] >= 0.30 for h in hits]))
        out['loc_cover50'] = float(np.mean([h['cover'] >= 0.50 for h in hits]))
        out['mean_best_iou'] = float(np.mean([h['iou'] for h in hits]))
        bp = [r['box_precision'] for r in res if r.get('box_precision') is not None]
        out['box_precision'] = float(np.mean(bp)) if bp else None
        per = {}
        for c in CLASSES:
            hc = [h for h in hits if h['cls'] == c]
            if hc:
                per[c] = dict(n=len(hc), hit_iou10=float(np.mean([h['iou'] >= 0.10 for h in hc])),
                              cover50=float(np.mean([h['cover'] >= 0.5 for h in hc])))
        out['per_class'] = per
    out['ok_boxes_per_image'] = float(np.mean([r['n_boxes'] for r in ok])) if ok else None
    return out


def choose_threshold(res_fn, grid):
    """Máximo de (sensibilidad − falsas alarmas) en validación; empate → umbral mayor."""
    best = None
    for t in grid:
        s = summarize(res_fn(t))
        j = (s['sensitivity'] or 0) - (s['false_alarm_rate'] or 0)
        loc = s.get('loc_hit_iou10') or 0
        key = (round(j, 4), round(loc, 4), t)
        if best is None or key > best[0]:
            best = (key, t, s)
    return best[1], best[2]


def draw(item, pred, path, title):
    im = Image.fromarray(item['rgb']).convert('RGB'); d = ImageDraw.Draw(im)
    for g in item['gt']:
        d.rectangle(g[:4], outline=(0, 200, 0), width=3)
    for p in pred:
        d.rectangle(p[:4], outline=(230, 30, 30), width=3); d.text((p[0] + 3, p[1] + 3), f'{p[4]:.2f}', fill=(230, 30, 30))
    d.rectangle([0, 0, im.width, 26], fill=(255, 255, 255)); d.text((6, 7), title, fill=(0, 0, 0))
    im.save(path, quality=88)


def run(dataset, output, models, feature_sets):
    t0 = time.time(); output.mkdir(parents=True, exist_ok=True)
    manifest, items = load(dataset)
    print('imágenes S', len(items), 'parches', sum(len(i['boxes']) for i in items), f'{time.time()-t0:.1f}s', flush=True)
    for it in items:
        it['y'], it['cls'] = tile_labels(it)
    train = [i for i in items if i['group'] not in TEST_GROUPS]
    test = [i for i in items if i['group'] in TEST_GROUPS]
    groups = sorted({i['group'] for i in train})
    split = dict(test_groups=TEST_GROUPS, train_groups=groups, train_ids=[i['id'] for i in train], test_ids=[i['id'] for i in test],
                 manifest_sha256=hashlib.sha256((dataset / 'manifest.json').read_bytes()).hexdigest())
    grid = np.round(np.arange(0.30, 0.96, 0.025), 3)
    report = dict(feature_version=FEATURE_VERSION, features=FEATURE_NAMES, split=split, candidates={})
    full_x = {i['id']: i['x'] for i in items}
    for fs, kind in [(f, k) for f in feature_sets for k in models]:
        for i in items:
            i['x'] = full_x[i['id']][:, FEATURE_SETS[fs]]
        name = f'{kind}|{fs}'
        oof = {}
        for g in groups:
            tr = [i for i in train if i['group'] != g]; va = [i for i in train if i['group'] == g]
            x = np.vstack([i['x'][i['y'] >= 0] for i in tr]); y = np.concatenate([i['y'][i['y'] >= 0] for i in tr])
            m = fit(kind, x, y)
            for i in va:
                oof[i['id']] = m.predict_proba(i['x'])[:, 1]
        thr, cv = choose_threshold(lambda t: evaluate_images(train, oof, t), grid)
        report['candidates'][name] = dict(threshold=float(thr), cv=cv)
        print(name, 'umbral', thr, json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in cv.items() if k != 'per_class'}), flush=True)
    # Selección por validación: Youden de imagen, luego localización, luego simplicidad.
    order = {'logistic': 0, 'knn': 1, 'rf': 2, 'hgb': 3}
    win = max(report['candidates'], key=lambda k: (round((report['candidates'][k]['cv']['sensitivity'] or 0) - (report['candidates'][k]['cv']['false_alarm_rate'] or 0), 4),
                                                   round(report['candidates'][k]['cv'].get('loc_hit_iou10') or 0, 4), -order[k.split('|')[0]]))
    thr = report['candidates'][win]['threshold']
    win_kind, win_fs = win.split('|')
    for i in items:
        i['x'] = full_x[i['id']][:, FEATURE_SETS[win_fs]]
    x = np.vstack([i['x'][i['y'] >= 0] for i in train]); y = np.concatenate([i['y'][i['y'] >= 0] for i in train])
    final = fit(win_kind, x, y)
    test_scores = {i['id']: final.predict_proba(i['x'])[:, 1] for i in test}
    test_res = evaluate_images(test, test_scores, thr)
    report['selected'] = win; report['threshold'] = float(thr)
    report['test'] = summarize(test_res); report['test_images'] = test_res
    print('ELEGIDO', win, 'TEST', json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in report['test'].items()}, ensure_ascii=False), flush=True)
    # Cabeza de clase (exploratoria, para el modo c): solo parches positivos de entrenamiento.
    xp = np.vstack([i['x'][i['y'] == 1] for i in train]); cp = np.concatenate([i['cls'][i['y'] == 1] for i in train])
    clf = make_pipeline(StandardScaler(), LogisticRegression(C=0.3, class_weight='balanced', max_iter=4000, random_state=SEED)).fit(xp, cp)
    cls_eval = []
    for r, it in zip(test_res, test):
        for g in it['gt']:
            sel = [k for k, b in enumerate(it['boxes']) if inter(b, g[:4]) / (TILE * TILE) >= 0.25]
            if sel:
                pr = clf.predict_proba(it['x'][sel]).mean(axis=0)
                cls_eval.append(dict(id=it['id'], true=g[4], pred=str(clf.classes_[int(pr.argmax())])))
    report['class_head_test_on_gt_regions'] = dict(n=len(cls_eval), accuracy=float(np.mean([c['true'] == c['pred'] for c in cls_eval])) if cls_eval else None, cases=cls_eval)
    print('clase (sobre regiones verdaderas del test): acc', report['class_head_test_on_gt_regions']['accuracy'], flush=True)
    joblib.dump(dict(detector=final, class_head=clf, threshold=thr, kind=win, feature_version=FEATURE_VERSION, feature_set=win_fs, columns=FEATURE_SETS[win_fs]), output / 'model_S_tiles.joblib')
    rev = output / 'revision_test'; rev.mkdir(exist_ok=True)
    for r, it in zip(test_res, test):
        draw(it, r['boxes'], rev / f"{it['id']}.jpg", f"{it['id']} | {','.join(it['labels']) or 'OK'} -> {r['verdict']} (max {r['max_score']:.2f})")
    report['elapsed_s'] = round(time.time() - t0, 1)
    (output / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=1, default=float), encoding='utf-8')
    print('listo', report['elapsed_s'], 's')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dataset', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--models', nargs='+', default=['logistic', 'rf', 'hgb'])
    p.add_argument('--feature-sets', nargs='+', default=['abs_rel', 'rel', 'relz', 'rel_relz'])
    a = p.parse_args(); run(a.dataset, a.output, a.models, a.feature_sets)
