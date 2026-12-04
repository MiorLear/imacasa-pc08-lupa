"""Smoke test del dashboard contra un servidor local ya iniciado.

Variables: LUPA_BASE_URL, LUPA_QA_USER, LUPA_OPERATOR_USER y LUPA_TEST_PASSWORD.
El servidor de pruebas debe usar una base SQLite separada de los datos del equipo.
Requiere: pip install playwright; playwright install chromium.
"""
import csv
import io
import json
import os
import tempfile
import uuid
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

BASE = os.environ.get('LUPA_BASE_URL', 'http://127.0.0.1:8098').rstrip('/')
PASSWORD = os.environ['LUPA_TEST_PASSWORD']
OUTPUT = Path(tempfile.gettempdir()) / 'lupa-dashboard-qa'
OUTPUT.mkdir(exist_ok=True)


def login(page, user):
    page.goto(BASE + '/login')
    page.get_by_label('Usuario', exact=True).fill(user)
    page.get_by_label('Contraseña', exact=True).fill(PASSWORD)
    page.get_by_role('button', name='Iniciar sesión', exact=True).click()
    expect(page.get_by_role('heading', name='Cada pieza, una decisión.')).to_be_visible()
    expect(page.locator('#metric-total')).not_to_have_text('—')
    expect(page.locator('#conn')).to_have_text('Flujo demo conectado')


def no_overflow(page):
    assert not page.evaluate('document.documentElement.scrollWidth > innerWidth'), 'Desbordamiento horizontal'


