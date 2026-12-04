"""Exporta un inventario ilustrado y legible para compartir con el equipo."""
from __future__ import annotations
import argparse
import io
import json
from collections import Counter
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle, PageBreak


def export(base: Path, output: Path):
    data = json.loads((base / "manifest.json").read_text(encoding="utf-8"))
    for name, file in [("Body", "segoeui.ttf"), ("Bold", "segoeuib.ttf"), ("Display", "georgia.ttf"), ("Mono", "consola.ttf")]:
        pdfmetrics.registerFont(TTFont(name, "C:/Windows/Fonts/" + file))
    ink, green, muted = map(colors.HexColor, ["#172321", "#165e48", "#53615b"])
    styles = {
        "title": ParagraphStyle("title", fontName="Display", fontSize=31, leading=37, textColor=ink, spaceAfter=18),
        "heading": ParagraphStyle("heading", fontName="Display", fontSize=23, leading=29, textColor=ink, spaceAfter=10),
        "body": ParagraphStyle("body", fontName="Body", fontSize=10, leading=14.5, textColor=ink, spaceAfter=9),
        "small": ParagraphStyle("small", fontName="Body", fontSize=9, leading=12.5, textColor=muted, spaceAfter=8),
        "prompt": ParagraphStyle("prompt", fontName="Body", fontSize=9, leading=12, textColor=ink, spaceAfter=8),
        "tag": ParagraphStyle("tag", fontName="Bold", fontSize=10, leading=14, textColor=green, spaceAfter=7),
        "id": ParagraphStyle("id", fontName="Mono", fontSize=8, leading=11, textColor=muted, spaceAfter=10),
    }
    def p(text, kind="body"):
        return Paragraph(escape(str(text)).replace("\n", "<br/>"), styles[kind])
    def photo(path, max_height=275):
        pic = PILImage.open(path).convert("RGB")
        stream = io.BytesIO()
        pic.save(stream, format="JPEG", quality=92)
        stream.seek(0)
        scale = min(499 / pic.width, max_height / pic.height)
        return Image(stream, width=pic.width*scale, height=pic.height*scale, hAlign="LEFT")
    story = [p("EQUIPO LUPA / IMACASA / PC08", "tag"), p("Inventario de imágenes sintéticas", "title"),
             p("21 imágenes seleccionadas para la demostración académica: tres referencias OK y dieciocho variantes defectuosas. Este archivo reúne imágenes, etiquetas de trabajo, observaciones visuales y prompts disponibles."),
             p("03 de diciembre de 2026", "small"), Spacer(1, 12)]
    counts = Counter(row["label"] for row in data["images"])
    cells = [[p("Categoría", "tag"), p("Imágenes", "tag")]] + [[p(k), p(v)] for k,v in counts.items()]
    table = Table(cells, colWidths=[400, 99], hAlign="LEFT")
    table.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"TOP"),("BOTTOMPADDING",(0,0),(-1,-1),5),("TOPPADDING",(0,0),(-1,-1),5),("LINEBELOW",(0,0),(-1,0),1,green),("LINEBELOW",(0,1),(-1,-1),.3,colors.HexColor("#c4c8c0"))]))
    story += [table, Spacer(1, 18), p("Cómo leer el inventario", "heading"),
              p("Las etiquetas describen la alteración que buscamos representar. Las reservas señalan ambigüedades, cambios de vista o desviaciones del prompt. Las ampollas se seleccionaron en vista de canto; las torsiones utilizan una perspectiva oblicua desde la punta."),
              p("Todas las variantes derivan de una misma familia sintética. No deben separarse entre entrenamiento y prueba como si fueran piezas independientes. Se conservan cinco intentos rechazados fuera de la selección.", "small")]
    for number, row in enumerate(data["images"], 1):
        story += [PageBreak(), p(f"SELECCIÓN {number:02d} / 21", "tag"), p(row["label"], "heading"), p(row["id"], "id"),
                  photo(base / row["file"]), Spacer(1, 12), p(f"Subtipo: {row.get('subtype', '')} | Vista: {row.get('view', '')}", "small"),
                  p(row.get("acceptance_reason", ""))]
        risk = row.get("review_risks") or row.get("risk") or row.get("qa_risk")
        if isinstance(risk, list):
            risk = " ".join(str(item) for item in risk)
        if risk:
            story.append(p("Reserva: " + str(risk), "small"))
        prompt = row.get("actual_prompt")
        title = "Prompt registrado como enviado"
        if not prompt:
            prompt = row.get("planned_prompt")
            title = "Prompt propuesto - envío exacto no registrado"
        story += [p(title, "tag"), p(prompt or "No se conserva un prompt exacto para esta referencia aportada al proyecto.", "prompt")]
    rejected = data.get("rejected_candidates", [])
    story += [PageBreak(), p("FUERA DE LA SELECCIÓN", "tag"), p("Intentos descartados", "heading"),
              p("Los cinco intentos rechazados se mantienen identificados en el HTML y en el paquete de trabajo para no confundirlos con las imágenes seleccionadas.")]
    qa = json.loads((base / "qa_review.json").read_text(encoding="utf-8"))
    # La estructura puede contener tanto objetos por ID como una lista de revisiones.
    def walk(node):
        if isinstance(node, dict):
            if str(node.get("status", "")).startswith("rejected") and (node.get("reason") or node.get("acceptance_reason")):
                yield node
            for value in node.values():
                yield from walk(value)
        elif isinstance(node, list):
            for item in node:
                yield from walk(item)
    seen = set()
    for row in walk(qa):
        reason = row.get("reason") or row.get("acceptance_reason")
        if reason in seen:
            continue
        seen.add(reason)
        story += [p(row.get("id") or row.get("candidate_label") or "Candidato descartado", "tag"), p(reason, "small")]
    def page(canvas, doc):
        canvas.saveState()
        canvas.setFillColor(green);canvas.rect(0,A4[1]-9,A4[0],9,fill=1,stroke=0)
        canvas.setFont("Body",8);canvas.setFillColor(muted)
        canvas.drawString(48,27,"Lupa / PC08 - Inventario sintético para el equipo")
        canvas.drawRightString(A4[0]-48,27,str(doc.page))
        canvas.restoreState()
    output.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(output),pagesize=A4,rightMargin=48,leftMargin=48,topMargin=37,bottomMargin=47,title="PC08 - Inventario sintético",author="Equipo Lupa")
    doc.build(story,onFirstPage=page,onLaterPages=page)
    return {"output":str(output.resolve()),"bytes":output.stat().st_size,"selected":len(data["images"])}


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    print(export(args.dataset,args.output))
