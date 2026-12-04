"""Tratamiento determinista de un inventario PC08; conserva geometría y originales."""
from __future__ import annotations
import argparse
import hashlib
import json
import shutil
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps


def odd(value):
    return max(3, int(round(value)) | 1)


def save(path, image):
    Image.fromarray(image).save(path, optimize=True)


def generate(dataset: Path, output: Path):
    data = json.loads((dataset / 'manifest.json').read_text(encoding='utf-8'))
    output.mkdir(parents=True, exist_ok=True)
    sources = output/'sources'; sources.mkdir(exist_ok=True)
    samples=[]
    for row in data['images']:
        source=dataset/row['file']
        digest=hashlib.sha256(source.read_bytes()).hexdigest()
        if digest!=row['sha256']:
            raise ValueError('El origen no coincide con su hash: '+row['id'])
        rgb=np.array(ImageOps.exif_transpose(Image.open(source)).convert('RGB'))
        height,width=rgb.shape[:2]
        view=row['view']
        if 'canto' in view:
            family='canto'; bounds=(.025,.42,.965,.555)
            purpose='Ventana del perfil longitudinal. Incluye fondo y sombra; los bordes son de imagen, no medidas físicas.'
        elif 'oblicua' in view or 'axial' in view:
            family='perspectiva'; bounds=(.32,.09,.68,.85)
            purpose='Ventana de la vista desde la punta. La perspectiva y el desenfoque limitan la lectura de torsión.'
        else:
            family='superficie'; bounds=(.025,.385,.795,.615)
            purpose='Ventana de la hoja sin la mayor parte de la espiga. Incluye un margen de fondo para conservar el contorno.'
        x0,y0,x1,y1=[round(v*s) for v,s in zip(bounds,[width,height,width,height])]
        crop=rgb[y0:y1,x0:x1].copy()
        gray=cv2.cvtColor(crop,cv2.COLOR_RGB2GRAY)
        scale=width/1376
        kernels=[odd(k*scale) for k in [7,15,31]]
        top=odd(21*scale); sigma=4*scale
        maps={'original':crop,'gris':gray,'clahe':cv2.createCLAHE(2,(16,4)).apply(gray)}
        raw={}
        # No máscara, registro entre imágenes, homografía ni corrección de forma.
        # Se omite una franja de cálculo del percentil para reducir efectos de borde.
        margin=max(1,min(odd(16*scale),gray.shape[0]//6))
        valid=np.zeros(gray.shape,bool);valid[margin:-margin,margin:-margin]=True
        limits={}
        def visual(name,array):
            raw[name]=array
            limit=max(float(np.percentile(array[valid],99.5)),1.)
            limits[name]=limit
            return np.clip(array.astype(np.float32)*255/limit,0,255).astype(np.uint8)
        for nominal,k in zip([7,15,31],kernels):
            maps[f'blackhat-{nominal}']=visual(f'blackhat-{nominal}',cv2.morphologyEx(gray,cv2.MORPH_BLACKHAT,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(k,k))))
        maps['tophat']=visual('tophat',cv2.morphologyEx(gray,cv2.MORPH_TOPHAT,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(top,top))))
        raw['highpass']=gray.astype(np.float32)-cv2.GaussianBlur(gray,(0,0),sigma).astype(np.float32)
        maps['highpass']=np.clip(128+4*raw['highpass'],0,255).astype(np.uint8)
        maps['sobel']=visual('sobel',cv2.magnitude(cv2.Sobel(gray,cv2.CV_32F,1,0,ksize=3),cv2.Sobel(gray,cv2.CV_32F,0,1,ksize=3)))
        maps['canny']=cv2.Canny(gray,40,100)
        maps['brillo']=crop.copy()
        bright=gray>=235
        maps['brillo'][bright]=(crop[bright]*.35+np.array([255,130,48])*.65).astype(np.uint8)
        directory=output/'samples'/row['id'];directory.mkdir(parents=True,exist_ok=True)
        files={}
        for key,array in maps.items():
            path=directory/(key+'.png');save(path,array)
            files[key]=path.relative_to(output).as_posix()
        np.savez_compressed(directory/'respuestas.npz',gray=gray,valid_display_scale=valid,**raw)
        source_file=sources/(row['id']+source.suffix)
        shutil.copyfile(source,source_file)
        context=rgb.copy()
        cv2.rectangle(context,(x0,y0),(x1-1,y1-1),(45,220,160),max(2,round(width/500)))
        context_image=Image.fromarray(context);context_image.thumbnail((1200,800))
        context_image.save(directory/'contexto.jpg',quality=90)
        record={
            'id':row['id'],'label':row['label'],'subtype':row.get('subtype',''),
            'view':view,'family':family,'purpose':purpose,'source_size':[width,height],
            'source_sha256':digest,'original_file':source_file.relative_to(output).as_posix(),
            'context_file':(directory/'contexto.jpg').relative_to(output).as_posix(),
            'roi_xyxy':[x0,y0,x1,y1],'crop_size':[x1-x0,y1-y0],
            'roi_method':'Ventana rectangular por familia de vista; no segmentación de la hoja ni máscara de defecto.',
            'files':files,'native_responses':(directory/'respuestas.npz').relative_to(output).as_posix(),
            'parameters':{'blackhat_kernels':kernels,'tophat_kernel':top,'highpass_sigma':sigma,'canny':[40,100],'clahe':[2,16,4],'bright_gray_threshold':235},
            'display_p995':limits,'review_risks':row.get('review_risks',[]),
            'stats':{'roi_fraction':crop.shape[0]*crop.shape[1]/(width*height),'mean_gray':float(gray.mean()),'std_gray':float(gray.std()),'bright_fraction':float(bright.mean()),'canny_fraction':float((maps['canny']>0).mean())},
            'split_group':row['split_group'],'geometry_warped':False,'prediction':None,
        }
        # Pruebas de integridad útiles: origen intacto y RGB del recorte idéntico.
        if digest!=hashlib.sha256(source.read_bytes()).hexdigest():raise RuntimeError('Origen modificado')
        if not np.array_equal(np.array(Image.open(directory/'original.png')),rgb[y0:y1,x0:x1]):raise RuntimeError('Recorte RGB alterado')
        for array in maps.values():
            if array.shape[:2]!=crop.shape[:2]:raise RuntimeError('Vista desalineada')
        (directory/'manifest.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        samples.append(record)
        print(row['id'],flush=True)
    result={'title':'Lupa · Análisis del dataset sintético PC08','samples':samples,'count':len(samples),'scope':'Filtros deterministas, etiquetas sintéticas aportadas por el dataset y ventanas de exploración; sin modelo entrenado ni clasificación automática.','software':{'opencv':cv2.__version__,'numpy':np.__version__},'source_manifest_sha256':hashlib.sha256((dataset/'manifest.json').read_bytes()).hexdigest(),'validation':{'source_hashes_verified':True,'native_rgb_crops_identical':True,'all_filter_sizes_match':True,'sample_count':len(samples)}}
    (output/'dataset.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    template=(Path(__file__).parent/'pc08_analysis'/'dataset.html').read_text(encoding='utf-8')
    (output/'index.html').write_text(template.replace('__DATASET_JSON__',json.dumps(result,ensure_ascii=False).replace('<','\\u003c')),encoding='utf-8')
    (output/'README.md').write_text('# Tratamiento de las 21 imágenes sintéticas\n\n'+result['scope']+'\n\nSe conserva RGB nativo, geometría y archivos originales. La ventana rectangular se configura por familia de vista e incluye fondo/sombra. Los kernels se escalan por ancho de imagen, sin equivalencia calibrada a milímetros. El percentil 99.5 ajusta visualizaciones por imagen: no comparar intensidades como puntuaciones de defecto.\n\nComando: `python tools/analyze_pc08_dataset.py --dataset <carpeta-del-inventario> --output <carpeta-del-panel>`\n',encoding='utf-8')
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    result=generate(args.dataset,args.output)
    print(json.dumps(result['validation']))
