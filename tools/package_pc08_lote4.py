"""Empaqueta referencias del catálogo operativo para generar el Lote 4 con otra IA.

Lee el catálogo (51 imágenes), copia byte a byte una selección de controles OK y
ejemplos por clase, verifica hashes y genera un ZIP con LEEME, índice, contacto y
prompt. Prepara además una carpeta de 10 imágenes para adjuntar sin ZIP.
"""
import argparse
import csv
import hashlib
import io
import json
import shutil
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from PIL import Image, ImageDraw

OK_S = ['pc08_g3_ok_cenital_001'] + [f'pc08_l1_ok_00{i}' for i in range(1, 7)]
OK_C = ['pc08_g3_ok_canto_001'] + [f'pc08_l2_ok_canto_00{i}' for i in range(1, 5)]
DEFECTS = ['pc08_l1_golpes_001', 'pc08_l1_golpes_002', 'pc08_g3_golpes_001',
           'pc08_l1_huellas_001', 'pc08_g3_huellas_001',
           'pc08_l1_poros_001', 'pc08_g3_poros_001',
           'pc08_l2_ondulado_lomo_001', 'pc08_g3_ondulado_lomo_001',
           'pc08_l1_mal_pulido_001', 'pc08_g3_mal_pulido_001',
           'pc08_l2_quemada_001', 'pc08_g3_quemada_001',
           'pc08_l2_enconchados_001', 'pc08_g3_enconchados_001',
           'pc08_l2_ampollada_001', 'pc08_g3_ampollada_001']
DIRECT = ['pc08_l1_ok_001', 'pc08_l2_ok_canto_001', 'pc08_l1_golpes_002', 'pc08_l1_huellas_001',
          'pc08_l1_poros_001', 'pc08_l2_ondulado_lomo_001', 'pc08_l1_mal_pulido_001',
          'pc08_l2_quemada_001', 'pc08_l2_enconchados_001', 'pc08_l2_ampollada_001']

