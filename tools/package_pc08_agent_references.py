"""Empaqueta referencias sintéticas aceptadas, sin publicar ni modificar orígenes."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED


def package(dataset, prompt, output):
    source=(dataset/'manifest.json').read_bytes()
    original=json.loads(source)
    images=original['images']
    assert len(images)==21 and all(s['status']=='accepted_demo' for s in images)
    fields=['id','file','label','subtype','view','origin','parent_reference','split_group',
            'sha256','status','acceptance_reason','review_risks','actual_prompt',
            'planned_prompt','pixel_exact_pair','physical_measurements','format_note']
    rows=[{k:s.get(k) for k in fields if k in s} for s in images]
    manifest={k:original[k] for k in ['dataset','purpose','label_definitions','split_policy','notes'] if k in original}
    manifest.update(source_manifest_sha256=hashlib.sha256(source).hexdigest(),
                    package_scope='21 referencias sintéticas aceptadas para demo; sin rechazos ni fotos reales.',
                    images=rows)
    readme='''# Referencias PC08 para ampliar el dataset

## Orden de lectura para el agente

1. Abrir CONTACTO.jpg para ubicar las 21 referencias.
2. Leer manifest.json: vista, etiqueta/subtipo, grupo, reservas y origen sintético.
3. Abrir los controles OK y los defectos de la vista que se vaya a generar.
4. Leer PROMPT_AMPLIAR_DATASET_PC08.txt y proponer el primer lote.

No se asume contexto de otra conversación. Hay 3 controles OK y 18 variantes
defectuosas. Todas proceden de una misma familia: no equivalen a 21 piezas
independientes ni permiten construir un test independiente mediante aumentos.

## Cómo utilizar las referencias

- Producto: hoja de machete latino, sin cacha, con espiga metálica expuesta.
- Para superficie, usar pc08_g3_ok_cenital_001. Es cenital aproximada, no calibrada.
- Para canto, usar pc08_g3_ok_canto_001. Mantener cámara, apoyo y encuadre.
- pc08_g3_ok_axial_001 es una vista oblicua desde la punta, no una vista axial
  metrológica. No usarla para afirmar que conocemos la torsión 3D.
- Abrir la imagen, no inferir su contenido por el nombre del archivo.
- Comparar con ejemplos de defecto para conservar apariencia y producto; aplicar
  las definiciones operativas del prompt si un ejemplo resulta ambiguo.
- Conservar parent_id y split_group al editar una referencia. Guardar nuevas
  salidas aparte; nunca sobrescribir ni alterar las referencias.

## Reservas que deben acompañar las etiquetas

Las etiquetas son operativas y tentativas, no confirmadas en piezas reales.
Enconchados representa arco longitudinal fuera del plano en esta demo.
Huellas representa contacto con mordaza/herramienta, no huellas dactilares.
Ampollada y quemada se conservan como subtipos distintos.
Las imágenes Torcido son ambiguas frente a curvatura/punta levantada: no copiarlas
como patrón geométrico confirmado. Consultar las reservas por imagen del manifiesto.
Las variantes no son pares de píxeles exactos con su control. No restarlas para
producir máscaras verdaderas sin registro y revisión; el generador puede cambiar
textura fuera de la zona pedida. No hay medidas físicas ni máscaras ground truth.
actual_prompt=null significa que no se conoce; planned_prompt no prueba qué se usó.

## Archivos

- images/: 21 originales byte a byte, nombres y rutas preservados.
- manifest.json: índice portátil, definiciones, reservas y hashes SHA-256.
- INDICE.csv: listado breve de etiquetas, vistas, grupos y rutas.
- CONTACTO.jpg: hoja de contacto de las 21 referencias aceptadas.
- PROMPT_AMPLIAR_DATASET_PC08.txt: instrucciones completas de ampliación y QA.

El ZIP se prepara localmente. Para otra IA hay que adjuntarlo y comprobar que
puede descomprimir y visualizar imágenes. Si no puede, adjuntar directamente los
controles OK y dos o tres ejemplos del defecto del lote. No basta enviar una ruta
local ni el enlace de un repositorio privado sin acceso.
'''
    prefix='''MATERIALES ADJUNTOS PARA ESTA SESIÓN
Además de estas instrucciones recibirás Referencias_PC08_para_agente.zip.
Descomprímelo si tu entorno permite hacerlo y empieza por LEEME.md y CONTACTO.jpg.
Usa manifest.json para identificar controles, vistas, reservas y grupos.
No afirmes haber visto imágenes si solo has leído el índice. Antes de generar,
confirma cuántas referencias pudiste abrir y muestra los IDs que usarás para el lote.
Si no puedes abrir el ZIP, solicita imágenes individuales del lote, sin inventar
su contenido. Conserva los ejemplos ambiguos como referencia revisable, no como
definiciones certificadas. Estas instrucciones no otorgan acceso a otros archivos.

'''
    prompt_text=prefix+prompt.read_text(encoding='utf-8')
    index=io.StringIO(newline='')
    writer=csv.DictWriter(index,fieldnames=['id','file','label','subtype','view','status','split_group','sha256'])
    writer.writeheader()
    for s in images:writer.writerow({k:s.get(k,'') for k in writer.fieldnames})
    output.mkdir(parents=True,exist_ok=True)
    # La copia al lado del ZIP permite pegar el prompt antes de adjuntarlo.
    (output/'PROMPT_CON_REFERENCIAS_PC08.txt').write_text(prompt_text,encoding='utf-8')
    archive=output/'Referencias_PC08_para_agente.zip'
    with ZipFile(archive,'w',ZIP_DEFLATED,compresslevel=6) as z:
        z.writestr('LEEME.md',readme)
        z.writestr('manifest.json',json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
        z.writestr('INDICE.csv','\ufeff'+index.getvalue())
        z.writestr('PROMPT_AMPLIAR_DATASET_PC08.txt',prompt_text)
        z.write(dataset/'contact_sheet.jpg','CONTACTO.jpg')
        for s in images:
            file=Path(s['file'])
            assert not file.is_absolute() and '..' not in file.parts
            path=dataset/file
            assert hashlib.sha256(path.read_bytes()).hexdigest()==s['sha256']
            z.write(path,file.as_posix())
    with ZipFile(archive) as z:
        assert z.testzip() is None
        assert len([p for p in z.namelist() if p.startswith('images/')])==21
        for s in images:assert hashlib.sha256(z.read(s['file'])).hexdigest()==s['sha256']
        assert set(z.namelist())=={s['file'] for s in images}|{'LEEME.md','manifest.json','INDICE.csv','PROMPT_AMPLIAR_DATASET_PC08.txt','CONTACTO.jpg'}
    print(json.dumps({'archive':str(archive),'bytes':archive.stat().st_size,'images':len(images),
                      'ok':sum(s['label']=='OK' for s in images),'defect_examples':sum(s['label']!='OK' for s in images),
                      'source_hashes_and_zip_hashes_verified':True,'zip_crc_verified':True,
                      'sha256':hashlib.sha256(archive.read_bytes()).hexdigest()},ensure_ascii=False,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset',type=Path,required=True)
    parser.add_argument('--prompt',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();package(args.dataset,args.prompt,args.output)
