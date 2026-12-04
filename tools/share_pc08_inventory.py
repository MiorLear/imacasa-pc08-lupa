"""Empaqueta el inventario local en un HTML autónomo sin modificar imágenes."""
from __future__ import annotations

import argparse
import base64
import html
import mimetypes
import re
from pathlib import Path


def bundle(source: Path, output: Path) -> dict:
    root = source.resolve().parent
    content = source.read_text(encoding="utf-8")
    cache: dict[str, str] = {}
    image_refs = set()

    def inline(match: re.Match) -> str:
        tag, attr, quoted = match.group(1), match.group(2), match.group(3)
        value = html.unescape(quoted)
        if value.startswith(("data:", "#", "http:", "https:", "mailto:")):
            return match.group(0)
        file = (root / value).resolve()
        if not file.is_relative_to(root) or not file.is_file():
            raise ValueError(f"Recurso local inválido: {value}")
        mime = {".webp": "image/webp", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}.get(file.suffix.lower()) or mimetypes.guess_type(file.name)[0] or "application/octet-stream"
        if value not in cache:
            cache[value] = f"data:{mime};base64," + base64.b64encode(file.read_bytes()).decode("ascii")
        extra = ""
        if mime.startswith("image/"):
            image_refs.add(value)
            if attr == "href":
                extra = ' data-preview="true" data-filename="' + html.escape(file.name, quote=True) + '"'
                if value.startswith("images/"):
                    return tag + attr + '="#"' + extra
        elif attr == "href":
            extra = ' download="' + html.escape(file.name, quote=True) + '"'
        return tag + attr + '="' + cache[value] + '"' + extra

    content = re.sub(r'(<[^>]*?\s)(src|href)="([^"]+)"', inline, content)
    content = content.replace(' target="_blank"', '').replace('loading="lazy"', 'loading="eager"')
    content = content.replace("<title>PC08 · Inventario Gemini v3</title>", "<title>PC08 · Inventario sintético para compartir</title>")
    content = content.replace('<div class="eyebrow">', '<div class="eyebrow">Archivo autónomo · imágenes incrustadas · ' , 1)
    modal = '''<style>
    #portable-preview{border:0;padding:20px;max-width:96vw;width:1200px;background:#fafaf6;color:#172321}
    #portable-preview::backdrop{background:#10201ce6}
    #portable-preview img{display:block;max-width:100%;max-height:76vh;margin:14px auto;object-fit:contain}
    .preview-bar{display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap}
    .preview-bar button,.preview-bar a{font:14px Consolas,monospace;padding:9px 15px;border:1px solid #53615b;background:transparent;color:#165e48;cursor:pointer}
    </style><dialog id="portable-preview" aria-label="Imagen ampliada"><div class="preview-bar"><strong id="portable-caption"></strong><a id="portable-download" download>Descargar imagen</a><form method="dialog"><button>Cerrar</button></form></div><img id="portable-image" alt="Imagen ampliada del inventario"></dialog>
    <script>
    document.querySelectorAll('a[data-preview]').forEach(link=>link.addEventListener('click',event=>{
      event.preventDefault();
      const modal=document.getElementById('portable-preview');
      const src=link.querySelector('img')?.src||link.href;
      document.getElementById('portable-image').src=src;
      document.getElementById('portable-caption').textContent=link.dataset.filename;
      const download=document.getElementById('portable-download');
      download.href=src;download.download=link.dataset.filename;
      modal.showModal();
    }));
    </script>'''
    content = content.replace("</html>", modal + "</html>")
    output.write_text(content, encoding="utf-8")
    return {"output": str(output.resolve()), "bytes": output.stat().st_size,
            "embedded_files": len(cache), "embedded_images": len(image_refs)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(bundle(args.input, args.output))
