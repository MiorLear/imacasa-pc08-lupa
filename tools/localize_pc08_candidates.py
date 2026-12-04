"""Localiza indicios PC08 y devuelve contratos por defecto, sin ML entrenado.

Requiere el experimento de tres ramas. La etiqueta de inventario solo se muestra
como referencia: nunca elige clase, caja, umbral ni método.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from experiment_pc08_branches import load, mask, responses

CLASSES=['Golpes','Huellas','Poros','Ondulado del lomo','Enconchados','Torcido','Mal pulido','Hoja ampollada/quemada']


def tiles(gray_mask, valid):
    records=[]
    for y in range(320,425,16):
        for x in range(128,1025,32):
            roi=valid[y:y+32,x:x+64]
            if roi.mean()<.90: continue
            value=float(gray_mask[y:y+32,x:x+64][roi].mean())
            records.append((x,y,value))
    return records


def boxes_from_binary(binary, grouping, min_pixels):
    # Agrupar respuestas cercanas; el área se calcula en la máscara sin dilatar.
    grouped=cv2.dilate(binary.astype(np.uint8),np.ones((grouping,grouping),np.uint8))
    count,labels,stats,_=cv2.connectedComponentsWithStats(grouped,8)
    boxes=[]
    for i in range(1,count):
        yy,xx=np.where((labels==i)&binary)
        if len(xx)<min_pixels:continue
        boxes.append({'bbox_analysis_xyxy':[int(xx.min()),int(yy.min()),int(xx.max()+1),int(yy.max()+1)],
                      'activated_pixels':len(xx)})
    return sorted(boxes,key=lambda r:r['activated_pixels'],reverse=True)


def run(root):
    dataset=json.loads((root/'dataset.json').read_text(encoding='utf-8'))
    exp=json.loads((root/'experimentos/resultados.json').read_text(encoding='utf-8'))
    cal=exp['calibration']; valid=mask(); samples={s['id']:s for s in dataset['samples']}
    rgb,_=load(root,samples[cal['reference_surface']]); _,bh,_,_=responses(rgb)
    reference_tiles=tiles(bh[15]>cal['blackhat_thresholds']['15'],valid)
    tile_threshold=max(.08,float(np.percentile([v for _,_,v in reference_tiles],99)))
    geometry_thresholds={}
    for family,sid in [('superficie',cal['reference_surface']),('canto',cal['reference_profile'])]:
        g=exp['samples'][sid]['geometry']
        geometry_thresholds[family]={'rms_px':max(2.,2*g['rms_px']),'point_px':max(2.,2*g['p95_px'])}
    output=root/'localizacion';output.mkdir(exist_ok=True)
    result={'scope':'Hipótesis por reglas y localización de indicios. No hay modelo ML entrenado ni probabilidades calibradas.',
            'parameters':{'texture_tile':[64,32],'texture_stride':[32,16],
                          'texture_tile_fraction_threshold':tile_threshold,'color_min_pixels':80,
                          'geometry_thresholds':geometry_thresholds,'global_bow_extent_min':.25,'local_bump_extent_max':.20},
            'limits':['La ruta depende de la vista declarada y de ventanas fijas de esta familia sintética.',
                      'No acepta fotos arbitrarias: antes hace falta detectar la hoja y validar posición, escala y enfoque.',
                      'No ver un indicio no prueba ausencia de defecto. Nunca se emite OK global con cobertura parcial.',
                      'Las cajas indican candidatos por reglas; no son anotaciones verdaderas ni sirven para medir precisión.',
                      'Las dos vistas de una supuesta pieza generadas por separado no son una reconstrucción 3D fiable.'],
            'samples':[]}
    for s in dataset['samples']:
        e=exp['samples'][s['id']];rgb,scale=load(root,s);gray,bh,hp,lab=responses(rgb)
        findings=[]; regions=[]
        checks={c:{'class':c,'status':'no_evaluable_en_esta_vista','probability':None,'method':None,'finding_ids':[]} for c in CLASSES}
        def add(kind,classes,boxes,description):
            ids=[]
            for b in boxes:
                rid='R'+str(len(regions)+1);b={**b,'id':rid,'kind':kind,'description':description}
                x0,y0,x1,y1=b['bbox_analysis_xyxy'];w,h=s['source_size']
                b['bbox_source_xyxy']=[max(0,math.floor(x0/scale)),max(0,math.floor(y0/scale)),min(w,math.ceil(x1/scale)),min(h,math.ceil(y1/scale))]
                assert 0<=b['bbox_source_xyxy'][0]<b['bbox_source_xyxy'][2]<=w
                assert 0<=b['bbox_source_xyxy'][1]<b['bbox_source_xyxy'][3]<=h
                regions.append(b);ids.append(rid)
            findings.append({'kind':kind,'candidate_classes':classes,'region_ids':ids,'description':description,'probability':None})
            return ids
        if s['family']=='superficie':
            raw=(bh[15]>cal['blackhat_thresholds']['15'])&valid
            active=np.zeros_like(valid)
            selected_tiles=[]
            for x,y,value in tiles(raw,valid):
                if value>tile_threshold:
                    active[y:y+32,x:x+64]=True;selected_tiles.append([x,y,value])
            active&=valid
            candidates=boxes_from_binary(active,5,32)
            ids=add('textura_sin_tipificar',['Golpes','Huellas','Poros','Mal pulido'],candidates,
                    'Zona con concentración de detalle oscuro. La clase requiere revisión o ML; no se infiere profundidad.') if candidates else []
            for cls in ['Golpes','Huellas','Poros','Mal pulido']:
                checks[cls].update(status='pendiente_clasificacion_ml' if ids else 'sin_indicio_en_ventana_no_concluyente',
                                   method='blackhat_15_y_ventanas',finding_ids=ids)
            chroma=np.linalg.norm(lab[:,:,1:3]-np.array(cal['lab_ab_center']),axis=2)
            colored=(chroma>cal['chroma_threshold'])&valid
            boxes=boxes_from_binary(colored,21,80)
            ids=add('alteracion_cromatica',['Hoja ampollada/quemada'],boxes,
                    'Color compatible con la hipótesis quemada; no demuestra daño térmico.') if boxes else []
            checks['Hoja ampollada/quemada'].update(status='hipotesis_quemada' if ids else 'sin_indicio_cromatico_no_concluyente',
                                                   method='distancia_lab_ab',finding_ids=ids,subtype_evaluated='quemada',subtype_not_evaluated='ampollada')
        g=e['geometry']
        if g['status']=='perfil_aparente':
            family=s['family'];limits=geometry_thresholds[family]
            if family=='superficie' and g.get('warning'):
                checks['Ondulado del lomo'].update(status='abstencion_por_interferencia_cromatica',method='perfil_lomo',reason=g['warning'])
            elif g['rms_px']>limits['rms_px']:
                profile=np.loadtxt(root/g['profile_csv'],delimiter=',',skiprows=1)
                if family=='superficie':
                    signal=(abs(profile[:,2])>limits['point_px']).astype(np.uint8)[None,:]
                    signal=cv2.morphologyEx(signal,cv2.MORPH_CLOSE,np.ones((1,9),np.uint8))
                    n,labels,stats,_=cv2.connectedComponentsWithStats(signal,8)
                    boxes=[]
                    for i in range(1,n):
                        if stats[i,cv2.CC_STAT_AREA]<15:continue
                        p=profile[labels[0]==i];x0,y0=p[:,:2].min(axis=0);x1,y1=p[:,:2].max(axis=0)
                        boxes.append({'bbox_analysis_xyxy':[int(x0),int(y0-8),int(x1+1),int(y1+9)]})
                    ids=add('desviacion_lomo',['Ondulado del lomo'],boxes,'Intervalos del perfil aparente alejados de su recta ajustada.')
                    checks['Ondulado del lomo'].update(status='hipotesis_ondulado' if ids else 'perfil_desviado_sin_region_estable',method='perfil_lomo',finding_ids=ids)
                else:
                    extent=g['fraction_above_half_peak']
                    if extent>=.25:cls='Enconchados';kind='arco_global'
                    elif extent<=.20:cls='Hoja ampollada/quemada';kind='relieve_local'
                    else:cls=None;kind='perfil_ambiguo'
                    # El enconchado afecta la geometría global: no se inventa
                    # una caja puntual sobre la cresta solamente.
                    points=profile if cls!='Hoja ampollada/quemada' else profile[profile[:,2]>profile[:,2].max()/2]
                    x0,y0=points[:,:2].min(axis=0);x1,y1=points[:,:2].max(axis=0)
                    boxes=[{'bbox_analysis_xyxy':[int(x0),int(y0-8),int(x1+1),int(y1+9)]}]
                    ids=add(kind,[cls] if cls else ['Enconchados','Hoja ampollada/quemada'],boxes,
                            'Hipótesis según extensión longitudinal del perfil; no mide altura física ni confirma causa.')
                    for c in ['Enconchados','Hoja ampollada/quemada']:
                        checks[c].update(status='hipotesis_'+kind if c==cls else 'evaluado_no_concluyente',method='perfil_canto',finding_ids=ids if c==cls else [])
                    if cls=='Hoja ampollada/quemada':checks[cls]['subtype_evaluated']='ampollada'
            else:
                for c in (['Ondulado del lomo'] if family=='superficie' else ['Enconchados','Hoja ampollada/quemada']):
                    checks[c].update(status='sin_desviacion_sobre_umbral_demo_no_concluyente',method='perfil_'+family)
        checks['Torcido']['reason']='Requiere información geométrica adicional; no se asigna probabilidad desde esta vista.'
        overlay=rgb.copy()
        colors={'textura_sin_tipificar':(255,170,50),'alteracion_cromatica':(225,70,150),'desviacion_lomo':(30,210,160)}
        for b in regions:
            x0,y0,x1,y1=b['bbox_analysis_xyxy'];color=colors.get(b['kind'],(30,210,160))
            cv2.rectangle(overlay,(x0,y0),(x1-1,y1-1),color,2)
            cv2.putText(overlay,b['id'],(x0,max(15,y0-5)),cv2.FONT_HERSHEY_SIMPLEX,.5,color,1,cv2.LINE_AA)
        path=output/(s['id']+'.jpg');Image.fromarray(overlay).save(path,quality=94)
        record={'id':s['id'],'inventory_label_for_reference_only':s['label'],'view':s['view'],'family':s['family'],
                'source_size':s['source_size'],'source_sha256':s['source_sha256'],'source_file':'../'+s['original_file'],
                'preview':path.name,'status':'hallazgos_exploratorios' if regions else 'evaluacion_parcial_sin_indicios',
                'probabilities_calibrated':False,'checks':list(checks.values()),'findings':findings,'regions':regions}
        assert all(c['probability'] is None for c in record['checks'])
        assert hashlib.sha256((root/s['original_file']).read_bytes()).hexdigest()==s['source_sha256']
        result['samples'].append(record)
    result['validation']={'hashes_verified':len(samples),'classes_per_sample':len(CLASSES),'all_probabilities_null':True,
                          'boxes_in_source_bounds':True,'global_ok_emitted':False}
    (output/'resultados.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    template=(Path(__file__).parent/'pc08_analysis'/'localization.html').read_text(encoding='utf-8')
    (output/'index.html').write_text(template.replace('__DATA__',json.dumps(result,ensure_ascii=False).replace('<','\\u003c')),encoding='utf-8')
    main=root/'index.html'
    html=main.read_text(encoding='utf-8')
    if 'href="localizacion/"' not in html:
        html=html.replace('<h2>Tres ramas, con una referencia OK.</h2>',
                          '<h2>Tres ramas, con una referencia OK.</h2><p><a href="localizacion/">Abrir hipótesis y localización de las ocho fallas ↗</a></p>')
        main.write_text(html,encoding='utf-8')
    print(json.dumps({'validation':result['validation'],'summary':[{'id':s['id'],'hypotheses':[c['class']+': '+c['status'] for c in s['checks'] if c['status'].startswith('hipotesis')],'regions':len(s['regions'])} for s in result['samples']]},ensure_ascii=False,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--panel',type=Path,required=True)
    run(parser.parse_args().panel)
