"""Imagenes sinteticas (SVG) para el demo: no hay fotos etiquetadas todavia.

Cada vista corresponde a una camara de la propuesta de captura PC08:
  superior-difusa / superior-rasante : camara cenital, hoja plana sobre fondo mate
  perfil-contraluz                   : camara a ras de la placa de referencia, panel de luz detras
  canto-contraluz                    : vista desde la punta, seccion transversal sobre la placa
Las cajas y cotas son lo que dibujaria la inferencia real.
"""
from __future__ import annotations

import random

W, H = 640, 360


def _blade_path(with_handle: bool) -> str:
    # Hoja tipo machete recto: espiga a la izquierda, punta curva a la derecha
    blade = "M150,150 L520,140 Q590,138 600,175 Q560,205 520,205 L150,210 Z"
    tang = "M70,160 L150,155 L150,205 L70,200 Z" if not with_handle else ""
    return blade, tang


def _top(view: str, defect: str | None, label: str, conf: float, rng: random.Random, with_handle: bool) -> str:
    blade, tang = _blade_path(with_handle)
    rasante = view == "superior-rasante"
    stripes = ""
    if rasante:  # la luz rasante marca la textura de pulido como vetas
        for i in range(14):
            y = 150 + i * 4
            stripes += f'<line x1="160" y1="{y}" x2="560" y2="{y-3}" stroke="#ffffff" stroke-opacity="0.07"/>'
    handle = ""
    if with_handle:
        handle = ('<rect x="40" y="150" width="120" height="58" rx="14" fill="#c9a26b"/>'
                  '<circle cx="70" cy="179" r="5" fill="#8a8f96"/><circle cx="100" cy="179" r="5" fill="#8a8f96"/>'
                  '<circle cx="130" cy="179" r="5" fill="#8a8f96"/>')
    holes = "" if with_handle else ('<circle cx="90" cy="180" r="5" fill="#15181c"/>'
                                    '<circle cx="115" cy="180" r="5" fill="#15181c"/>')
    mark = ""
    if defect:
        bx = rng.randint(200, 480)
        by = rng.randint(152, 182)
        bw = rng.randint(26, 60) if defect not in ("MAL_PULIDO", "QUEMADA", "MAL_ACABADO", "OXIDO_HOJA", "MAL_INYECTADO") else rng.randint(90, 160)
        bh = rng.randint(16, 26)
        if defect == "QUEMADA":
            mark += f'<ellipse cx="{bx+bw/2}" cy="{by+bh/2}" rx="{bw/2}" ry="{bh/2}" fill="#6b5bd6" fill-opacity="0.35"/>'
            mark += f'<ellipse cx="{bx+bw/2}" cy="{by+bh/2}" rx="{bw/3}" ry="{bh/3}" fill="#c9a227" fill-opacity="0.35"/>'
        elif defect in ("GOLPE", "AMPOLLADA", "PORO"):
            r = 3 if defect == "PORO" else 7
            mark += f'<circle cx="{bx+bw/2}" cy="{by+bh/2}" r="{r}" fill="#000" fill-opacity="0.45"/>'
            mark += f'<circle cx="{bx+bw/2-2}" cy="{by+bh/2-2}" r="{r}" fill="#fff" fill-opacity="0.35"/>'
        elif defect in ("MAL_PULIDO", "MAL_ACABADO"):
            mark += f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" fill="#5c636b" fill-opacity="0.55"/>'
        else:
            mark += f'<path d="M{bx+4},{by+bh/2} q{bw/4},-8 {bw/2},0 t{bw/2-8},0" stroke="#2a2f35" stroke-width="3" fill="none"/>'
        mark += (f'<rect x="{bx-4}" y="{by-4}" width="{bw+8}" height="{bh+8}" fill="none" stroke="#ff4d3d" stroke-width="2.5"/>'
                 f'<rect x="{bx-4}" y="{by-24}" width="{max(120, len(label)*7+50)}" height="20" fill="#ff4d3d"/>'
                 f'<text x="{bx+2}" y="{by-10}" font-size="12" font-family="Segoe UI,Arial" fill="#fff">{label} {conf:.0%}</text>')
    bg = "#1b1f24" if not rasante else "#0d0f12"
    grad = ('<linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#e9edf1"/>'
            '<stop offset="0.5" stop-color="#aeb6bf"/><stop offset="1" stop-color="#d9dee3"/></linearGradient>')
    if rasante:
        grad = ('<linearGradient id="g" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#7d8790"/>'
                '<stop offset="1" stop-color="#3a4148"/></linearGradient>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}"><defs>{grad}</defs>'
            f'<rect width="{W}" height="{H}" fill="{bg}"/>'
            f'<path d="{tang}" fill="url(#g)"/>{holes}<path d="{blade}" fill="url(#g)"/>{stripes}{handle}{mark}'
            f'<g stroke="#4cc38a" stroke-width="2"><line x1="20" y1="330" x2="120" y2="330"/>'
            f'<line x1="20" y1="324" x2="20" y2="336"/><line x1="120" y1="324" x2="120" y2="336"/></g>'
            f'<text x="20" y="318" font-size="11" font-family="Segoe UI,Arial" fill="#4cc38a">100 mm (patron)</text>'
            f'<text x="{W-12}" y="22" text-anchor="end" font-size="12" font-family="Consolas,monospace" fill="#8b949e">{view}</text></svg>')


