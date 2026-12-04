"""Entrena baselines multietiqueta con selección por CV y prueba por familias."""
import argparse
from collections import Counter
import hashlib
import html
import json
from pathlib import Path
import platform
import sys
import time
import unicodedata

import cv2
import joblib
import numpy as np
from PIL import Image, ImageOps
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, f1_score, precision_score, recall_score
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.multiclass import OneVsRestClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'ui'))
from pc08_ml import FEATURE_VERSION, VIEW_CLASSES, extract_features

SEED=1729
# División escrita y bloqueada antes de entrenar. No se elige mirando resultados.
TEST_GROUPS={'S':['sg_s03','sg_s06'],'C':['sg_c03','sg_c05']}


def normalized(s):return ''.join(c for c in unicodedata.normalize('NFD',s.casefold()) if unicodedata.category(c)!='Mn')


def codes(row):
    result=set()
    mapping={'golpes':'GOLPE','huellas':'HUELLA','poros':'PORO','ondulado':'ONDULADO_LOMO','enconchados':'ENCONCHADO',
             'torcido':'TORCIDO','mal pulido':'MAL_PULIDO'}
    for label in row['labels']:
        value=normalized(label)
        if value=='ok':continue
        code=next((code for prefix,code in mapping.items() if value.startswith(prefix)),None)
        if code:result.add(code)
        elif value.startswith('hoja ampollada/quemada'):result.add('QUEMADA' if row['view']=='S' else 'AMPOLLADA')
        else:raise ValueError('Etiqueta sin mapeo: '+label)
    return result


def metrics(y,scores,classes):
    predicted=scores>=.5
    output={'samples':len(y),'exact_match':float(np.all(predicted==y,axis=1).mean()),
            'hamming_loss':float((predicted!=y).mean()),'classes':[]}
    supported=[]
    for i,code in enumerate(classes):
        truth=y[:,i];guess=predicted[:,i];positive=int(truth.sum());p=int(guess.sum())
        f=float(f1_score(truth,guess,zero_division=0))
        if positive:supported.append(f)
        output['classes'].append({'code':code,'positive_support':positive,'negative_support':int(len(y)-positive),
            'predicted_positive':p,'true_positive':int((truth&guess).sum()),'false_positive':int((~truth&guess).sum()),
            'false_negative':int((truth&~guess).sum()),'precision':float(precision_score(truth,guess,zero_division=0)) if p else None,
            'recall':float(recall_score(truth,guess,zero_division=0)) if positive else None,'f1':f if positive else None,
            'average_precision':float(average_precision_score(truth,scores[:,i])) if positive else None})
    output['macro_f1_supported']=float(np.mean(supported)) if supported else None
    return output


def estimator(kind):
    if kind=='logistic':
        return make_pipeline(StandardScaler(),OneVsRestClassifier(LogisticRegression(C=.1,class_weight='balanced',solver='liblinear',max_iter=5000,random_state=SEED)))
    return OneVsRestClassifier(RandomForestClassifier(n_estimators=300,max_depth=5,min_samples_leaf=2,
                               class_weight='balanced',max_features='sqrt',random_state=SEED,n_jobs=4))


def write_json(path,data):path.write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')