with sync_playwright() as playwright:
    browser = playwright.chromium.launch()
    context = browser.new_context(viewport={'width':1440, 'height':1050})
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    login(page, os.environ.get('LUPA_QA_USER', 'calidad'))
    expect(page.get_by_role('button', name='Validación de calidad', exact=True)).to_be_visible()
    cookie = '; '.join(item['name'] + '=' + item['value'] for item in context.cookies(BASE))

    def concurrent_read(index):
        path = '/api/stats?horas=24' if index % 4 == 0 else '/api/history?limit=1&estacion=' + ['PC08', 'PC10', 'PC12'][index % 3]
        request = urllib.request.Request(BASE + path, headers={'Cookie': cookie})
        with urllib.request.urlopen(request, timeout=10) as response:
            assert response.status == 200
            json.load(response)

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(concurrent_read, range(48)))
    expect(page.locator('#live-piece')).not_to_have_text('—')
    initial = page.locator('#live-piece').inner_text()
    expect(page.locator('#live-piece')).not_to_have_text(initial, timeout=12000)
    page.get_by_role('button', name='Pausar vista', exact=True).click()
    frozen = page.locator('#live-piece').inner_text()
    count = page.locator('#metric-total').inner_text()
    expect(page.locator('#metric-total')).not_to_have_text(count, timeout=12000)
    expect(page.locator('#live-piece')).to_have_text(frozen)
    page.screenshot(path=str(OUTPUT / 'desktop.png'), full_page=True)
    no_overflow(page)
    page.get_by_role('button', name='Reanudar vista', exact=True).click()
    expect(page.locator('#live-piece')).not_to_have_text(frozen)
    page.get_by_role('button', name='PC10 Montaje', exact=True).click()
    expect(page.locator('#camera-label')).to_have_text('PC10 · Montaje')
    page.get_by_role('button', name='Vista de línea', exact=True).click()
    expect(page.locator('.card')).to_have_count(3)
    page.locator('.card').filter(has_text='PC08').get_by_role('button', name='Abrir estación').click()
    expect(page.locator('#camera-label')).to_have_text('PC08 · Enderezado')
    page.get_by_role('button', name='Ver historial', exact=True).click()
    filters = page.locator('#filters')
    filters.get_by_label('Veredicto', exact=True).select_option('REVISAR')
    page.get_by_role('button', name='Aplicar filtros', exact=True).click()
    expect(page.locator('#rows tr').first.locator('.pill')).to_have_text('REVISAR')
    for row in page.locator('#rows tr').all():
        expect(row.locator('td').nth(1)).to_have_text('PC08')
        expect(row.locator('.pill')).to_have_text('REVISAR')
    response = context.request.get(BASE + page.locator('#csv').get_attribute('href'))
    assert response.ok
    rows = list(csv.DictReader(io.StringIO(response.text())))
    assert rows and all(row['estacion'] == 'PC08' and row['veredicto'] == 'REVISAR' for row in rows)
    page.get_by_role('button', name='Ver imagen', exact=True).first.click()
    expect(page.get_by_role('dialog')).to_be_visible()
    page.get_by_role('button', name='Cerrar', exact=True).click()
    filters.get_by_label('Desde', exact=True).fill('2099-01-01')
    page.get_by_role('button', name='Aplicar filtros', exact=True).click()
    expect(page.locator('#rows')).to_contain_text('Sin resultados')
    page.get_by_role('button', name='Limpiar', exact=True).click()
    expect(page.locator('#rows tr').first.locator('.pill')).to_be_visible()
    page.get_by_role('button', name='Validación de calidad', exact=True).click()
    form = page.locator('#manual-form')
    piece = '<b>QA-' + uuid.uuid4().hex[:8] + '</b>'
    form.get_by_label('Identificador de la pieza', exact=True).fill(piece)
    form.get_by_label('Hallazgo', exact=True).select_option('GOLPE')
    form.get_by_label('Veredicto confirmado', exact=True).select_option('DEFECTO')
    form.locator('input[name="medida_mm"]').fill('1.20')
    page.get_by_role('button', name='Guardar validación', exact=True).click()
    expect(page.locator('#m-msg')).to_contain_text('Validación guardada')
    page.get_by_role('button', name='Trazabilidad', exact=True).click()
    expect(page.locator('#rows').get_by_text(piece, exact=True)).to_be_visible()
    assert page.locator('#rows td b').count() == 0, 'El ID de pieza debe mostrarse como texto, no HTML'
    page.get_by_role('button', name='Prueba de imagen', exact=True).click()
    page.get_by_role('button', name='Usar imagen de referencia', exact=True).click()
    expect(page.locator('#upload-preview')).to_be_visible()
    expect(page.locator('#upload-name')).to_contain_text('1944 × 991')
    expect(page.locator('#v-upload')).to_contain_text('MODELO PENDIENTE')
    page.get_by_role('button', name='Quitar imagen', exact=True).click()
    expect(page.locator('#dropzone')).to_be_visible()
    page.locator('#image-file').set_input_files({'name':'invalid.txt', 'mimeType':'text/plain', 'buffer':b'not-an-image'})
    expect(page.locator('#upload-message')).to_contain_text('Selecciona una imagen')
    for width, height in [(390,844), (768,1024)]:
        page.set_viewport_size({'width':width, 'height':height})
        for label in ['Inspección', 'Vista de línea', 'Trazabilidad', 'Validación de calidad', 'Prueba de imagen']:
            page.locator('#tabs').get_by_role('button', name=label, exact=label != 'Inspección').click()
            no_overflow(page)
        page.locator('#tabs button[data-v="live"]').click()
        page.screenshot(path=str(OUTPUT / f'mobile-{width}.png'), full_page=True)
        expect(page.locator('.mobile-logout')).to_be_visible()
    operator_context = browser.new_context(viewport={'width':1366, 'height':900})
    operator = operator_context.new_page()
    login(operator, os.environ.get('LUPA_OPERATOR_USER', 'operador'))
    expect(operator.get_by_role('button', name='Validación de calidad', exact=True)).to_have_count(0)
    forbidden = operator_context.request.post(BASE+'/api/manual', data={'estacion':'PC08','veredicto':'OK','pieza':'permission-check'})
    assert forbidden.status == 403
    anonymous = browser.new_context()
    assert anonymous.request.get(BASE+'/api/history').status == 401
    assert not errors, errors
    print(json.dumps({'result':'PASS','checks':['48 consultas concurrentes sin errores SQLite','flujo SSE y pausa','cambio de estación','integración de 3 estaciones','filtros y CSV','imagen de historial','historial vacío','validación QA y texto seguro','foto local sin inferencia ficticia','archivo inválido','móvil 390px y tablet 768px','permisos de operador y sesión'],'screenshots':str(OUTPUT),'javascript_errors':errors}, ensure_ascii=False))
    browser.close()
