"""Arma el paquete de modelos que carga el servicio (/predict).

Entradas: salida de experiment_s_agg.py (model_S.joblib + report.json) y de
experiment_c.py (report.json). Entrena además el reconocedor de vista S/C con
todas las imágenes S y C del dataset (validado por familia) y escribe
manifest.json con versión, sha256 de cada artefacto, huella del dataset y
métricas de la prueba bloqueada. Así cada veredicto se puede rastrear a la
versión de datos y de modelo que lo produjo.

Uso:
  python tools/pc08_modeb/export_bundle.py --dataset <dataset> \
      --s-run <modelos/pc08-modeb-s-exp3-...> --c-run <modelos/pc08-modeb-c-exp3> \
      --output ui/models/pc08-modeb --version 0.1.0
"""
import argparse
import hashlib
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import sklearn
from PIL import Image, ImageOps
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'ui'))
from modeb.features import FEATURE_VERSION  # noqa: E402
from modeb.view import VIEW_VERSION, view_features  # noqa: E402


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def view_model():
    return make_pipeline(StandardScaler(), LogisticRegression(C=0.1, max_iter=3000))


def train_view(dataset, manifest):
    X, Y, G = [], [], []
    for r in manifest['images']:
        if r['view'] not in ('S', 'C'):
            continue
        with Image.open(dataset / r['file']) as im:
            rgb = np.asarray(ImageOps.exif_transpose(im).convert('RGB'))
        X.append(view_features(rgb)); Y.append(r['view'] == 'C'); G.append(r['split_group'])
    X, Y, G = np.array(X), np.array(Y), np.array(G)
    errors = 0
    for g in sorted(set(G)):
        m = view_model().fit(X[G != g], Y[G != g])
        errors += int(((m.predict_proba(X[G == g])[:, 1] >= 0.5) != Y[G == g]).sum())
    return view_model().fit(X, Y), dict(images=len(Y), families=len(set(G)), lofo_errors=errors)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--dataset', type=Path, required=True)
    ap.add_argument('--s-run', type=Path, required=True)
    ap.add_argument('--c-run', type=Path, required=True)
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--version', required=True)
    a = ap.parse_args()
    a.output.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((a.dataset / 'manifest.json').read_text(encoding='utf-8'))
    s_rep = json.loads((a.s_run / 'report.json').read_text(encoding='utf-8'))
    c_rep = json.loads((a.c_run / 'report.json').read_text(encoding='utf-8'))
    s_model = joblib.load(a.s_run / 'model_S.joblib')
    assert s_model['feature_version'] == FEATURE_VERSION, 'model_S fue entrenado con otros descriptores'

    shutil.copyfile(a.s_run / 'model_S.joblib', a.output / 'model_S.joblib')
    (a.output / 'model_C.json').write_text(json.dumps(dict(
        method=c_rep['method'], arc_threshold_px=c_rep['arc_threshold_px'], bump_threshold_px=c_rep['bump_threshold_px'],
        units='px en imagen normalizada a 1376 de ancho'), indent=1), encoding='utf-8')
    vm, v_cv = train_view(a.dataset, manifest)
    joblib.dump(vm, a.output / 'model_view.joblib')

    keep = ('sensitivity', 'false_alarm_rate', 'auroc_image', 'loc_cover50', 'ok_boxes_per_image', 'loc_hit_iou10', 'loc_hit_iou30', 'box_precision', 'class_match', 'images')
    out = dict(
        version=a.version, mode='b', created=datetime.now(timezone.utc).isoformat(timespec='seconds'),
        feature_version=FEATURE_VERSION, view_version=VIEW_VERSION, sklearn=sklearn.__version__,
        dataset=dict(name=a.dataset.name, manifest_sha256=sha(a.dataset / 'manifest.json'),
                     images=len(manifest['images']), synthetic=True),
        artifacts={f: sha(a.output / f) for f in ('model_S.joblib', 'model_C.json', 'model_view.joblib')},
        surface=dict(detector=s_rep['kind'], feature_set=s_rep['feature_set'], image_threshold=s_rep['image_threshold'],
                     box_threshold=s_rep['box_threshold'], test_groups=s_rep['test_groups'], cv=s_rep['cv_image'],
                     test={k: v for k, v in s_rep['test'].items() if k in keep}, run=a.s_run.name),
        canto=dict(method=c_rep['method'], test_groups=c_rep['test_groups'], train=c_rep['train'],
                   test={k: v for k, v in c_rep['test'].items() if k in keep}, run=a.c_run.name),
        view=v_cv,
        confidence='margen respecto al umbral reescalado a 0.5-1.0; no calibrada',
    )
    (a.output / 'manifest.json').write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float), encoding='utf-8')
    print(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == '__main__':
    main()
