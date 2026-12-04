"""Figuras de planificación de la Entrega 2 (SVG): ruta crítica, mapa de riesgos y de actores.

Uso: python tools/entrega2_figs.py <carpeta_salida> [<otra_carpeta> ...]
Los mismos SVG se usan en el reporte detallado (público) y en el ejecutivo (privado).
"""
import sys
from pathlib import Path

BLUE, NAVY, PURPLE, RED, AMBER, GREEN = '#006fff', '#0b1f44', '#7b4dff', '#e0353b', '#f0a020', '#1f9d55'
MUTED, LINE, SOFT = '#5b6470', '#d5dbe1', '#eef4ff'
FONT = 'font-family="Segoe UI, Arial, sans-serif"'


def esc(s):
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


# ---------------------------------------------------------------- ruta crítica
# (actividad, responsable, semana inicio, duración en semanas, tipo) tipo: c=crítica, h=con holgura, d=datos, m=hito
TASKS = [
    ('Aprobación del piloto y orden de compra', 'Gerencia · Compras', 1, 2, 'c'),
    ('Importación de cámaras, lentes, luces y edge', 'Compras', 3, 5, 'c'),
    ('Cabina fabricada en el taller de IMACASA', 'Mantenimiento', 3, 4, 'h'),
    ('Tolerancias escritas por defecto', 'Calidad', 1, 4, 'h'),
    ('Servidor, red y tablero en planta', 'TI · Lupa', 4, 4, 'h'),
    ('Montaje, calibración y cronometraje base', 'Lupa · Mantenimiento', 8, 2, 'c'),
    ('Captura de 375 piezas OK', 'Producción · Lupa', 10, 2, 'c'),
    ('Fotografiar cada rechazo (≈ 940 con defecto)', 'Calidad', 8, 15, 'd'),
    ('Modelo de anomalías y piloto en sombra', 'Lupa · Calidad', 12, 5, 'c'),
    ('Medición de forma y estudio de repetibilidad', 'Lupa · Calidad', 12, 4, 'h'),
    ('Compuerta del piloto (decisión de compra)', 'Gerencia · Calidad', 17, 0, 'm'),
    ('Un puesto decide; clasificador por tipo', 'Lupa · Producción', 17, 4, 'h'),
    ('Compra e importación para PC08 completa', 'Gerencia · Compras', 17, 5, 'c'),
    ('Réplica a los 6–8 puestos (sin detener la línea)', 'Lupa · Mantenimiento', 22, 3, 'c'),
    ('PC10 y PC12 al tablero; capacitación y traspaso', 'Lupa · TI · Producción', 25, 2, 'c'),
]


def gantt():
    W, X0, WK, ROW, Y0 = 1000, 345, 24.5, 20, 42
    H = Y0 + ROW * len(TASKS) + 46
    o = [f'<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" {FONT} font-size="11">',
         f'<rect width="{W}" height="{H}" fill="#fff"/>']
    mw = 26 * WK / 6
    for m in range(6):
        x = X0 + m * mw
        o.append(f'<rect x="{x:.1f}" y="18" width="{mw:.1f}" height="{H - 64}" fill="{SOFT if m % 2 == 0 else "#fff"}"/>')
        o.append(f'<text x="{x + mw / 2:.1f}" y="33" text-anchor="middle" font-weight="700" fill="{NAVY}">Mes {m + 1}</text>')
    o.append(f'<text x="8" y="33" font-weight="700" fill="{NAVY}">Actividad</text>')
    o.append(f'<text x="{X0 - 8}" y="33" text-anchor="end" font-weight="700" fill="{NAVY}">Responsable</text>')
    centers = {}
    for i, (name, who, s, d, t) in enumerate(TASKS):
        y = Y0 + i * ROW
        bold = ' font-weight="600"' if t in 'cm' else ''
        o.append(f'<text x="8" y="{y + 14}"{bold} fill="#16191d">{esc(name)}</text>')
        o.append(f'<text x="{X0 - 8}" y="{y + 14}" text-anchor="end" fill="{MUTED}" font-size="9.5">{esc(who)}</text>')
        o.append(f'<line x1="8" y1="{y + ROW - 1}" x2="{W - 8}" y2="{y + ROW - 1}" stroke="{LINE}" stroke-width=".6"/>')
        x = X0 + (s - 1) * WK
        if t == 'm':
            cx, cy = x, y + 10
            o.append(f'<path d="M{cx},{cy - 9} L{cx + 9},{cy} L{cx},{cy + 9} L{cx - 9},{cy} Z" fill="{RED}"/>')
            centers[i] = (cx, cx, cy)
            continue
        col = {'c': RED, 'h': '#8fb8ff', 'd': PURPLE}[t]
        op = ' fill-opacity=".85"' if t == 'd' else ''
        o.append(f'<rect x="{x:.1f}" y="{y + 3}" width="{d * WK:.1f}" height="14" rx="4" fill="{col}"{op}/>')
        centers[i] = (x, x + d * WK, y + 10)
    # flechas de la ruta crítica
    chain = [0, 1, 5, 6, 8, 10, 12, 13, 14]
    for a, b in zip(chain, chain[1:]):
        x1, y1 = centers[a][1], centers[a][2]
        x2, y2 = centers[b][0], centers[b][2]
        o.append(f'<path d="M{x1:.1f},{y1:.1f} C{x1 + 10:.1f},{y1:.1f} {x2 - 12:.1f},{y2:.1f} {x2 - 2:.1f},{y2:.1f}" fill="none" stroke="{RED}" stroke-width="1.3" stroke-dasharray="3 2"/>')
    ly = H - 18
    items = [(RED, 'Ruta crítica (26 semanas, sin holgura)'), ('#8fb8ff', 'Con holgura'), (PURPLE, 'Recolección de defectos (casi crítica)')]
    x = 8
    for c, label in items:
        o.append(f'<rect x="{x}" y="{ly - 10}" width="22" height="11" rx="3" fill="{c}"/><text x="{x + 28}" y="{ly}" fill="{MUTED}">{label}</text>')
        x += 50 + len(label) * 6.1
    o.append(f'<path d="M{x + 8},{ly - 5} l7,-7 l7,7 l-7,7 Z" fill="{RED}"/><text x="{x + 22}" y="{ly}" fill="{MUTED}">Hito de decisión</text>')
    o.append('</svg>')
    return '\n'.join(o)


