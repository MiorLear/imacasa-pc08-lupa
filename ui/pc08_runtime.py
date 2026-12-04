"""Catálogo privado y análisis exploratorio. Las etiquetas NO entran al analizador."""
import hashlib
import io
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

MAX_BYTES=15*1024*1024
MAX_PIXELS=30_000_000
Image.MAX_IMAGE_PIXELS=MAX_PIXELS
CLASS_NAMES=['Golpes','Huellas','Poros','Ondulado del lomo','Enconchados','Torcido','Mal pulido','Hoja ampollada/quemada']


class SampleCatalog:
    def __init__(self,directory):
        self.root=Path(directory).resolve()
        path=self.root/'manifest.json'
        self.items=json.loads(path.read_text(encoding='utf-8'))['images'] if path.is_file() else []
        self.by_id={s['id']:s for s in self.items}
        for item in self.items:
            target=(self.root/item['file']).resolve()
            if not target.is_relative_to(self.root) or not target.is_file():raise ValueError('Referencia fuera del catálogo')
            if hashlib.sha256(target.read_bytes()).hexdigest()!=item['sha256']:raise ValueError('Referencia alterada: '+item['id'])

    def public(self,item):
        return {**{k:item[k] for k in ['id','labels','view','batch','width','height','family_id','split_group','label_status']},
                'image_url':'/api/samples/'+item['id']+'/image'}

    def read(self,sid):
        row=self.by_id[sid]
        return (self.root/row['file']).read_bytes()


def prepare_image(raw):
    if not raw or len(raw)>MAX_BYTES:raise ValueError('Selecciona una imagen de hasta 15 MB.')
    try:
        with Image.open(io.BytesIO(raw)) as src:
            if src.format not in ('JPEG','PNG','WEBP'):raise ValueError('Solo se admiten JPG, PNG y WebP.')
            if src.width*src.height>MAX_PIXELS:raise ValueError('La imagen supera 30 megapíxeles.')
            im=ImageOps.exif_transpose(src).convert('RGB');im.load()
    except (Image.DecompressionBombError,Image.DecompressionBombWarning) as exc:
        raise ValueError('La imagen supera el límite de resolución.') from exc
    except ValueError:raise
    except Exception as exc:raise ValueError('No se pudo leer la imagen.') from exc
    output=io.BytesIO();im.save(output,format='JPEG',quality=96)
    return im,output.getvalue()


def analyze_image(im,view):
    """Reglas sin metadatos de clase, nombre de archivo o cajas propuestas."""
    if view not in ('S','C','T'):raise ValueError('Selecciona una vista válida.')
    w,h=im.size;scale=min(1.,1376/w)
    rgb=np.array(im.resize((round(w*scale),round(h*scale)),Image.Resampling.LANCZOS))
    gray=cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY);height,width=gray.shape
    checks=[{'class':c,'status':'no_evaluable_en_esta_vista','probability':None,'region_ids':[]} for c in CLASS_NAMES]
    result={'method':'pc08-exploratorio-0.3','trained_model':False,'probabilities_calibrated':False,
            'coordinate_space':'imagen_normalizada_por_orientacion_exif','image_size':[w,h],
            'view':view,'checks':checks,'regions':[],'hypotheses':[],'metrics':{},
            'coverage':'parcial','message':'Análisis exploratorio; requiere revisión de calidad.'}
    if view!='S':
        result['message']='Captura conservada. El perfil y la torsión requieren una referencia geométrica y calibración; esta ruta aún no está conectada.'
        return result
    if width<400 or height<150:
        result['message']='Resolución insuficiente para este análisis.';return result
    # Ventana manual común de la pose de referencia. No segmentar por brillo:
    # una coloración oscura o una cavidad no debe desaparecer de la evaluación.
    # No se usa la etiqueta, el ID ni las cajas propuestas para posicionarla.
    polygon=np.array([[.096,.443],[.752,.462],[.752,.542],[.225,.563],[.153,.543],[.115,.512]])
    points=np.round(polygon*np.array([width,height])).astype(np.int32)
    filled=np.zeros_like(gray);cv2.fillPoly(filled,[points],1)
    region=cv2.erode(filled,np.ones((13,13),np.uint8))>0
    result['coverage']='ventana_interior_estandar'
    result['capture_assumption']='Ventana fija de la captura horizontal de referencia. No es segmentación automática; verificar encuadre y superficie cubierta.'
    if region.sum()<1000:
        result['message']='La superficie útil es insuficiente.';return result
    bh=cv2.morphologyEx(gray,cv2.MORPH_BLACKHAT,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(15,15)))
    response=(bh>18)&region
    active=np.zeros_like(region)
    for y in range(0,height-31,16):
        for x in range(0,width-63,32):
            m=region[y:y+32,x:x+64]
            if m.mean()>.75 and response[y:y+32,x:x+64][m].mean()>.08:active[y:y+32,x:x+64]=True
    active&=region
    lab=cv2.cvtColor(rgb.astype(np.float32)/255,cv2.COLOR_RGB2LAB)
    chroma=np.linalg.norm(lab[:,:,1:3],axis=2)
    color=(chroma>14)&region
    def regions(binary,kind,min_area,group):
        grouped=cv2.dilate(binary.astype(np.uint8),np.ones((group,group),np.uint8))
        nn,ll,ss,_=cv2.connectedComponentsWithStats(grouped,8)
        out=[]
        for i in range(1,nn):
            yy,xx=np.where((ll==i)&binary)
            if len(xx)<min_area:continue
            out.append((int(xx.min()),int(yy.min()),int(xx.max()+1),int(yy.max()+1),len(xx)))
        ids=[]
        for x0,y0,x1,y1,area in sorted(out,key=lambda b:b[4],reverse=True)[:30]:
            rid='R'+str(len(result['regions'])+1);ids.append(rid)
            result['regions'].append({'id':rid,'kind':kind,'bbox_xyxy':[max(0,int(x0/scale)),max(0,int(y0/scale)),min(w,int(np.ceil(x1/scale))),min(h,int(np.ceil(y1/scale)))],
                                      'activated_pixels_analysis':area,'probability':None})
        return ids
    texture_ids=regions(active,'textura_sin_tipificar',32,5)
    color_ids=regions(color,'alteracion_cromatica',80,21)
    for c in checks:
        if c['class'] in ['Golpes','Huellas','Poros','Mal pulido']:
            c.update(status='pendiente_clasificacion_ml' if texture_ids else 'sin_indicio_en_ventana_no_concluyente',region_ids=texture_ids)
        elif c['class']=='Hoja ampollada/quemada':
            c.update(status='indicio_cromatico_compatible_quemada' if color_ids else 'sin_indicio_cromatico_no_concluyente',region_ids=color_ids,subtype_evaluated='quemada')
    if color_ids:result['hypotheses'].append('Alteración cromática compatible con quemada')
    if texture_ids:result['hypotheses'].append('Textura por clasificar: golpe, huella, poro o mal pulido')
    result['metrics']={'interior_pixels':int(region.sum()),'texture_fraction':float(response[region].mean()),'chroma_fraction':float(color[region].mean()),'mask_method':'ventana_manual_normalizada_pose_estandar','thresholds':{'blackhat':18,'chroma_ab':14,'texture_tile_fraction':.08}}
    return result
