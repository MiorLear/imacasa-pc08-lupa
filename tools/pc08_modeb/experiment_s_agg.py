"""Iteración 3 (vista S): detector de parches + cabeza de imagen para el veredicto.

El veredicto deja de ser "cualquier parche caliente". Una regresión logística
decide OK/DEFECTO a partir de la distribución de puntuaciones de parches
(máx., top-k, fracción sobre umbrales, tamaño de la mayor región). Se entrena con
puntuaciones fuera de pliegue (anidado por familia) para no filtrar etiquetas.
Misma partición bloqueada que experiment_s.py.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import cv2
import joblib
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ui"))
from experiment_s import (TEST_GROUPS, draw, evaluate_images, fit, load,  # noqa: E402
                          summarize, tile_labels)
from modeb.features import FEATURE_SETS, FEATURE_VERSION, TILE  # noqa: E402


def agg(item, s):
    s = np.sort(s)[::-1] if len(s) else np.zeros(1)
    hot = np.zeros(item['mask'].shape, np.uint8)
    for b, v in zip(item['boxes'], item['scores']):
        if v >= 0.8:
            hot[b[1]:b[3], b[0]:b[2]] = 1
    n, _, st, _ = cv2.connectedComponentsWithStats(hot, 8)
    largest = st[1:, cv2.CC_STAT_AREA].max() / (TILE * TILE) if n > 1 else 0.0
    return [s[0], s[:3].mean(), s[:5].mean(), (s >= 0.5).mean(), (s >= 0.8).mean(), (s >= 0.9).sum(), np.log1p(largest)]


def image_head():
    return make_pipeline(StandardScaler(), LogisticRegression(C=0.5, class_weight='balanced', max_iter=2000))


def run(dataset, output, kind, fs):
    t0 = time.time(); output.mkdir(parents=True, exist_ok=True)
    _, items = load(dataset)
    for it in items:
        it['x'] = it['x'][:, FEATURE_SETS[fs]]
        it['y'], it['cls'] = tile_labels(it)
    train = [i for i in items if i['group'] not in TEST_GROUPS]
    test = [i for i in items if i['group'] in TEST_GROUPS]
    groups = sorted({i['group'] for i in train})

    def xy(rows):
        return (np.vstack([i['x'][i['y'] >= 0] for i in rows]), np.concatenate([i['y'][i['y'] >= 0] for i in rows]))

    # Nivel 1: puntuaciones fuera de pliegue de cada imagen de entrenamiento.
    for g in groups:
        tr = [i for i in train if i['group'] != g]
        m = fit(kind, *xy(tr))
        for i in train:
            if i['group'] == g:
                i['scores'] = m.predict_proba(i['x'])[:, 1]
    A = np.array([agg(i, i['scores']) for i in train]); Y = np.array([i['defect'] for i in train])
    G = np.array([i['group'] for i in train])
    # Nivel 2: validación por familia de la cabeza de imagen.
    oof = np.zeros(len(train))
    for g in groups:
        h = image_head().fit(A[G != g], Y[G != g]); oof[G == g] = h.predict_proba(A[G == g])[:, 1]
    grid = np.round(np.arange(0.2, 0.91, 0.05), 2)
    best = max(grid, key=lambda t: (round(((oof >= t) & Y).sum() / Y.sum() - ((oof >= t) & ~Y).sum() / (~Y).sum(), 4), t))
    cv = dict(sensitivity=float(((oof >= best) & Y).sum() / Y.sum()), false_alarm_rate=float(((oof >= best) & ~Y).sum() / (~Y).sum()))
    # Umbral de cajas: el elegido en experiment_s para este candidato (validación), o 0.8.
    box_thr = 0.8
    print('CV imagen', kind, fs, 'umbral', best, cv, flush=True)
    final = fit(kind, *xy(train)); head = image_head().fit(A, Y)
    res = []
    for i in test:
        i['scores'] = final.predict_proba(i['x'])[:, 1]
        p = float(head.predict_proba(np.array([agg(i, i['scores'])]))[0, 1])
        r = evaluate_images([i], {i['id']: i['scores']}, box_thr)[0]
        r['image_score'] = p
        r['verdict'] = 'DEFECTO' if p >= best else 'OK'
        if r['verdict'] == 'OK':
            r['boxes'] = []
        elif not r['boxes']:
            # Veredicto DEFECTO sin región sobre umbral: se marca el parche más alto.
            k = int(np.argmax(i['scores'])); b = i['boxes'][k]
            r['boxes'] = [[int(b[0]), int(b[1]), int(b[2]), int(b[3]), float(i['scores'][k])]]
        r['n_boxes'] = len(r['boxes'])
        r['max_score'] = p
        if i['gt']:
            from experiment_s import inter, iou
            r['gt_hits'] = [dict(cls=g[4], iou=max([iou(b[:4], g[:4]) for b in r['boxes']], default=0.0),
                                 cover=max([inter(b[:4], g[:4]) / max(1, (g[2] - g[0]) * (g[3] - g[1])) for b in r['boxes']], default=0.0)) for g in i['gt']]
            r['box_precision'] = (sum(any(inter(b[:4], g[:4]) > 0 for g in i['gt']) for b in r['boxes']) / len(r['boxes'])) if r['boxes'] else None
        res.append(r)
    test_sum = summarize(res)
    print('TEST', json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in test_sum.items()}, ensure_ascii=False), flush=True)
    for r in res:
        print(' ', r['id'], r['verdict'], round(r['image_score'], 3), len(r['boxes']))
    rev = output / 'revision_test'; rev.mkdir(exist_ok=True)
    for r, it in zip(res, test):
        draw(it, r['boxes'], rev / f"{it['id']}.jpg", f"{it['id']} | {','.join(it['labels']) or 'OK'} -> {r['verdict']} ({r['image_score']:.2f})")
    joblib.dump(dict(detector=final, image_head=head, image_threshold=float(best), box_threshold=box_thr, kind=kind,
                     feature_set=fs, columns=FEATURE_SETS[fs], feature_version=FEATURE_VERSION), output / 'model_S.joblib')
    (output / 'report.json').write_text(json.dumps(dict(kind=kind, feature_set=fs, cv_image=cv, image_threshold=float(best),
                                                        box_threshold=box_thr, test=test_sum, test_images=res, test_groups=TEST_GROUPS),
                                                   ensure_ascii=False, indent=1, default=float), encoding='utf-8')
    print('listo', round(time.time() - t0, 1))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dataset', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--kind', default='hgb')
    p.add_argument('--feature-set', default='rel_relz')
    a = p.parse_args(); run(a.dataset, a.output, a.kind, a.feature_set)
