"""Experimento modo (b) vista C: veredicto + cajas por medición del perfil.

Partición bloqueada antes de medir: prueba C = sg_c10, sg_c11.
Umbrales (arco y relieve) elegidos en entrenamiento por Youden de imagen.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ui"))
from modeb.canto import boxes, measures, normalize, profile  # noqa: E402
from experiment_s import inter, iou, norm  # noqa: E402

TEST_GROUPS = ['sg_c10', 'sg_c11']


def ccode(label):
    v = norm(label)
    if v.startswith('enconchado'):
        return 'ENCONCHADO'
    if v.startswith('hoja ampollada'):
        return 'AMPOLLADA'
    return None


def run(dataset, output):
    output.mkdir(parents=True, exist_ok=True)
    m = json.loads((dataset / 'manifest.json').read_text(encoding='utf-8'))
    ann = {}
    for a in m['proposed_annotations']:
        ann.setdefault(a['id'], []).extend(a['regions'])
    items = []
    for r in m['images']:
        if r['view'] != 'C':
            continue
        with Image.open(dataset / r['file']) as im:
            rgb, s = normalize(np.asarray(ImageOps.exif_transpose(im).convert('RGB')))
        p = profile(rgb); me = measures(p)
        labels = sorted({ccode(l) for l in r['labels'] if norm(l) != 'ok'} - {None})
        gt = [[*(round(v * s) for v in g['bbox_xyxy']), ccode(g['label'])] for g in ann.get(r['id'], [])]
        items.append(dict(id=r['id'], group=r['split_group'], labels=labels, defect=bool(labels), gt=gt, rgb=rgb, p=p, m=me))
    train = [i for i in items if i['group'] not in TEST_GROUPS]; test = [i for i in items if i['group'] in TEST_GROUPS]

    def verdicts(rows, at, bt):
        return [bool(boxes(i['p'], i['m'], at, bt)) for i in rows]

    best = None
    for at in np.arange(4, 30.1, 0.5):
        for bt in np.arange(4, 30.1, 0.5):
            v = verdicts(train, at, bt)
            d = [x for x, i in zip(v, train) if i['defect']]; o = [x for x, i in zip(v, train) if not i['defect']]
            j = np.mean(d) - np.mean(o)
            # Desempate: clase correcta (arco→enconchado, relieve→ampollada), luego umbrales mayores.
            cls = np.mean([set(b[4] for b in boxes(i['p'], i['m'], at, bt)) == set(i['labels']) for i in train if i['defect']])
            key = (round(j, 4), round(cls, 4), at + bt)
            if best is None or key > best[0]:
                best = (key, at, bt, dict(sensitivity=float(np.mean(d)), false_alarm_rate=float(np.mean(o)), class_match=float(cls)))
    _, at, bt, train_sum = best
    print('umbrales entrenamiento: arco', at, 'relieve', bt, train_sum)
    res = []
    rev = output / 'revision_test'; rev.mkdir(exist_ok=True)
    for i in test:
        b = boxes(i['p'], i['m'], at, bt)
        r = dict(id=i['id'], labels=i['labels'], defect=i['defect'], verdict='DEFECTO' if b else 'OK',
                 arc_px=i['m']['arc_max'], bump_px=i['m']['bump_max'], boxes=b,
                 classes_pred=sorted({x[4] for x in b}))
        r['gt_hits'] = [dict(cls=g[4], iou=max([iou(x[:4], g[:4]) for x in b], default=0.0),
                             cover=max([inter(x[:4], g[:4]) / max(1, (g[2] - g[0]) * (g[3] - g[1])) for x in b], default=0.0)) for g in i['gt']]
        res.append(r)
        im = Image.fromarray(i['rgb']); d = ImageDraw.Draw(im)
        for g in i['gt']:
            d.rectangle(g[:4], outline=(0, 200, 0), width=3)
        for x in b:
            d.rectangle(x[:4], outline=(230, 30, 30), width=3); d.text((x[0], x[1] - 14), f'{x[4]} {x[5]:.0f}px', fill=(230, 30, 30))
        d.line(list(zip(i['p']['xs'], i['p']['y_top'])), fill=(255, 140, 0), width=1)
        d.rectangle([0, 0, im.width, 24], fill='white'); d.text((6, 6), f"{i['id']} | {','.join(i['labels']) or 'OK'} -> {r['verdict']}", fill='black')
        im.save(rev / f"{i['id']}.jpg", quality=88)
        print(f"  {i['id']:26s} {','.join(i['labels']) or 'OK':12s} -> {r['verdict']:8s} {r['classes_pred']} arc={r['arc_px']:.1f} bump={r['bump_px']:.1f} ious={[round(h['iou'],2) for h in r['gt_hits']]}")
    d = [r for r in res if r['defect']]; o = [r for r in res if not r['defect']]
    hits = [h for r in res for h in r['gt_hits']]
    summ = dict(images=len(res), sensitivity=float(np.mean([r['verdict'] == 'DEFECTO' for r in d])),
                false_alarm_rate=float(np.mean([r['verdict'] == 'DEFECTO' for r in o])),
                class_match=float(np.mean([set(r['classes_pred']) == set(r['labels']) for r in d])),
                loc_hit_iou10=float(np.mean([h['iou'] >= .1 for h in hits])), loc_hit_iou30=float(np.mean([h['iou'] >= .3 for h in hits])),
                mean_best_iou=float(np.mean([h['iou'] for h in hits])))
    print('TEST', summ)
    train_rows = [dict(id=i['id'], labels=i['labels'], arc_px=i['m']['arc_max'], bump_px=i['m']['bump_max']) for i in train]
    (output / 'report.json').write_text(json.dumps(dict(method='perfil-canto-0.2', test_groups=TEST_GROUPS, arc_threshold_px=float(at),
                                                         bump_threshold_px=float(bt), train=train_sum, train_measures=train_rows,
                                                         test=summ, test_images=res), ensure_ascii=False, indent=1, default=float), encoding='utf-8')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dataset', type=Path, required=True); p.add_argument('--output', type=Path, required=True)
    a = p.parse_args(); run(a.dataset, a.output)
