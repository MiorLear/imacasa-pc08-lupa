"""Experimento exploratorio PC08: textura, cromaticidad y perfil aparente.

Calibra respuestas únicamente en controles OK; las etiquetas no intervienen
en el procesamiento. No clasifica defectos ni estima medidas físicas.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageOps
import plotly.graph_objects as go
import plotly
from plotly.offline import get_plotlyjs

REFERENCE = 'pc08_g3_ok_cenital_001'
PROFILE_REFERENCE = 'pc08_g3_ok_canto_001'
POLYGON = [[132, 340], [1035, 355], [1035, 416], [310, 432], [210, 417], [158, 393]]


def load(root, sample):
    path = root / sample['original_file']
    assert hashlib.sha256(path.read_bytes()).hexdigest() == sample['source_sha256']
    rgb = np.array(ImageOps.exif_transpose(Image.open(path)).convert('RGB'))
    h, w = rgb.shape[:2]
    # Una única reducción isotrópica; no se registra ni endereza la pieza.
    assert w >= 1376
    if w != 1376:
        rgb = cv2.resize(rgb, (1376, round(h * 1376 / w)), interpolation=cv2.INTER_AREA)
    # Tres reducciones producen 767 filas: se completa el fondo inferior, fuera
    # de todas las ventanas de análisis. Ningún píxel de la pieza se estira.
    if rgb.shape[:2] == (767,1376):
        rgb = np.pad(rgb,((0,1),(0,0),(0,0)),mode='edge')
    assert rgb.shape[:2] == (768, 1376), (sample['id'], rgb.shape)
    return rgb, 1376 / w


def mask(margin=8):
    region = np.zeros((768, 1376), np.uint8)
    cv2.fillPoly(region, [np.array(POLYGON, np.int32)], 255)
    return cv2.erode(region, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2*margin+1, 2*margin+1))) > 0


def responses(rgb):
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    bh = {k: cv2.morphologyEx(gray, cv2.MORPH_BLACKHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k,k))) for k in (7,15,31)}
    hp = gray.astype(np.float32) - cv2.GaussianBlur(gray.astype(np.float32), (0,0), 4)
    lab = cv2.cvtColor(rgb.astype(np.float32)/255, cv2.COLOR_RGB2LAB)
    return gray, bh, hp, lab


def trace_lomo(gray):
    """Costura suave de gradiente vertical en banda fija, sin mirar etiquetas."""
    xs = np.arange(220, 1031)
    ys = np.arange(309, 369)
    smooth = cv2.GaussianBlur(gray.astype(np.float32), (0,0), 1.2)
    gy = cv2.Sobel(smooth, cv2.CV_32F, 0, 1, ksize=3)
    expected = 327 + (xs - 220) * (15 / 810)
    scores = gy[ys[:,None], xs[None,:]].clip(0,150) - .12*abs(ys[:,None]-expected)
    scores[abs(ys[:,None]-expected)>23] = -1e6
    cost = scores[:,0].copy()
    back = np.zeros(scores.shape, np.int16)
    for col in range(1, len(xs)):
        candidates = np.full((5,len(ys)), -1e9, np.float32)
        for i, delta in enumerate(range(-2,3)):
            previous = np.arange(len(ys)) + delta
            valid = (previous >= 0) & (previous < len(ys))
            candidates[i,valid] = cost[previous[valid]] - 3*delta*delta
        choice = candidates.argmax(axis=0)
        back[:,col] = np.arange(len(ys)) + choice - 2
        cost = candidates.max(axis=0) + scores[:,col]
    idx = int(cost.argmax()); profile = []
    for col in range(len(xs)-1,-1,-1):
        profile.append(ys[idx]); idx = back[idx,col]
    profile = np.array(profile[::-1], dtype=float)
    strength = gy[profile.astype(int), xs]
    return xs, profile, float(np.median(strength))


def trace_canto(gray, threshold=60):
    xs = np.arange(130, 1001)
    background = np.median(gray[305:330, xs], axis=0)
    dark = gray[335:414,xs].astype(float) < background - threshold
    stable = dark[:-2] & dark[1:-1] & dark[2:]
    valid = stable.any(axis=0)
    profile = stable.argmax(axis=0).astype(float) + 335
    if valid.sum() < .95*len(xs):
        return xs, profile, float(valid.mean())
    profile[~valid] = np.interp(xs[~valid], xs[valid], profile[valid])
    profile = cv2.medianBlur(profile.astype(np.float32)[None,:], 5)[0].astype(float)
    return xs, profile, float(valid.mean())


def profile_metrics(xs, ys):
    fitted = np.polyval(np.polyfit(xs,ys,1), xs)
    residual = fitted - ys  # arriba es positivo
    amplitude = float(np.ptp(residual))
    return residual, {'rms_px': float(np.sqrt(np.mean(residual**2))), 'span_px': amplitude,
                     'p95_px': float(np.percentile(abs(residual),95)),
                     'fraction_above_half_peak': float((residual > residual.max()/2).mean())}


def write_image(path, array):
    Image.fromarray(array).save(path, optimize=True)


def run(root):
    data = json.loads((root/'dataset.json').read_text(encoding='utf-8'))
    samples = data['samples']; by_id = {s['id']:s for s in samples}
    out = root/'experimentos'; out.mkdir(exist_ok=True)
    (out/'plotly.min.js').write_text(get_plotlyjs(),encoding='utf-8')
    valid = mask()
    reference, _ = load(root, by_id[REFERENCE])
    _, ref_bh, ref_hp, ref_lab = responses(reference)
    bh_thresholds = {k: max(10., float(np.percentile(v[valid],99.5))) for k,v in ref_bh.items()}
    hp_threshold = max(4., float(np.percentile(abs(ref_hp[valid]),99.5)))
    center = np.median(ref_lab[valid,1:3], axis=0)
    ref_chroma = np.linalg.norm(ref_lab[:,:,1:3] - center, axis=2)
    color_threshold = max(12., float(np.percentile(ref_chroma[valid],99.5)))
    canto_rgb,_=load(root,by_id[PROFILE_REFERENCE])
    canto_gray=cv2.cvtColor(canto_rgb,cv2.COLOR_RGB2GRAY)
    canto_sweep=[]
    for threshold in [22,40,60,80,100]:
        xs,ys,coverage=trace_canto(canto_gray,threshold)
        _,m=profile_metrics(xs,ys)
        canto_sweep.append({'threshold':threshold,'coverage':coverage,**m})
    # Elegir el primer contraste con seguimiento estable en OK. Las tolerancias
    # aquí verifican el trazador sobre el control; no aceptan/rechazan piezas.
    stable=[t for t in canto_sweep if t['coverage']>=.98 and t['rms_px']<1 and t['span_px']<4]
    if not stable: raise ValueError('Ningún contraste traza de forma estable el control de canto')
    canto_threshold=stable[0]['threshold']
    baseline_profiles = {}
    for family, sid in [('superficie',REFERENCE),('canto',PROFILE_REFERENCE)]:
        rgb,_ = load(root,by_id[sid]); gray = cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)
        xs,ys,_ = trace_lomo(gray) if family=='superficie' else trace_canto(gray,canto_threshold)
        baseline_profiles[family] = (xs, *profile_metrics(xs,ys))
    result = {'software':{'opencv':cv2.__version__,'numpy':np.__version__,'plotly':plotly.__version__},
              'calibration': {'reference_surface':REFERENCE,'reference_profile':PROFILE_REFERENCE,
               'width_px':1376,'mask_polygon_xy':POLYGON,'erosion_px':8,'blackhat_thresholds':bh_thresholds,
               'highpass_abs_threshold':hp_threshold,'lab_ab_center':center.tolist(),'chroma_threshold':color_threshold,
               'surface_trace_band_y':[309,368],'canto_trace_band_y':[335,413], 'canto_dark_drop':canto_threshold,
               'canto_contrast_sweep_ok_only':canto_sweep,
               'canto_selection_rule':'Primer contraste con cobertura >=98%, RMS <1 px y rango <4 px en control OK.',
               'color_interference_fraction_threshold':.02},
              'limitations': [
                  'Una sola familia sintética: no mide desempeño industrial ni generalización.',
                  'Ventana interior manual común; excluye filo, punta, espiga y parte del lomo. No cubre toda la superficie.',
                  'OK se reduce de 2752 a 1376 px; los cambios de textura del generador y de resolución pueden confundir la comparación.',
                  'Tres fuentes tienen 1377 px de ancho; su reducción isotrópica produce 767 filas. Se replica una fila de fondo inferior, fuera del área de análisis, sin estirar la pieza.',
                  'Escala en píxeles, sin calibración física. No hay enderezado, homografía ni medición de profundidad.',
                  'Perfil aparente: iluminación, sombras y posición pueden desplazar el borde. Torcido no se estima desde una sola vista oblicua.'],
              'samples':{}}
    rows=[]
    for s in samples:
        rgb, scale = load(root,s); gray,bh,hp,lab = responses(rgb)
        target = out/s['id']; target.mkdir(exist_ok=True)
        record={'family':s['family'],'scale_from_source':scale,
                'bottom_padding_px':768-round(s['source_size'][1]*scale),
                'files':{},'texture':None,'color':None,'geometry':None}
        def save(name, array, box):
            path=target/(name+'.png'); write_image(path,array[box[1]:box[3],box[0]:box[2]])
            record['files'][name]=path.relative_to(root).as_posix()
        if s['family']=='superficie':
            box=(65,300,1080,455)
            overlay=rgb.copy(); overlay[~valid]=(overlay[~valid]*.3).astype(np.uint8)
            contour,_=cv2.findContours(valid.astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
            cv2.drawContours(overlay,contour,-1,(60,220,160),1)
            save('region',overlay,box)
            activated=(bh[15]>bh_thresholds[15]) & valid
            overlay=rgb.copy(); overlay[activated]=(255,120,48)
            save('textura',overlay,box)
            heat=cv2.applyColorMap(np.clip(bh[15]*255./40,0,255).astype(np.uint8),cv2.COLORMAP_INFERNO)[:,:,::-1]
            heat[~valid]=(25,40,43);save('blackhat',heat,box)
            _,_,stats,_=cv2.connectedComponentsWithStats(activated.astype(np.uint8),8)
            points=[t for t in stats[1:] if 3<=t[4]<=150 and max(t[2],t[3])/max(1,min(t[2],t[3]))<=3.5]
            record['texture']={'bh15_fraction':float(activated[valid].mean()),'candidate_components':len(points),
                 'highpass_rms':float(np.sqrt(np.mean(hp[valid]**2))),
                 'highpass_fraction':float((abs(hp[valid])>hp_threshold).mean()),
                 'kernel_sweep':{k:float((bh[k][valid]>bh_thresholds[k]).mean()) for k in bh},
                 'margin_sweep':{m:float((bh[15][mask(m)]>bh_thresholds[15]).mean()) for m in [4,8,12]}}
            chroma=np.linalg.norm(lab[:,:,1:3]-center,axis=2)
            colored=(chroma>color_threshold) & valid
            overlay=rgb.copy(); overlay[colored]=(255,120,48);save('color',overlay,box)
            heat=cv2.applyColorMap(np.clip(chroma*255/40,0,255).astype(np.uint8),cv2.COLORMAP_INFERNO)[:,:,::-1]
            heat[~valid]=(25,40,43);save('croma',heat,box)
            record['color']={'fraction':float(colored[valid].mean()),'p95_ab_distance':float(np.percentile(chroma[valid],95)),
                             'threshold_sweep':{t:float((chroma[valid]>t).mean()) for t in [8,12,16]}}
        if s['family'] in ('superficie','canto'):
            family=s['family']
            xs,ys,strength=trace_lomo(gray) if family=='superficie' else trace_canto(gray,canto_threshold)
            residual,metrics=profile_metrics(xs,ys)
            bx,br,bm=baseline_profiles[family]
            record['geometry']={**metrics,'reference_rms_px':bm['rms_px'],'trace_quality_value':strength,
                    'trace_quality_kind':'mediana_gradiente' if family=='superficie' else 'fraccion_columnas_con_transicion',
                    'status':'perfil_aparente','profile_csv':'experimentos/'+s['id']+'/perfil.csv'}
            record['geometry']['warning']=''
            if family=='superficie':
                chroma=np.linalg.norm(lab[:,:,1:3]-center,axis=2)
                near_trace=np.stack([chroma[np.clip(ys.astype(int)+dy,0,767),xs] for dy in range(-6,7)])
                interference=float((near_trace>color_threshold).any(axis=0).mean())
                record['geometry']['color_interference_fraction']=interference
                if interference>.02:
                    record['geometry']['warning']='Coloración junto al trazado: puede seguir una frontera de color interna en lugar del lomo. La RMS no es una medida fiable de deformación en esta muestra.'
            overlay=rgb.copy()
            cv2.polylines(overlay,[np.stack([xs,ys],axis=1).astype(np.int32)],False,(255,90,35),2)
            box=(65,300,1080,455) if family=='superficie' else (60,330,1090,425)
            save('contorno',overlay,box)
            fig=go.Figure()
            fig.add_scatter(x=bx.tolist(),y=br.tolist(),name='Referencia OK',line={'color':'#819591','width':1.5})
            fig.add_scatter(x=xs.tolist(),y=residual.tolist(),name='Muestra',line={'color':'#b44925','width':2})
            # Misma escala para todas las muestras de cada familia.
            fig.update_layout(template='plotly_white',height=290,margin={'l':55,'r':15,'t':35,'b':55},
                              font={'family':'Segoe UI','size':11},legend={'orientation':'h','y':1.2},
                              xaxis_title='Posición horizontal (px a ancho 1376)',yaxis_title='Desviación (px)',
                              yaxis_range=[-15,15] if family=='superficie' else [-18,35])
            path=target/'perfil.html'
            fig.write_html(path,include_plotlyjs='../plotly.min.js',config={'displaylogo':False,'displayModeBar':False,'responsive':True},div_id='profile-plot')
            record['files']['perfil']=path.relative_to(root).as_posix()
            np.savetxt(target/'perfil.csv',np.stack([xs,ys,residual],axis=1),delimiter=',',header='x_px,y_aparente_px,residuo_px',comments='')
        else:
            record['geometry']={'status':'no_estimable','reason':'La vista oblicua única mezcla perspectiva, curvatura y posible torsión; no permite estimar un ángulo 3D fiable.'}
        result['samples'][s['id']]=record
        rows.append({'id':s['id'],'label_dataset':s['label'],'family':s['family'],
                     'bh15_fraction':(record['texture'] or {}).get('bh15_fraction'),
                     'highpass_rms':(record['texture'] or {}).get('highpass_rms'),
                     'color_fraction':(record['color'] or {}).get('fraction'),
                     'profile_rms_px':(record['geometry'] or {}).get('rms_px'),
                     'profile_span_px':(record['geometry'] or {}).get('span_px'),
                     'profile_status':record['geometry']['status'],
                     'geometry_warning':record['geometry'].get('warning',record['geometry'].get('reason',''))})
        # Verificación de integridad posterior, además de la lectura inicial.
        assert hashlib.sha256((root/s['original_file']).read_bytes()).hexdigest()==s['source_sha256']
    result['validation']={'source_hashes_verified':len(samples),'sample_count':len(samples),
                          'surface_count':sum(s['family']=='superficie' for s in samples),
                          'thresholds_from_ok_only':True,'label_used_for_processing':False,'geometry_warped':False}
    with (out/'resultados.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0].keys());writer.writeheader();writer.writerows(rows)
    # Comprobar que todos los recursos exportados existen y son legibles.
    image_count=0; profile_count=0
    for record in result['samples'].values():
        for name,file in record['files'].items():
            path=root/file
            if name=='perfil':
                assert 'profile-plot' in path.read_text(encoding='utf-8')
                assert (out/'plotly.min.js').is_file()
                profile_count+=1
            else:
                with Image.open(path) as im:
                    im.verify()
                image_count+=1
    result['validation']['readable_exported_images']=image_count
    result['validation']['readable_profile_charts']=profile_count
    (out/'resultados.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    table=['| Muestra | Textura activa | Color activo | Perfil RMS (px) |',
           '|---|---:|---:|---:|']
    for row in rows:
        values=[row['id'].replace('pc08_g3_','')]
        for name in ['bh15_fraction','color_fraction','profile_rms_px']:
            value=row[name]
            values.append('—' if value is None else (f'{value*100:.2f} %' if 'fraction' in name else f'{value:.2f}'))
        if row['geometry_warning'] and row['profile_rms_px'] is not None:
            values[-1]+=' ⚠'
        table.append('| '+' | '.join(values)+' |')
    report='''# PC08 · prueba de textura, color y geometría

Prueba exploratoria sobre 21 imágenes de una sola familia sintética. Las
etiquetas se usan al presentar los resultados; no deciden el procesamiento.

## Hallazgos de esta ejecución

- El black-hat resalta poros, marcas y mal pulido, pero sus respuestas se
  solapan. Los componentes pequeños no equivalen a un conteo de poros: huellas
  y textura normal también los producen. No usar una fracción activa como clase.
- La distancia a/b separa las dos variantes cromáticas quemadas de las once
  superficies restantes en este conjunto. Cambiar el umbral cambia mucho el
  área resaltada; esa área no representa daño físico ni precisión del detector.
- El perfil del lomo refleja las dos variantes onduladas. En las dos variantes
  quemadas se marca interferencia cromática: el trazador puede seguir color
  dentro de la hoja. Se conservan esos fallos para revisar, sin inferir deformación.
- En canto, la referencia OK permite descartar el contraste de 22 niveles,
  que seguía parte del fondo. El primer contraste estable del barrido es 60.
  Con ese ajuste, los enconchados muestran un arco amplio y las ampollas una
  desviación localizada. El apoyo, la sombra y la reflectancia siguen influyendo.
- No se estima torsión 3D desde las tres vistas oblicuas disponibles.

## Método reproducible

Ancho común 1376 px con reducción isotrópica AREA, nunca registro ni homografía.
Originales conservados y verificados por SHA-256. Los filtros se calculan antes
de restringir la evaluación a la ventana interior erosionada 8 px. Las escalas
visuales nuevas son fijas. El comparador anterior conserva sus recortes nativos.

Black-hat con kernels elípticos 7/15/31; umbral por kernel = máximo de 10 y
percentil 99,5 del OK. Paso alto: gris menos gaussiano sigma 4; umbral absoluto
máximo de 4 y percentil 99,5 del OK. Se comparan márgenes 4/8/12 sin recalibrar.
Color: distancia euclidiana de a/b a la mediana OK, excluyendo L; no es ΔE completo.
Umbral = máximo de 12 y percentil 99,5 del OK; barrido 8/12/16.

Lomo: costura suave de gradiente vertical positivo en banda fija, x=220…1030.
Canto: primera transición oscura con tres filas consecutivas, x=130…1000.
Se elige el primer contraste 22/40/60/80/100 con cobertura >=98%, RMS <1 px y
rango <4 px en OK. Es un control del trazador, no una tolerancia de producto.
Se ajusta una recta a cada perfil solo para calcular/representar residuos;
no se modifica la geometría de la imagen. Las curvas comparten ejes por vista.
La extensión sobre media cresta es un descriptor exploratorio, sin clasificador.

## Resultados

'''+ '\n'.join(table)+'\n\n⚠ Perfil con interferencia cromática: no interpretar su RMS como deformación.\n\n## Límites\n\n'+ '\n'.join('- '+v for v in result['limitations'])+'''

## Repetir

`python tools/experiment_pc08_branches.py --panel <carpeta-del-panel>`

Se exportan JSON/CSV, overlays, curvas HTML con Plotly local y perfiles CSV.
No se entrena un modelo ni se generan nuevas imágenes de producto.
'''
    (out/'README.md').write_text(report,encoding='utf-8')
    # El panel embebe los resultados, sin dependencia de un servicio de cálculo.
    data['experiments']=result
    template=(Path(__file__).parent/'pc08_analysis'/'dataset.html').read_text(encoding='utf-8')
    (root/'index.html').write_text(template.replace('__DATASET_JSON__',json.dumps(data,ensure_ascii=False,allow_nan=False).replace('<','\\u003c')),encoding='utf-8')
    print(json.dumps({'validation':result['validation'],'calibration':result['calibration'],'rows':rows},ensure_ascii=False,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--panel',type=Path,required=True)
    run(parser.parse_args().panel)
