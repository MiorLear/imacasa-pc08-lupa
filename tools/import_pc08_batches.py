"""Importa referencias y lotes sintéticos sin ejecutar contenido de los ZIP."""
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
from zipfile import ZipFile
from PIL import Image, ImageDraw


def run(base, archives, output):
    output.mkdir(parents=True,exist_ok=True)
    (output/'images').mkdir(exist_ok=True)
    records=[];rejected=[];annotations=[]
    original=json.loads((base/'manifest.json').read_text(encoding='utf-8'))
    def add(meta,raw,batch):
        digest=hashlib.sha256(raw).hexdigest()
        # Algunos generadores no pueden calcular SHA-256: se acepta null y se registra.
        if meta.get('sha256'):assert digest==meta['sha256'],meta['id']+' hash incorrecto'
        else:meta={**meta,'sha256':digest,'sha256_origen':'calculado_al_importar'}
        with Image.open(io.BytesIO(raw)) as im:
            im.verify()
        with Image.open(io.BytesIO(raw)) as im:w,h=im.size
        if 'width_px' in meta:assert [w,h]==[meta['width_px'],meta['height_px']],meta['id']+' tamaño incorrecto'
        sid=meta['id'];assert sid.replace('_','').isalnum(),sid
        path=output/'images'/(sid+'.'+Image.open(io.BytesIO(raw)).format.lower().replace('jpeg','jpg'))
        if path.exists():assert path.read_bytes()==raw
        else:path.write_bytes(raw)
        labels=meta.get('etiquetas_observadas_tentativas') or [meta['label']]
        view=meta.get('view_id') or ('C' if 'canto' in meta.get('view','') else 'T' if 'oblicua' in meta.get('view','') else 'S')
        row={'id':sid,'file':path.relative_to(output).as_posix(),'labels':labels,
             'view':view,'view_description':meta.get('view',view),'batch':batch,
             'family_id':meta.get('family_id',meta.get('split_group')),'parent_id':meta.get('parent_id',meta.get('parent_reference')),
             'split_group':meta['split_group'],'width':w,'height':h,'sha256':digest,
             'source_type':'synthetic','label_status':'referencia_tentativa','review_status':'aceptada_por_generador_pendiente_revision',
             'notes':meta.get('review_risks',[]),'source_metadata':meta}
        records.append(row)
    for row in original['images']:add(row,(base/row['file']).read_bytes(),'Base original')
    for archive in archives:
        with ZipFile(archive) as z:
            assert sum(i.file_size for i in z.infolist())<200_000_000
            for i in z.infolist():
                p=PurePosixPath(i.filename)
                assert not p.is_absolute() and '..' not in p.parts and '\\' not in i.filename and ':' not in i.filename
            manifest_name=next(n for n in z.namelist() if n.startswith('manifest_lote') and n.endswith('.json'))
            manifest=json.loads(z.read(manifest_name))
            ann_name=next((n for n in z.namelist() if n.startswith('anotaciones_propuestas') and n.endswith('.json')),None)
            proposed=json.loads(z.read(ann_name)) if ann_name else {'annotations':[]}
            for a in proposed['annotations']:
                annotations.append({**a,'status':'propuesta_no_ground_truth','source_archive':archive.name})
            for meta in manifest['images']:
                if meta.get('aceptada_o_rechazada')!='aceptada':
                    rejected.append({'archive':archive.name,'metadata':meta});continue
                add(meta,z.read(meta['archivo']),archive.stem.split('_')[0])
            rawdir=output/'provenance'/archive.stem;rawdir.mkdir(parents=True,exist_ok=True)
            for name in filter(None,[manifest_name,ann_name]):(rawdir/name).write_bytes(z.read(name))
            (rawdir/'archive_sha256.txt').write_text(hashlib.sha256(archive.read_bytes()).hexdigest(),encoding='utf-8')
    ids={r['id'] for r in records};assert len(ids)==len(records)
    for a in annotations:
        r=next((r for r in records if r['id']==a['id']),None)
        if not r:continue
        for reg in a['regions']:
            x0,y0,x1,y1=reg['bbox_xyxy']
            reg['within_image']=0<=x0<x1<=r['width'] and 0<=y0<y1<=r['height']
    result={'version':1,'images':records,'rejected':rejected,'proposed_annotations':annotations,
            'notes':['Las etiquetas y cajas son referencias tentativas, no salidas de inferencia.',
                     'Las variantes y vistas de una base comparten grupo. Los grupos declarados no demuestran independencia real.']}
    (output/'manifest.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    sheet=Image.new('RGB',(1200,((len(records)+3)//4)*190),'#e9eeeb');draw=ImageDraw.Draw(sheet)
    for i,r in enumerate(records):
        x=(i%4)*300;y=(i//4)*190
        with Image.open(output/r['file']) as source:
            im=source.convert('RGB');im.thumbnail((290,145));sheet.paste(im,(x+(300-im.width)//2,y+5))
        draw.text((x+6,y+151),r['id'],fill='#203337');draw.text((x+6,y+166),', '.join(r['labels'])[:40],fill='#203337')
    sheet.save(output/'contact_sheet.jpg',quality=90)
    report={'images':len(records),'new_images':sum(r['batch']!='Base original' for r in records),'rejected':len(rejected),
            'unique_hashes':len({r['sha256'] for r in records}),'proposed_annotations':len(annotations),
            'invalid_proposed_boxes':sum(not reg['within_image'] for a in annotations for reg in a['regions'] if 'within_image' in reg)}
    (output/'import_report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True);p.add_argument('--archives',nargs='+',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();run(a.base,a.archives,a.output)