def run(dataset,output):
    started=time.monotonic();output.mkdir(parents=True,exist_ok=True)
    if (output/'registry.json').exists():raise ValueError('Usa un directorio nuevo: no se sobrescribe un entrenamiento finalizado.')
    raw=(dataset/'manifest.json').read_bytes();data=json.loads(raw)
    records=data['images'];assert len({r['sha256'] for r in records})==len(records),'Duplicados exactos'
    byid={r['id']:r for r in records}
    for r in records:
        path=dataset/r['file'];assert hashlib.sha256(path.read_bytes()).hexdigest()==r['sha256']
        parent=r.get('parent_id') or ''
        for candidate in byid:
            if candidate in parent:assert byid[candidate]['split_group']==r['split_group'],(r['id'],'linaje entre grupos')
    splits={};targets={};images={};features={}
    for view,classes in VIEW_CLASSES.items():
        rows=[r for r in records if r['view']==view]
        groups=np.array([r['split_group'] for r in rows]);test=np.isin(groups,TEST_GROUPS[view]);train=~test
        assert test.any() and train.any() and not set(groups[test])&set(groups[train])
        y=np.array([[c in codes(r) for c in classes] for r in rows],bool)
        assert np.all(y[train].sum(axis=0)>0) and np.all(y[train].sum(axis=0)<train.sum())
        splits[view]={'classes':classes,'train_ids':[r['id'] for r,t in zip(rows,train) if t],
                      'test_ids':[r['id'] for r,t in zip(rows,test) if t],
                      'train_groups':sorted(set(groups[train])),'test_groups':sorted(set(groups[test])),
                      'positives_train':dict(zip(classes,y[train].sum(axis=0).astype(int).tolist())),
                      'positives_test':dict(zip(classes,y[test].sum(axis=0).astype(int).tolist()))}
        targets[view]=(rows,groups,train,test,y)
    write_json(output/'splits.json',{'seed':SEED,'dataset_manifest_sha256':hashlib.sha256(raw).hexdigest(),'views':splits,
        'excluded_ids':[r['id'] for r in records if r['view']=='T'],'policy':'Familias declaradas completas; sin calibración; prueba bloqueada antes del ajuste.'})
    audit={'images':len(records),'views':dict(Counter(r['view'] for r in records)),
           'declared_groups':dict(Counter(r['split_group'] for r in records)),
           'label_status':'referencias_sinteticas_tentativas','all_hashes_verified':True,'exact_duplicates':0,
           'localization_annotations_used_for_training':False,'class_mapping':'Hoja ampollada/quemada: QUEMADA en S y AMPOLLADA en C.',
           'independence_warning':'Grupos declarados de generaciones del mismo producto; compartir referencias y estilo puede introducir dependencia residual. No son piezas reales independientes.'}
    write_json(output/'dataset_audit.json',audit)
    report={'run_id':output.name,'seed':SEED,'feature_version':FEATURE_VERSION,'software':{'python':platform.python_version(),
        'sklearn':sklearn.__version__,'numpy':np.__version__,'opencv':cv2.__version__,'joblib':joblib.__version__},
        'views':{},'limitations':['Dataset sintético pequeño con etiquetas tentativas.',
        'Partición por familias declaradas; independencia real entre generaciones no garantizada.',
        'El test es demasiado pequeño para estimar precisión industrial; faltan positivos de algunas clases en el test S.',
        'Puntuaciones sin calibrar. No presentar predict_proba como probabilidad validada.',
        'Clasificación a nivel de imagen; las cajas propuestas no entrenan ni validan localización.',
        'Torcido excluido: tres imágenes de una familia y etiqueta geométrica ambigua.',
        'Ventanas fijas: el encuadre de una foto nueva debe corresponder a las referencias.']}
    registry={'run_id':output.name,'feature_version':FEATURE_VERSION,'probabilities_calibrated':False,'views':{}}
    for view,(rows,groups,train,test,y) in targets.items():
        classes=VIEW_CLASSES[view];train_y=y[train];train_groups=groups[train]
        candidates=[];cv_predictions={}
        for feature_set in ['rgb','filters']:
            x=[]
            for r in rows:
                if r['id'] not in images:
                    with Image.open(dataset/r['file']) as im:images[r['id']]=ImageOps.exif_transpose(im).convert('RGB')
                x.append(extract_features(images[r['id']],view,feature_set))
            x=np.stack(x);features[(view,feature_set)]=x
            for kind in ['logistic','random_forest']:
                name=kind+'_'+feature_set;cv_scores=np.zeros_like(train_y,dtype=float);folds=[]
                for ti,vi in LeaveOneGroupOut().split(x[train],train_y,train_groups):
                    if np.any(train_y[ti].sum(axis=0)==0) or np.any(train_y[ti].sum(axis=0)==len(ti)):
                        raise ValueError('Clase constante en fold de entrenamiento; replantear grupos')
                    model=estimator(kind);model.fit(x[train][ti],train_y[ti]);cv_scores[vi]=model.predict_proba(x[train][vi])
                    folds.append({'train_groups':sorted(set(train_groups[ti])),'validation_groups':sorted(set(train_groups[vi])),
                                  'positive_support_train':train_y[ti].sum(axis=0).astype(int).tolist()})
                m=metrics(train_y,cv_scores,classes)
                candidates.append({'name':name,'model':kind,'feature_set':feature_set,'feature_count':int(x.shape[1]),'cv':m,'folds':folds})
                cv_predictions[name]=cv_scores.tolist()
                print(view,name,'CV F1',round(m['macro_f1_supported'],4),flush=True)
        # Selección exclusivamente por validación; desempate favorece menor
        # dimensión. Solo el ganador se evalúa en el test bloqueado.
        winner=sorted(candidates,key=lambda c:(-c['cv']['macro_f1_supported'],c['feature_count'],c['name']))[0]
        x=features[(view,winner['feature_set'])];model=estimator(winner['model']);model.fit(x[train],train_y)
        test_scores=model.predict_proba(x[test]);training_scores=model.predict_proba(x[train])
        filename='model_'+view+'.joblib';joblib.dump(model,output/filename)
        entry={'artifact':filename,'sha256':hashlib.sha256((output/filename).read_bytes()).hexdigest(),
               'classes':classes,'model':winner['model'],'feature_set':winner['feature_set'],'feature_count':winner['feature_count'],
               'threshold':.5,'train_ids':splits[view]['train_ids'],'test_ids':splits[view]['test_ids']}
        registry['views'][view]=entry
        report['views'][view]={'selected':winner['name'],'candidates':candidates,'training':metrics(train_y,training_scores,classes),
            'test':metrics(y[test],test_scores,classes),'test_ids':splits[view]['test_ids'],
            'test_scores':test_scores.tolist(),'test_targets':y[test].astype(int).tolist(),
            'cv_predictions':cv_predictions,'splits':splits[view],
            'all_negative_baseline_test':metrics(y[test],np.zeros_like(test_scores),classes)}
        print(view,'SELECTED',winner['name'],'TEST F1',report['views'][view]['test']['macro_f1_supported'],flush=True)
    report['elapsed_seconds']=round(time.monotonic()-started,2)
    write_json(output/'registry.json',registry);write_json(output/'training_report.json',report)
    np.savez_compressed(output/'features.npz',**{v+'_'+f:x for (v,f),x in features.items()})
    write_reports(output,report)
    print(json.dumps({'run_id':output.name,'elapsed_seconds':report['elapsed_seconds'],'views':{v:{'selected':r['selected'],'cv_f1':next(c['cv']['macro_f1_supported'] for c in r['candidates'] if c['name']==r['selected']),'test_f1':r['test']['macro_f1_supported']} for v,r in report['views'].items()}},ensure_ascii=False))