# ---------------------------------------------------------------- riesgos
# (id, probabilidad 1-5, impacto 1-5)
RISKS = [('R1', 3, 4), ('R2', 4, 3), ('R3', 2, 5), ('R4', 3, 3), ('R5', 3, 4),
         ('R6', 3, 3), ('R7', 3, 2), ('R8', 2, 2), ('R9', 2, 4), ('R10', 2, 3)]


def risk_map():
    C, X0, Y0 = 62, 70, 14
    W, H = X0 + 5 * C + 16, Y0 + 5 * C + 56
    o = [f'<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" {FONT} font-size="11">',
         f'<rect width="{W}" height="{H}" fill="#fff"/>']
    for p in range(1, 6):
        for i in range(1, 6):
            s = p * i
            col = '#fbd4d5' if s >= 12 else ('#fde7bf' if s >= 6 else '#d7f0e0')
            x, y = X0 + (i - 1) * C, Y0 + (5 - p) * C
            o.append(f'<rect x="{x}" y="{y}" width="{C}" height="{C}" fill="{col}" stroke="#fff" stroke-width="2"/>')
    for k in range(1, 6):
        o.append(f'<text x="{X0 - 8}" y="{Y0 + (5 - k) * C + C / 2 + 4}" text-anchor="end" fill="{MUTED}">{k}</text>')
        o.append(f'<text x="{X0 + (k - 1) * C + C / 2}" y="{Y0 + 5 * C + 16}" text-anchor="middle" fill="{MUTED}">{k}</text>')
    o.append(f'<text x="{X0 + 2.5 * C}" y="{Y0 + 5 * C + 36}" text-anchor="middle" font-weight="700" fill="{NAVY}">Impacto →</text>')
    o.append(f'<text transform="translate(18 {Y0 + 2.5 * C}) rotate(-90)" text-anchor="middle" font-weight="700" fill="{NAVY}">Probabilidad →</text>')
    cell = {}
    for rid, p, i in RISKS:
        cell.setdefault((p, i), []).append(rid)
    for (p, i), ids in cell.items():
        cx, cy = X0 + (i - 0.5) * C, Y0 + (5.5 - p) * C
        n = len(ids)
        for k, rid in enumerate(ids):
            dx = (k - (n - 1) / 2) * 27
            o.append(f'<circle cx="{cx + dx:.1f}" cy="{cy}" r="12.5" fill="{NAVY}"/>')
            o.append(f'<text x="{cx + dx:.1f}" y="{cy + 3.8}" text-anchor="middle" fill="#fff" font-size="9.5" font-weight="700">{rid}</text>')
    o.append('</svg>')
    return '\n'.join(o)


# ---------------------------------------------------------------- actores
# (nombre, interés 0-10, influencia 0-10)
ACTORS = [('Gerencia de planta', 8.4, 9.3, 'l'), ('Jefatura de Calidad', 9.3, 7.4, 'l'), ('Jefatura de Producción', 6.4, 8.4, 'r'),
          ('Finanzas y Compras', 2.0, 8.0, 'r'), ('TI', 3.0, 6.4, 'r'), ('Mantenimiento', 4.3, 5.6, 'r'),
          ('Operarios de Enderezado', 8.6, 4.0, 'l'), ('Inspectores de calidad', 9.2, 2.8, 'l'), ('Supervisores PC10 / PC12', 6.4, 1.8, 'r'),
          ('Proveedores de equipo', 2.0, 3.2, 'r'), ('Clientes y distribuidores', 1.6, 1.4, 'r')]


