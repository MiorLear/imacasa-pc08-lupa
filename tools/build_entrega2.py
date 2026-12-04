"""Genera los PDF del reporte detallado de la Entrega 2 con Chrome sin interfaz.

  python tools/build_entrega2.py            -> versión pública (docs/entrega2/Reporte_Detallado_Lupa_PC08.pdf)
  python tools/build_entrega2.py --privado  -> además la versión con token y fotos de la visita, escrita en
                                               ../imacasa-pc08-lupa-privado/entregables/entrega2/

Pública: el token se reemplaza por un aviso y las figuras con data-private se sustituyen por un recuadro.
Privada: el token sale de .env (API_TOKEN) y se incluyen las fotos. El HTML intermedio se borra al terminar.
"""
import html
import os
import re
import subprocess
import sys
from pathlib import Path

from entrega2_figs import FIGS

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / 'docs' / 'entrega2'
SRC = DOC / 'reporte_detallado.html'
PRIV = ROOT.parent / 'imacasa-pc08-lupa-privado' / 'entregables' / 'entrega2'
CHROME = Path(os.environ.get('CHROME', r'C:\Program Files\Google\Chrome\Application\chrome.exe'))
PUBLIC_TOKEN = '&lt;token entregado por separado&gt;'


def env_token():
    for line in (ROOT / '.env').read_text(encoding='utf-8').splitlines():
        if line.startswith('API_TOKEN='):
            return line.split('=', 1)[1].strip()
    raise SystemExit('API_TOKEN no está en .env')


def render(page, token, private):
    curl = html.escape((DOC / 'curl_contenedor.txt').read_text(encoding='utf-8'))
    page = page.replace('<pre id="curl"></pre>', f'<pre id="curl">{curl}</pre>')
    page = page.replace('{{TOKEN}}', token)
    if not private:
        ph = '<div class="priv-ph">Foto de la visita a planta: solo en la versión entregada al docente (no autorizada para publicación).</div>'
        page = re.sub(r'(<div data-private>.*?<figure[^>]*>)\s*<img[^>]*>', r'\1' + ph, page, flags=re.S)
    return page


def pdf(html_path, out):
    subprocess.run([str(CHROME), '--headless=new', '--disable-gpu', '--no-pdf-header-footer',
                    f'--print-to-pdf={out}', html_path.resolve().as_uri()], check=True, capture_output=True)
    print('ok', out)


def main():
    for name, fn in FIGS.items():
        (DOC / 'img' / name).write_text(fn(), encoding='utf-8')
    page = SRC.read_text(encoding='utf-8')
    builds = [(False, PUBLIC_TOKEN, DOC / 'Reporte_Detallado_Lupa_PC08.pdf')]
    if '--privado' in sys.argv:
        builds.append((True, html.escape(env_token()), PRIV / 'Reporte_Detallado_Lupa_PC08.pdf'))
    for private, token, out in builds:
        tmp = DOC / ('_build_privado.html' if private else '_build_publico.html')
        try:
            tmp.write_text(render(page, token, private), encoding='utf-8')
            out.parent.mkdir(parents=True, exist_ok=True)
            pdf(tmp, out)
        finally:
            tmp.unlink(missing_ok=True)


if __name__ == '__main__':
    main()