def _profile(defect: str | None, label: str, measure: float | None) -> str:
    # Hoja vista de lado apoyada sobre la placa; la rendija iluminada es el defecto
    base_y = 250
    if defect == "TORCIDO":
        path = f"M60,{base_y} Q330,{base_y} 590,{base_y-46}"
        gap_x, gap_top = 590, base_y - 46
    elif defect == "ONDULADO_LOMO":
        path = f"M60,{base_y} q60,-14 120,0 t120,0 t120,0 t120,0 t50,0"
        gap_x, gap_top = 120, base_y - 7
    else:
        path = f"M60,{base_y} L590,{base_y}"
        gap_x, gap_top = None, None
    dim = ""
    if gap_x is not None and measure is not None:
        dim = (f'<line x1="{gap_x+16}" y1="{base_y}" x2="{gap_x+16}" y2="{gap_top}" stroke="#ff4d3d" stroke-width="2"/>'
               f'<text x="{min(gap_x+22, 520)}" y="{(base_y+gap_top)/2+4 if defect=="TORCIDO" else gap_top-12}" font-size="13" '
               f'font-family="Segoe UI,Arial" fill="#ff4d3d">{label}: {measure:.1f} mm</text>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}">'
            f'<rect width="{W}" height="{H}" fill="#f4f7fb"/>'
            f'<rect x="0" y="{base_y+4}" width="{W}" height="{H-base_y}" fill="#3b3f45"/>'
            f'<path d="{path}" stroke="#111" stroke-width="7" fill="none" stroke-linecap="round"/>{dim}'
            f'<text x="{W-12}" y="22" text-anchor="end" font-size="12" font-family="Consolas,monospace" fill="#57606a">perfil-contraluz</text>'
            f'<text x="12" y="22" font-size="12" font-family="Segoe UI,Arial" fill="#57606a">placa de referencia (granito)</text></svg>')


def _edge(defect: str | None, label: str, measure: float | None) -> str:
    base_y = 230
    sag = 26 if defect == "ENCONCHADO" else 0
    path = f"M170,{base_y} Q320,{base_y - 2*sag} 470,{base_y}"
    dim = ""
    if sag and measure is not None:
        dim = (f'<line x1="320" y1="{base_y}" x2="320" y2="{base_y-sag}" stroke="#ff4d3d" stroke-width="2"/>'
               f'<text x="330" y="{base_y-sag-10}" font-size="13" font-family="Segoe UI,Arial" fill="#ff4d3d">{label}: {measure:.1f} mm</text>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}">'
            f'<rect width="{W}" height="{H}" fill="#f4f7fb"/>'
            f'<rect x="0" y="{base_y+4}" width="{W}" height="{H-base_y}" fill="#3b3f45"/>'
            f'<path d="{path}" stroke="#111" stroke-width="6" fill="none" stroke-linecap="round"/>{dim}'
            f'<text x="{W-12}" y="22" text-anchor="end" font-size="12" font-family="Consolas,monospace" fill="#57606a">canto-contraluz</text>'
            f'<text x="12" y="22" font-size="12" font-family="Segoe UI,Arial" fill="#57606a">seccion transversal vista desde la punta</text></svg>')


def render(station: str, view: str, defect: str | None, label: str, conf: float,
           measure: float | None, seed: int) -> str:
    rng = random.Random(seed)
    if view == "perfil-contraluz":
        return _profile(defect, label, measure)
    if view == "canto-contraluz":
        return _edge(defect, label, measure)
    return _top(view if view.startswith("superior") else "superior-difusa", defect, label, conf, rng,
                with_handle=station != "PC08")