def stakeholders():
    W, H, X0, Y0, S = 520, 340, 50, 12, 30
    pw, ph = 10 * S + 160, 10 * S
    o = [f'<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" {FONT} font-size="10.5">',
         f'<rect width="{W}" height="{H}" fill="#fff"/>']
    qw, qh = pw / 2, ph / 2
    quads = [(0, 0, '#fff7e6', 'MANTENER SATISFECHOS'), (1, 0, '#e6f0ff', 'GESTIONAR DE CERCA'),
             (0, 1, '#f4f5f7', 'MONITOREAR'), (1, 1, '#efeaff', 'MANTENER INFORMADOS')]
    for qx, qy, col, label in quads:
        x, y = X0 + qx * qw, Y0 + qy * qh
        o.append(f'<rect x="{x}" y="{y}" width="{qw}" height="{qh}" fill="{col}" stroke="#fff" stroke-width="2"/>')
        o.append(f'<text x="{x + 8}" y="{y + 15}" fill="{MUTED}" font-size="9" font-weight="700" letter-spacing=".5">{label}</text>')
    o.append(f'<text x="{X0 + pw / 2}" y="{Y0 + ph + 18}" text-anchor="middle" font-weight="700" fill="{NAVY}">Interés en el proyecto →</text>')
    o.append(f'<text transform="translate(20 {Y0 + ph / 2}) rotate(-90)" text-anchor="middle" font-weight="700" fill="{NAVY}">Influencia en la decisión →</text>')
    for name, it, inf, side in ACTORS:
        x, y = X0 + it / 10 * pw, Y0 + (10 - inf) / 10 * ph
        right = side == 'r'
        o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{BLUE}" stroke="#fff" stroke-width="1.5"/>')
        tx = x + 8 if right else x - 8
        anchor = 'start' if right else 'end'
        o.append(f'<text x="{tx:.1f}" y="{y + 3.5:.1f}" text-anchor="{anchor}" fill="#16191d" font-weight="600">{esc(name)}</text>')
    o.append('</svg>')
    return '\n'.join(o)


# ---------------------------------------------------------------- ROI
SCEN = [('Conservador', 5100, 62000, MUTED), ('Base', 35900, 46000, BLUE), ('Optimista', 89950, 33000, PURPLE)]


def roi_chart():
    """Flujo acumulado a 36 meses por escenario (inversión PC08 completa en el mes 5)."""
    W, H, X0, Y0, PW, PH = 520, 250, 62, 14, 430, 190
    lo, hi = -70000, 220000
    def sx(m): return X0 + m / 36 * PW
    def sy(v): return Y0 + (hi - v) / (hi - lo) * PH
    o = [f'<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" {FONT} font-size="10">',
         f'<rect width="{W}" height="{H}" fill="#fff"/>']
    for v in range(-50000, 220001, 50000):
        o.append(f'<line x1="{X0}" y1="{sy(v):.1f}" x2="{X0 + PW}" y2="{sy(v):.1f}" stroke="{LINE}" stroke-width="{1.4 if v == 0 else .6}"/>')
        o.append(f'<text x="{X0 - 6}" y="{sy(v) + 3.5:.1f}" text-anchor="end" fill="{MUTED}">{v // 1000:,}k</text>')
    for m in range(0, 37, 6):
        o.append(f'<text x="{sx(m):.1f}" y="{Y0 + PH + 14}" text-anchor="middle" fill="{MUTED}">{m}</text>')
    o.append(f'<text x="{X0 + PW / 2}" y="{H - 6}" text-anchor="middle" fill="{NAVY}" font-weight="700">Mes desde el inicio</text>')
    o.append(f'<text transform="translate(12 {Y0 + PH / 2}) rotate(-90)" text-anchor="middle" fill="{NAVY}" font-weight="700">Flujo acumulado (USD)</text>')
    for k, (name, net, inv, col) in enumerate(SCEN):
        pilot = 8000
        pts = []
        for m in range(37):
            v = -pilot * min(1, m / 2)
            if m >= 5:
                v -= (inv - pilot)
                v += net / 12 * (m - 5)
            pts.append((sx(m), sy(v)))
        d = 'M' + ' L'.join(f'{x:.1f},{y:.1f}' for x, y in pts)
        o.append(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="2.4"/>')
        x, y = pts[-1]
        o.append(f'<text x="{x - 4:.1f}" y="{y - 6 if k else y + 14:.1f}" text-anchor="end" fill="{col}" font-weight="700">{name}</text>')
    o.append('</svg>')
    return '\n'.join(o)


FIGS = {'ruta_critica.svg': gantt, 'mapa_riesgos.svg': risk_map, 'mapa_actores.svg': stakeholders, 'roi_flujo.svg': roi_chart}

if __name__ == '__main__':
    outs = [Path(p) for p in sys.argv[1:]] or [Path(__file__).resolve().parents[1] / 'docs' / 'entrega2' / 'img']
    for out in outs:
        out.mkdir(parents=True, exist_ok=True)
        for name, fn in FIGS.items():
            (out / name).write_text(fn(), encoding='utf-8')
        print('ok', out)
