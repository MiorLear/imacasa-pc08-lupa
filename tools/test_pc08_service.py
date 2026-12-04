"""Prueba de integración con base temporal; requiere PC08_TEST_DATASET."""
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing

from fastapi.testclient import TestClient
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'ui'))


class ServiceFlow(unittest.TestCase):
    def test_dataset_case_upload_and_persistence(self):
        with tempfile.TemporaryDirectory(prefix='pc08-service-') as tmp:
            os.environ.update(DB_PATH=str(Path(tmp)/'history.db'),DATASET_DIR=os.environ['PC08_TEST_DATASET'],
                              UI_USERS='qa:test-password:calidad',API_TOKEN='test-service-token',MODEB_DIR='')
            import app as service
            with closing(sqlite3.connect(os.environ['DB_PATH'])) as conn:
                conn.executescript(service.SCHEMA)
                conn.execute("INSERT INTO inspecciones(ts,estacion,pieza,veredicto,confianza,vista,fuente) VALUES('2026-12-01','PC08','LEGACY','OK',.99,'superior-difusa','camara')")
                conn.commit()
            headers={'Authorization':'Bearer test-service-token'}
            with TestClient(service.app) as client:
                self.assertEqual(client.get('/health').status_code,200)
                self.assertEqual(client.get('/info').status_code,401)
                info=client.get('/info',headers=headers)
                self.assertEqual(info.status_code,200)
                self.assertTrue({'equipo','estacion','version','timestamp'}.issubset(info.json()))
                self.assertEqual(client.get('/api/samples').status_code,401)
                listing=client.get('/api/samples',headers=headers).json()
                self.assertEqual(listing['total'],51)
                self.assertFalse(any('rej' in s['id'] for s in listing['items']))
                for sample in listing['items']:
                    delivered=client.get(sample['image_url'],headers=headers)
                    self.assertEqual(delivered.status_code,200)
                    self.assertTrue(delivered.headers['content-type'].startswith('image/'))
                    self.assertEqual(hashlib.sha256(delivered.content).hexdigest(),service.app.state.samples.by_id[sample['id']]['sha256'])
                sid='pc08_l1_poros_001'
                img=client.get('/api/samples/'+sid+'/image',headers=headers)
                self.assertEqual(img.status_code,200)
                self.assertEqual(hashlib.sha256(img.content).hexdigest(),service.app.state.samples.by_id[sid]['sha256'])
                self.assertEqual(client.post('/api/evaluate',headers=headers,data={'sample_id':'unknown'}).status_code,404)
                first=client.post('/api/evaluate',headers=headers,data={'sample_id':sid})
                self.assertEqual(first.status_code,201,first.text)
                case=first.json();analysis=case['analysis']
                self.assertIsNone(case['confianza'])
                self.assertEqual(len(analysis['checks']),8)
                self.assertTrue(all(c['probability'] is None for c in analysis['checks']))
                self.assertFalse(analysis['trained_model'])
                # La misma imagen debe dar el mismo análisis si se alteran sus
                # etiquetas de referencia; evita una inferencia basada en el nombre.
                row=service.app.state.samples.by_id[sid];previous=row['labels'];row['labels']=['QUEMADA INVENTADA']
                second=client.post('/api/evaluate',headers=headers,data={'sample_id':sid}).json()
                self.assertEqual(analysis,second['analysis']);row['labels']=previous
                uploaded=client.post('/api/evaluate',headers=headers,data={'view':'S'},files={'file':('caso-particular.jpg',img.content,'image/jpeg')})
                self.assertEqual(uploaded.status_code,201,uploaded.text)
                uploaded=uploaded.json();self.assertEqual(uploaded['fuente'],'archivo');self.assertIsNone(uploaded['sample_id'])
                self.assertEqual(client.get('/api/samples',headers=headers).json()['total'],51)
                self.assertEqual(client.post('/api/evaluate',headers=headers,files={'file':('bad.png',b'not-image','image/png')}).status_code,422)
                self.assertEqual(client.post('/api/evaluate',headers=headers,data={'view':'bad'},files={'file':('case.jpg',img.content,'image/jpeg')}).status_code,422)
                self.assertEqual(client.post('/api/evaluate',headers=headers,data={'sample_id':sid},files={'file':('case.jpg',img.content,'image/jpeg')}).status_code,422)
                canto=client.post('/api/evaluate',headers=headers,data={'sample_id':'pc08_l2_ok_canto_001'}).json()
                self.assertEqual(canto['analysis']['regions'],[])
                self.assertTrue(all(c['status']=='no_evaluable_en_esta_vista' for c in canto['analysis']['checks']))
                login=client.post('/login',data={'usuario':'qa','clave':'test-password'})
                self.assertEqual(login.status_code,200)
                history=client.get('/api/history').json()
                self.assertEqual(history['total'],4)
                self.assertTrue(all(c['kind']=='evaluacion' for c in history['items']))
                self.assertTrue(all(c['tiene_img'] for c in history['items']))
                self.assertEqual(client.get('/api/cases/'+str(uploaded['id'])).json()['analysis'],uploaded['analysis'])
                for overlay in ['', '?overlay=1']:
                    with Image.open(io.BytesIO(client.get(uploaded['image_url']+overlay).content)) as im:self.assertEqual(list(im.size),uploaded['analysis']['image_size'])
                self.assertEqual(client.get('/api/stats').json()['PC08']['conteo'],{'REVISAR':4})
                self.assertIn('archivo',client.get('/api/history.csv').text)
                self.assertNotIn('LEGACY',client.get('/api/history.csv').text)
                manifest=client.get('/manifest.webmanifest').json()
                self.assertEqual(manifest['name'],'Sistema de control de calidad')
                for icon in manifest['icons']:
                    with Image.open(io.BytesIO(client.get(icon['src']).content)) as im:self.assertEqual(f'{im.width}x{im.height}',icon['sizes'])
                self.assertEqual(client.get('/sw.js').headers['service-worker-allowed'],'/')
                ids=[c['id'] for c in history['items']]
            # Reabrir el servicio y comprobar persistencia, no solo la respuesta POST.
            with TestClient(service.app) as restarted:
                restarted.post('/login',data={'usuario':'qa','clave':'test-password'})
                persisted=restarted.get('/api/history').json()
                self.assertEqual({c['id'] for c in persisted['items']},set(ids))
                self.assertEqual(restarted.get(uploaded['image_url']).status_code,200)
            with closing(sqlite3.connect(os.environ['DB_PATH'])) as conn:
                self.assertEqual(conn.execute("SELECT count(*) FROM inspecciones WHERE pieza='LEGACY'").fetchone()[0],1)


if __name__=='__main__':unittest.main()
