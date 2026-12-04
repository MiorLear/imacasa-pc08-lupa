"""Descriptores reproducibles y carga de modelos locales generados por entrenamiento."""
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

FEATURE_VERSION='pc08-descriptors-0.1'
CLASS_LABELS={'GOLPE':'Golpes','HUELLA':'Huellas','PORO':'Poros','ONDULADO_LOMO':'Ondulado del lomo',
              'MAL_PULIDO':'Mal pulido','QUEMADA':'Hoja ampollada/quemada',
              'ENCONCHADO':'Enconchados','AMPOLLADA':'Hoja ampollada/quemada'}
VIEW_CLASSES={'S':['GOLPE','HUELLA','PORO','ONDULADO_LOMO','MAL_PULIDO','QUEMADA'],
              'C':['ENCONCHADO','AMPOLLADA']}


def canonical(image):
    w,h=image.size
    if w<640 or h<250:raise ValueError('Resolución fuera del alcance de este modelo.')
    nh=round(h*1376/w)
    if not 650<=nh<=900:raise ValueError('Encuadre fuera del formato de referencia del modelo.')
    return np.asarray(image.convert('RGB').resize((1376,nh),Image.Resampling.LANCZOS))


def _pool(array,rows,cols,stats):
    if array.ndim==2:array=array[:,:,None]
    values=[];h,w,_=array.shape
    for y in np.array_split(np.arange(h),rows):
        for x in np.array_split(np.arange(w),cols):
            patch=array[y[0]:y[-1]+1,x[0]:x[-1]+1].reshape(-1,array.shape[2])
            for statistic in stats:
                if statistic=='mean':v=patch.mean(axis=0)
                elif statistic=='std':v=patch.std(axis=0)
                else:v=np.percentile(patch,int(statistic[1:]),axis=0)
                values.extend(v.tolist())
    return values


def extract_features(image,view,feature_set):
    """RGB/Lab: solo color. `filters` añade respuestas sin normalizar por imagen.

    Ventanas fijadas antes del entrenamiento, sin etiquetas ni referencia OK.
    Los píxeles originales no se alteran; no hay registro ni homografía.
    """
    if view not in VIEW_CLASSES or feature_set not in ('rgb','filters'):raise ValueError('Configuración no soportada')
    rgb=canonical(image);h,w=rgb.shape[:2]
    bounds=(.04,.385,.80,.60) if view=='S' else (.04,.425,.80,.56)
    x0,y0,x1,y1=[round(v*s) for v,s in zip(bounds,[w,h,w,h])]
    crop=rgb[y0:y1,x0:x1];lab=cv2.cvtColor(crop.astype(np.float32)/255,cv2.COLOR_RGB2LAB)
    values=_pool(lab,3,8,['mean','std','p10','p50','p90'])
    if feature_set=='filters':
        gray=cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)
        maps=[]
        for k in [7,15,31]:maps.append(cv2.morphologyEx(gray,cv2.MORPH_BLACKHAT,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(k,k))).astype(np.float32))
        hp=gray.astype(np.float32)-cv2.GaussianBlur(gray.astype(np.float32),(0,0),4)
        gx=cv2.Sobel(gray,cv2.CV_32F,1,0,ksize=3);gy=cv2.Sobel(gray,cv2.CV_32F,0,1,ksize=3)
        maps.extend([abs(hp),cv2.magnitude(gx,gy),abs(cv2.Laplacian(gray,cv2.CV_32F))])
        values.extend(_pool(np.stack(maps,axis=2)[y0:y1,x0:x1],3,8,['mean','std','p95']))
        if view=='C':
            # Perfil aparente: primer descenso estable frente al fondo. Sus
            # residuos describen forma; no son alturas físicas ni enderezado.
            xs=np.arange(round(.10*w),round(.74*w));top=round(.436*h);bottom=round(.539*h)
            bg=np.median(gray[round(.397*h):round(.429*h),xs],axis=0)
            dark=gray[top:bottom,xs].astype(float)<bg-60
            stable=dark[:-2]&dark[1:-1]&dark[2:];valid=stable.any(axis=0)
            ys=stable.argmax(axis=0).astype(float)+top
            if valid.any():ys[~valid]=np.interp(xs[~valid],xs[valid],ys[valid])
            residual=np.polyval(np.polyfit(xs,ys,1),xs)-ys
            values.extend([float(valid.mean()),float(np.sqrt(np.mean(residual**2))),float(np.ptp(residual)),
                           float((residual>residual.max()/2).mean()),float(np.percentile(abs(residual),95))])
            values.extend(float(bin.mean()) for bin in np.array_split(residual,32))
    features=np.array(values,np.float64)
    if not np.isfinite(features).all():raise ValueError('Descriptor no finito')
    return features


class ModelBundle:
    def __init__(self,directory):
        import joblib
        self.root=Path(directory).resolve()
        self.registry=json.loads((self.root/'registry.json').read_text(encoding='utf-8'))
        if self.registry['feature_version']!=FEATURE_VERSION:raise ValueError('Versión de descriptores incompatible')
        self.models={}
        for view,entry in self.registry['views'].items():
            path=(self.root/entry['artifact']).resolve()
            if not path.is_relative_to(self.root):raise ValueError('Modelo fuera del directorio configurado')
            if hashlib.sha256(path.read_bytes()).hexdigest()!=entry['sha256']:raise ValueError('Hash de modelo incorrecto')
            # Solo artefactos propios del directorio configurado por el operador;
            # la API no admite cargar modelos enviados por clientes.
            self.models[view]=joblib.load(path)

    def predict(self,image,view):
        if view not in self.models:return None
        entry=self.registry['views'][view]
        x=extract_features(image,view,entry['feature_set'])[None,:]
        scores=self.models[view].predict_proba(x)[0]
        return {'version':self.registry['run_id'],'model':entry['model'],'feature_set':entry['feature_set'],
                'threshold':entry['threshold'],'probabilities_calibrated':False,
                'classes':[{'code':code,'class':CLASS_LABELS[code],'score':float(score),
                            'predicted':bool(score>=entry['threshold']),'probability':None}
                           for code,score in zip(entry['classes'],scores)]}


def attach_prediction(analysis,image,view,bundle):
    """Clasificación de imagen separada de las regiones heurísticas existentes."""
    if bundle is None:return analysis
    try:prediction=bundle.predict(image,view)
    except ValueError as exc:
        analysis['ml']={'status':'fuera_de_alcance','reason':str(exc)}
        return analysis
    if prediction is None:
        analysis['ml']={'status':'vista_sin_modelo','reason':'No hay modelo entrenado para esta vista.'}
        return analysis
    analysis['trained_model']=True
    analysis['ml']={**prediction,'status':'experimental','localization_trained':False}
    analysis['method']+=' + '+prediction['version']
    for item in prediction['classes']:
        check=next(c for c in analysis['checks'] if c['class']==item['class'])
        check.update(ml_code=item['code'],ml_score=item['score'],ml_predicted=item['predicted'],
                     status='indicio_ml_experimental' if item['predicted'] else 'bajo_umbral_ml_no_concluyente',
                     candidate_region_ids=check['region_ids'],region_ids=[],localization_status='no_entrenada')
    findings=[c['class'] for c in prediction['classes'] if c['predicted']]
    analysis['hypotheses'].insert(0,'ML experimental: '+(', '.join(findings) if findings else 'ninguna clase supera el umbral'))
    analysis['message']='Clasificación experimental con datos sintéticos. Revisión requerida; sin probabilidad calibrada ni localización aprendida.'
    return analysis
