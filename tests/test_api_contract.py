"""Pruebas del contrato de la API (Entrega 2): /health, /info y /predict.

Corren sin el dataset privado: usan las imágenes de samples/ y el paquete de
modelos versionado en ui/models/pc08-modeb. Se ejecutan con pytest o unittest.
"""
import base64
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / 'samples'
TOKEN = 'token-de-prueba'
USER = 'lupa'

_tmp = tempfile.TemporaryDirectory(prefix='pc08-contract-')
os.environ.update(DB_PATH=str(Path(_tmp.name) / 'h.db'), DATASET_DIR=_tmp.name, API_TOKEN=TOKEN, API_USER=USER,
                  UI_USERS='qa:clave-de-prueba:calidad', MODEL_DIR='')
os.environ.pop('MODEB_DIR', None)
sys.path.insert(0, str(ROOT / 'ui'))

from fastapi.testclient import TestClient  # noqa: E402

import app as service  # noqa: E402

BASIC = {'Authorization': 'Basic ' + base64.b64encode(f'{USER}:{TOKEN}'.encode()).decode()}
BEARER = {'Authorization': 'Bearer ' + TOKEN}

# Veredicto esperado por imagen de samples/ (todas de familias de la prueba
# bloqueada). Los dos "falla_" documentan errores conocidos del demo: si cambian,
# el modelo cambió y hay que actualizar el reporte.
EXPECTED = {
    'superficie_ok.jpg': 'OK',
    'superficie_golpe.jpg': 'DEFECTO',
    'superficie_poros.jpg': 'DEFECTO',
    'canto_ok.jpg': 'OK',
    'canto_enconchado.jpg': 'DEFECTO',
    'canto_ampollada.jpg': 'DEFECTO',
    'falla_superficie_reflejo_ok.jpg': 'DEFECTO',          # falsa alarma: reflejo
    'falla_superficie_golpe_no_detectado.jpg': 'OK',       # golpe no detectado
}


def post_image(client, data, name='machete.jpg', mime='image/jpeg', headers=BASIC, **form):
    return client.post('/predict', headers=headers, files={'file': (name, data, mime)}, data=form)


class Contract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ctx = TestClient(service.app)
        cls.client = cls.ctx.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.ctx.__exit__(None, None, None)

    def check_contract(self, body, size):
        self.assertEqual(set(body), {'verdict', 'confidence', 'mode', 'detections', 'image_size', 'inference_ms'})
        self.assertIn(body['verdict'], ('OK', 'DEFECTO'))
        self.assertEqual(body['mode'], 'b')
        self.assertTrue(0.0 <= body['confidence'] <= 1.0)
        self.assertEqual(body['image_size'], list(size))
        self.assertGreater(body['inference_ms'], 0)
        if body['verdict'] == 'OK':
            self.assertEqual(body['detections'], [])
        else:
            self.assertGreaterEqual(len(body['detections']), 1)
        for d in body['detections']:
            self.assertEqual(set(d), {'bbox', 'score'})        # modo b: sin label
            x, y, w, h = d['bbox']
            self.assertTrue(all(isinstance(v, int) for v in d['bbox']))
            self.assertTrue(0 <= x and 0 <= y and w > 0 and h > 0 and x + w <= size[0] and y + h <= size[1], d['bbox'])
            self.assertTrue(0.0 <= d['score'] <= 1.0)

    def test_health_is_public(self):
        r = self.client.get('/health')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), {'status': 'ok'})

    def test_info_requires_auth(self):
        self.assertEqual(self.client.get('/info').status_code, 401)
        bad = {'Authorization': 'Basic ' + base64.b64encode(f'{USER}:otro'.encode()).decode()}
        self.assertEqual(self.client.get('/info', headers=bad).status_code, 401)
        self.assertEqual(self.client.get('/info', headers={'Authorization': 'Basic no-es-base64!'}).status_code, 401)
        self.assertEqual(self.client.get('/info', headers={'Authorization': 'Bearer otro'}).status_code, 401)
        self.assertIn('Basic', self.client.get('/info').headers['www-authenticate'])

    def test_info_with_basic_and_bearer(self):
        for headers in (BASIC, BEARER):
            r = self.client.get('/info', headers=headers)
            self.assertEqual(r.status_code, 200)
            body = r.json()
            for key in ('equipo', 'estacion', 'version', 'modo', 'modelo', 'timestamp'):
                self.assertIn(key, body)
            self.assertEqual(body['modo'], 'b')
            self.assertEqual(body['modelo']['version'], service.app.state.predictor.version)

    def test_predict_requires_auth(self):
        data = (SAMPLES / 'superficie_ok.jpg').read_bytes()
        self.assertEqual(post_image(self.client, data, headers={}).status_code, 401)

    def test_predict_samples(self):
        for name, verdict in EXPECTED.items():
            with self.subTest(name=name):
                data = (SAMPLES / name).read_bytes()
                with Image.open(io.BytesIO(data)) as im:
                    size = im.size
                r = post_image(self.client, data, name=name)
                self.assertEqual(r.status_code, 200, r.text)
                self.check_contract(r.json(), size)
                self.assertEqual(r.json()['verdict'], verdict)

    def test_boxes_follow_input_resolution(self):
        """Las cajas vuelven en píxeles de la imagen recibida, no de la normalizada."""
        with Image.open(SAMPLES / 'superficie_golpe.jpg') as im:
            big = im.resize((im.width * 2, im.height * 2))
        buf = io.BytesIO(); big.save(buf, format='PNG')
        r = post_image(self.client, buf.getvalue(), name='grande.png', mime='image/png')
        self.assertEqual(r.status_code, 200, r.text)
        self.check_contract(r.json(), big.size)
        small = post_image(self.client, (SAMPLES / 'superficie_golpe.jpg').read_bytes()).json()
        self.assertEqual(r.json()['verdict'], small['verdict'])
        if small['detections'] and r.json()['detections']:
            bx, sx = r.json()['detections'][0]['bbox'], small['detections'][0]['bbox']
            self.assertLess(abs(bx[0] - 2 * sx[0]), 40)

    def test_view_override(self):
        data = (SAMPLES / 'canto_enconchado.jpg').read_bytes()
        self.assertEqual(post_image(self.client, data, view='C').json()['verdict'], 'DEFECTO')
        self.assertEqual(post_image(self.client, data, view='X').status_code, 422)

    def test_predict_rejects_bad_input(self):
        self.assertEqual(post_image(self.client, b'no-es-imagen', name='x.jpg').status_code, 422)
        self.assertEqual(self.client.post('/predict', headers=BASIC).status_code, 422)

    def test_predict_is_recorded_with_model_version(self):
        post_image(self.client, (SAMPLES / 'canto_ampollada.jpg').read_bytes())
        self.client.post('/login', data={'usuario': 'qa', 'clave': 'clave-de-prueba'})
        items = self.client.get('/api/history').json()['items']
        last = [i for i in items if i['fuente'] == 'api'][0]
        self.assertEqual(last['veredicto'], 'DEFECTO')
        self.assertEqual(last['analysis']['model_version'], service.app.state.predictor.version)
        self.assertTrue(last['analysis']['regions'])


if __name__ == '__main__':
    unittest.main()