README = '''# Referencias PC08 · Lote 4

Orden de lectura:
1. CONTACTO.jpg: las {n} referencias con su id y etiqueta.
2. INDICE.csv / manifest.json: vista, etiqueta, familia (split_group) y rol.
3. PROMPT_LOTE4_PC08.txt: qué generar, en qué orden y en qué formato entregarlo.

Roles:
- control_ok_S / control_ok_C: bases OK de lotes previos. Úsalas como guía de cámara,
  encuadre, fondo y acabado. Las bases del Lote 4 deben ser generaciones NUEVAS.
- ejemplo_defecto: apariencia aceptada de cada clase. Orientativos; mandan las
  definiciones del prompt.
- ejemplo_rechazado: intento que NO cumplió (golpe demasiado grande y circular).

Las etiquetas son tentativas y todas las imágenes son sintéticas de un mismo
producto. No son fotografías de piezas reales ni tienen medidas físicas. Las
cajas de manifest.json (anotaciones_previas) son propuestas sin revisión.
No sobrescribas ni edites estas referencias; las salidas van en archivos nuevos.

Si tu entorno no abre ZIP, el equipo te enviará directamente las 10 imágenes de
adjuntar_directo/ (2 OK y un ejemplo por clase).
'''


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def package(dataset, prompt, output, rejected_zip):
    manifest = json.loads((dataset / 'manifest.json').read_text(encoding='utf-8'))
    by_id = {r['id']: r for r in manifest['images']}
    anns = {a['id']: a['regions'] for a in manifest.get('proposed_annotations', [])}
    roles = {**{i: 'control_ok_S' for i in OK_S}, **{i: 'control_ok_C' for i in OK_C},
             **{i: 'ejemplo_defecto' for i in DEFECTS}}
    rows, files = [], {}
    for sid, role in roles.items():
        r = by_id[sid]
        raw = (dataset / r['file']).read_bytes()
        assert sha(raw) == r['sha256'], sid
        name = 'images/' + Path(r['file']).name
        files[name] = raw
        rows.append({'id': sid, 'archivo': name, 'rol': role, 'vista': r['view'],
                     'etiquetas': r['labels'], 'split_group': r['split_group'],
                     'parent_id': r['parent_id'], 'width': r['width'], 'height': r['height'],
                     'sha256': r['sha256'], 'anotaciones_previas': anns.get(sid, [])})
    if rejected_zip:
        with ZipFile(rejected_zip) as z:
            meta = json.loads(z.read('manifest_lote1.json'))
            rej = next(m for m in meta['images'] if m.get('aceptada_o_rechazada') == 'rechazada')
            raw = z.read(rej['archivo'])
            assert sha(raw) == rej['sha256']
            name = 'rechazos/' + Path(rej['archivo']).name
            files[name] = raw
            rows.append({'id': rej['id'], 'archivo': name, 'rol': 'ejemplo_rechazado', 'vista': 'S',
                         'etiquetas': [], 'split_group': rej['split_group'], 'parent_id': rej['parent_id'],
                         'width': rej['width_px'], 'height': rej['height_px'], 'sha256': rej['sha256'],
                         'motivo_rechazo': rej['motivo_de_revision']})

    cols = 5
    sheet = Image.new('RGB', (cols * 300, ((len(rows) + cols - 1) // cols) * 205), '#e9eeeb')
    draw = ImageDraw.Draw(sheet)
    for i, r in enumerate(rows):
        x, y = (i % cols) * 300, (i // cols) * 205
        with Image.open(io.BytesIO(files[r['archivo']])) as src:
            im = src.convert('RGB')
            im.thumbnail((290, 145))
            sheet.paste(im, (x + (300 - im.width) // 2, y + 5))
        draw.text((x + 6, y + 153), r['id'], fill='#203337')
        draw.text((x + 6, y + 168), (', '.join(r['etiquetas']) or 'RECHAZADO')[:44], fill='#203337')
        draw.text((x + 6, y + 183), f"{r['rol']} · {r['vista']} · {r['split_group']}"[:44], fill='#55676a')
    buf = io.BytesIO()
    sheet.save(buf, 'JPEG', quality=88)

    index = io.StringIO(newline='')
    w = csv.writer(index)
    w.writerow(['id', 'archivo', 'rol', 'vista', 'etiquetas', 'split_group', 'width', 'height'])
    for r in rows:
        w.writerow([r['id'], r['archivo'], r['rol'], r['vista'], '; '.join(r['etiquetas']),
                    r['split_group'], r['width'], r['height']])

    prompt_text = prompt.read_text(encoding='utf-8')
    pkg = {'paquete': 'Referencias PC08 Lote 4', 'origen': 'catálogo operativo de 51 imágenes sintéticas',
           'manifest_catalogo_sha256': sha((dataset / 'manifest.json').read_bytes()),
           'aviso': 'Sintético, etiquetas tentativas; no acredita desempeño industrial.',
           'referencias': rows}

    output.mkdir(parents=True, exist_ok=True)
    archive = output / 'Referencias_PC08_Lote4.zip'
    with ZipFile(archive, 'w', ZIP_DEFLATED, compresslevel=6) as z:
        z.writestr('LEEME.md', README.format(n=len(rows)))
        z.writestr('PROMPT_LOTE4_PC08.txt', prompt_text)
        z.writestr('manifest.json', json.dumps(pkg, ensure_ascii=False, indent=2) + '\n')
        z.writestr('INDICE.csv', '﻿' + index.getvalue())
        z.writestr('CONTACTO.jpg', buf.getvalue())
        for name, raw in files.items():
            z.writestr(name, raw)
    with ZipFile(archive) as z:
        assert z.testzip() is None
        for r in rows:
            assert sha(z.read(r['archivo'])) == r['sha256']

    direct = output / 'adjuntar_directo'
    if direct.exists():
        shutil.rmtree(direct)
    direct.mkdir()
    for k, sid in enumerate(DIRECT, 1):
        r = by_id[sid]
        src = dataset / r['file']
        shutil.copyfile(src, direct / f'{k:02d}_{sid}{src.suffix}')
    (output / 'PROMPT_LOTE4_PC08.txt').write_text(prompt_text, encoding='utf-8')
    (output / 'CONTACTO_Lote4.jpg').write_bytes(buf.getvalue())
    print(json.dumps({'archive': str(archive), 'bytes': archive.stat().st_size, 'referencias': len(rows),
                      'por_rol': {k: sum(r['rol'] == k for r in rows) for k in set(roles.values()) | {'ejemplo_rechazado'}},
                      'adjuntar_directo': len(DIRECT), 'hashes_verificados': True}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dataset', type=Path, required=True)
    p.add_argument('--prompt', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--rejected-zip', type=Path, help='Lote1 ZIP para incluir el ejemplo rechazado')
    a = p.parse_args()
    package(a.dataset, a.prompt, a.output, a.rejected_zip)
