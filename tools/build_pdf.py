"""Genera el PDF del reporte desde docs/reporte/reporte.html (Playwright + Chromium).

  python tools/build_pdf.py publico   -> docs/reporte/CP1_EquipoLupa_PC08_publico.pdf
      sin fotos de la planta ni credenciales; es la versión que vive en el repo público.
  python tools/build_pdf.py privado [--out RUTA]
      versión de entrega: token de /info (leído de .env) y fotos de la visita
      (docs/reporte/img, que no se versiona en el repo público).

Requiere: pip install playwright && playwright install chromium
"""
from __future__ import annotations

import argparse
import html
import pathlib
import re

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]
REPORT = ROOT / "docs" / "reporte" / "reporte.html"
CURL_RAW = ROOT / "docs" / "evidencias" / "curl_tunel_resumen.txt"     # no versionado: trae el token
CURL_PUBLIC = ROOT / "docs" / "evidencias" / "curl_tunel_publico.txt"  # versionado: token enmascarado
TOKEN_PUBLIC = "&lt;token entregado al docente&gt;"
FOOTER = ('<div style="font-size:7.5pt;color:#888;width:100%;text-align:center">'
          'Equipo Lupa · PC08 Enderezado{extra} · <span class="pageNumber"></span>/<span class="totalPages"></span></div>')


def env_token() -> str:
    env = ROOT / ".env"
    for line in env.read_text(encoding="utf-8").splitlines():
        if line.startswith("API_TOKEN="):
            return line.split("=", 1)[1].strip()
    raise SystemExit("No hay API_TOKEN en .env")


def curl_block(path: pathlib.Path) -> str:
    text = html.escape(path.read_text(encoding="utf-8").strip())
    return "\n".join(f'<span class="h">{line}</span>' if line.startswith("$") else line for line in text.splitlines())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("version", choices=["publico", "privado"])
    ap.add_argument("--out")
    args = ap.parse_args()
    private = args.version == "privado"

    source = REPORT.read_text(encoding="utf-8")
    source = source.replace("{{TOKEN}}", env_token() if private else TOKEN_PUBLIC)
    if private:
        curl = curl_block(CURL_RAW)
        out = pathlib.Path(args.out) if args.out else ROOT / "docs" / "reporte" / "CP1_EquipoLupa_PC08.pdf"
    else:
        curl = curl_block(CURL_PUBLIC)
        out = pathlib.Path(args.out) if args.out else ROOT / "docs" / "reporte" / "CP1_EquipoLupa_PC08_publico.pdf"

    # se renderiza desde una copia temporal junto al original para que las rutas relativas sigan funcionando
    tmp = REPORT.with_name(f"_render_{args.version}.html")
    tmp.write_text(source, encoding="utf-8")
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(tmp.as_uri())
            page.evaluate("t => { document.getElementById('curl').innerHTML = t; }", curl)
            if not private:
                page.evaluate("""() => {
                  for (const img of document.querySelectorAll('[data-private] figure img')) {
                    const box = document.createElement('div');
                    box.className = 'priv-ph';
                    box.textContent = 'Foto de la visita: solo en la versión de entrega y en el repositorio privado del equipo';
                    img.replaceWith(box);
                  }
                  const note = document.createElement('p');
                  note.className = 'small';
                  note.style.margin = '10px 0 0';
                  note.textContent = 'Versión pública: sin fotos de la planta ni credenciales. La versión de entrega, completa, se envió al docente.';
                  document.querySelector('.cover table').after(note);
                }""")
            page.wait_for_timeout(400)
            page.pdf(path=str(out), format="A4", print_background=True, prefer_css_page_size=True,
                     display_header_footer=True, header_template="<span></span>",
                     footer_template=FOOTER.format(extra="" if private else " · versión pública"))
            browser.close()
    finally:
        tmp.unlink(missing_ok=True)
    print("ok", out)


if __name__ == "__main__":
    main()