def write_reports(output,report):
    """Reexporta el informe a partir de métricas guardadas, sin ajustar modelos."""
    card=['# Primer entrenamiento PC08', '',f'Run: `{output.name}`. Clasificadores multietiqueta de imagen, umbral fijo 0,5.','',
          'Se compararon regresión logística y bosque aleatorio sobre color RGB/Lab y sobre color más filtros. Se eligió cada ganador mediante leave-one-family-out sobre entrenamiento; el test no seleccionó modelos.','']
    for view,r in report['views'].items():
        card.extend([f'## Vista {view}: {r["selected"]}','',f'Train: {len(r["splits"]["train_ids"])} imágenes / {len(r["splits"]["train_groups"])} grupos. Test: {r["test"]["samples"]} imágenes / {len(r["splits"]["test_groups"])} grupos.','',
            '| Candidato | F1 de validación por familias |','|---|---:|'])
        for c in r['candidates']:card.append(f'| {c["name"]} | {c["cv"]["macro_f1_supported"]:.3f} |')
        if all(c['cv']['macro_f1_supported']==0 for c in r['candidates']):
            card.extend(['','Todos los candidatos obtuvieron F1 cero en validación. El desempate favoreció menos descriptores. El resultado del test no demuestra estabilidad entre familias.'])
        card.extend(['',
            '| Clase | Positivos test | TP | FP | FN | Precision | Recall | F1 |','|---|---:|---:|---:|---:|---:|---:|---:|'])
        for c in r['test']['classes']:
            vals=[c['code'],str(c['positive_support']),str(c['true_positive']),str(c['false_positive']),str(c['false_negative'])]
            vals.extend('ND' if c[k] is None else f'{c[k]:.3f}' for k in ['precision','recall','f1']);card.append('| '+' | '.join(vals)+' |')
        card.extend(['',f'F1 macro de clases con positivos en test: {r["test"]["macro_f1_supported"]:.3f}. Coincidencia exacta: {r["test"]["exact_match"]:.3f}.',''])
    card.extend(['## Límites','']+['- '+v for v in report['limitations']]+['','Los artefactos finales se ajustan solo con el conjunto de entrenamiento. Las imágenes de test permanecen fuera del ajuste. No se entrenó un modelo de localización.'])
    (output/'MODEL_CARD.md').write_text('\n'.join(card)+'\n',encoding='utf-8')
    sections=[]
    for view,r in report['views'].items():
        title='Superficie' if view=='S' else 'Canto'
        cvrows=''.join('<tr><td>'+html.escape(c['name'])+(' · elegido' if c['name']==r['selected'] else '')+'</td><td>'+f'{c["cv"]["macro_f1_supported"]:.3f}'+'</td></tr>' for c in r['candidates'])
        testrows=''
        for c in r['test']['classes']:
            values=[c['code'],c['positive_support'],c['true_positive'],c['false_positive'],c['false_negative']]+['ND' if c[k] is None else f'{c[k]:.3f}' for k in ['precision','recall','f1']]
            testrows+='<tr>'+''.join('<td>'+html.escape(str(v))+'</td>' for v in values)+'</tr>'
        warning='<p class="notice">F1 cero en todas las validaciones de canto. Los cuatro aciertos del test no demuestran estabilidad.</p>' if view=='C' else '<p class="notice">Ninguna imagen de test tuvo todas sus etiquetas correctas. Poros y ondulado no tienen positivos en este test; su recall no es evaluable.</p>'
        sections.append(f'<section><h2>{title}</h2><p>{len(r["splits"]["train_ids"])} imágenes de entrenamiento / {len(r["splits"]["train_groups"])} familias; {r["test"]["samples"]} imágenes de prueba / {len(r["splits"]["test_groups"])} familias.</p><h3>Comparación en validación</h3><div class="scroll"><table><thead><tr><th>Candidato</th><th>F1 macro</th></tr></thead><tbody>{cvrows}</tbody></table></div><h3>Prueba reservada · ganador</h3><p>F1 macro en clases con positivos: <b>{r["test"]["macro_f1_supported"]:.3f}</b>. Coincidencia exacta: <b>{r["test"]["exact_match"]:.3f}</b>.</p>{warning}<div class="scroll"><table><thead><tr><th>Clase</th><th>Positivos</th><th>TP</th><th>FP</th><th>FN</th><th>Precisión</th><th>Recall</th><th>F1</th></tr></thead><tbody>{testrows}</tbody></table></div></section>')
    limits=''.join('<li>'+html.escape(v)+'</li>' for v in report['limitations'])
    page='<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Entrenamiento PC08</title><style>body{background:#edf1ef;color:#203337;font:15px/1.6 system-ui;margin:0;padding:clamp(12px,4vw,40px)}main{max-width:1050px;margin:auto;background:white;padding:clamp(16px,4vw,40px);border-top:5px solid #b44925}h1{line-height:1.1;font-size:clamp(28px,4vw,44px)}h2{margin:0}section{border-top:1px solid #cdd8d3;margin-top:32px;padding-top:24px}.scroll{overflow:auto}table{width:100%;border-collapse:collapse;font-size:14px}td,th{text-align:left;padding:9px;border-bottom:1px solid #dbe3df;white-space:nowrap}th{background:#eff3f1}.notice{border-left:4px solid #b44925;padding:10px 16px;background:#faf1eb}a{color:#984022}.eyebrow{font-family:monospace;color:#536966}li{margin:7px 0}</style><main><a href="/app">Volver al sistema</a><p class="eyebrow">PC08 · '+html.escape(report['run_id'])+'</p><h1>Qué aprendió el primer entrenamiento</h1><p>Clasificadores multietiqueta sobre imágenes sintéticas. Selección por validación entre familias y prueba reservada antes del ajuste. Umbral fijo: 0,50.</p><p class="notice">Experimento exploratorio. No estima rendimiento industrial ni ofrece probabilidades calibradas. La clasificación no asigna cajas a defectos.</p>'+''.join(sections)+'<section><h2>Límites del experimento</h2><ul>'+limits+'</ul><p>ND: no definido con el soporte disponible. TP: verdadero positivo; FP: falso positivo; FN: falso negativo. Los modelos guardados no se ajustaron con el test.</p></section></main></html>'
    (output/'report.html').write_text(page,encoding='utf-8')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--dataset',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();run(a.dataset,a.output)
