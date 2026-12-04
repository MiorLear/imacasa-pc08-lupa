"""Valida particiones, artefactos e inferencia real; no reentrena ni toca la BD local."""
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing

import numpy as np
from fastapi.testclient import TestClient

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'ui'))
from pc08_ml import ModelBundle
from pc08_runtime import prepare_image


class TrainedModels(unittest.TestCase):
    def test_partition_artifact_and_service(self):
        dataset=Path(os.environ['PC08_TEST_DATASET']);root=Path(os.environ['PC08_TEST_MODELS'])
        rows=json.loads((dataset/'manifest.json').read_text(encoding='utf-8'))['images'];byid={r['id']:r for r in rows}
        splits=json.loads((root/'splits.json').read_text(encoding='utf-8'))
        report=json.loads((root/'training_report.json').read_text(encoding='utf-8'));bundle=ModelBundle(root)
        self.assertEqual(splits['dataset_manifest_sha256'],hashlib.sha256((dataset/'manifest.json').read_bytes()).hexdigest())
        for view,partition in splits['views'].items():
            self.assertFalse(set(partition['train_ids'])&set(partition['test_ids']))
            self.assertFalse({byid[i]['split_group'] for i in partition['train_ids']}&{byid[i]['split_group'] for i in partition['test_ids']})
            selected=report['views'][view]
            for candidate in selected['candidates']:
                for fold in candidate['folds']:
                    self.assertFalse(set(fold['train_groups'])&set(fold['validation_groups']))
                    self.assertFalse(set(fold['train_groups']+fold['validation_groups'])&set(partition['test_groups']))
            for sid,expected in zip(selected['test_ids'],selected['test_scores']):
                im,_=prepare_image((dataset/byid[sid]['file']).read_bytes())
                prediction=bundle.predict(im,view)
                np.testing.assert_allclose([p['score'] for p in prediction['classes']],expected,rtol=1e-10,atol=1e-10)
                self.assertTrue(all(p['probability'] is None for p in prediction['classes']))
        with tempfile.TemporaryDirectory(prefix='pc08-ml-') as tmp:
            os.environ.update(DB_PATH=str(Path(tmp)/'cases.db'),DATASET_DIR=str(dataset),MODEL_DIR=str(root),UI_USERS='qa:test-password:calidad',API_TOKEN='ml-test-token')
            import app as service
            auth={'Authorization':'Bearer ml-test-token'}
            with TestClient(service.app) as client:
                self.assertTrue(client.get('/health').json()['trained_model'])
                self.assertEqual(client.get('/api/models/report').status_code,401)
                self.assertEqual(client.get('/api/models/report',headers=auth).status_code,200)
                for view,partition in splits['views'].items():
                    sid=partition['test_ids'][0]
                    response=client.post('/api/evaluate',headers=auth,data={'sample_id':sid})
                    self.assertEqual(response.status_code,201,response.text)
                    case=response.json();analysis=case['analysis']
                    self.assertEqual(case['veredicto'],'REVISAR');self.assertIsNone(case['confianza'])
                    self.assertTrue(analysis['trained_model']);self.assertFalse(analysis['ml']['localization_trained'])
                    self.assertEqual(analysis['ml']['input_partition'],'test')
                    self.assertEqual(len(analysis['checks']),8)
                    self.assertTrue(all(c['probability'] is None for c in analysis['checks']))
                    self.assertTrue(all(not c['region_ids'] for c in analysis['checks'] if 'ml_score' in c))
                    # El contenido, no la etiqueta de catálogo, determina los scores.
                    service.app.state.samples.by_id[sid]['labels']=['Etiqueta inventada']
                    again=client.post('/api/evaluate',headers=auth,data={'sample_id':sid}).json()
                    self.assertEqual(analysis,again['analysis'])
                    self.assertEqual(client.get('/api/cases/'+str(case['id']),headers=auth).json()['analysis'],analysis)
                sid=next(r['id'] for r in rows if r['view']=='T')
                axial=client.post('/api/evaluate',headers=auth,data={'sample_id':sid}).json()['analysis']
                self.assertFalse(axial['trained_model']);self.assertEqual(axial['ml']['status'],'vista_sin_modelo')
                # Fotos fuera del encuadre siguen conservándose, sin fingir predicción ML.
                from PIL import Image
                import io
                out=io.BytesIO();Image.new('RGB',(800,800),'gray').save(out,format='PNG')
                result=client.post('/api/evaluate',headers=auth,data={'view':'S'},files={'file':('square.png',out.getvalue(),'image/png')}).json()
                self.assertFalse(result['analysis']['trained_model'])
                self.assertEqual(result['analysis']['ml']['status'],'fuera_de_alcance')
            with closing(sqlite3.connect(os.environ['DB_PATH'])) as conn:
                self.assertEqual(conn.execute('SELECT count(*) FROM inspecciones').fetchone()[0],6)
        # Un artefacto modificado se rechaza antes de deserializarlo.
        with tempfile.TemporaryDirectory(prefix='pc08-corrupt-model-') as tmp:
            target=Path(tmp);registry=json.loads((root/'registry.json').read_text(encoding='utf-8'))
            first=next(iter(registry['views'].values()));(target/first['artifact']).write_bytes(b'corrupt')
            (target/'registry.json').write_text(json.dumps(registry),encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'Hash de modelo incorrecto'):ModelBundle(target)


if __name__=='__main__':unittest.main()
