// Cuna de inspección PC08 (Equipo Lupa) — figura isométrica animada con el kit Anatomy.
// Uso: node build.mjs            -> cuna-inspeccion.html (tema claro)
//      node build.mjs --dark     -> cuna-inspeccion-dark.html
// Unidades del mundo: 1 unidad = 5 mm. x a lo largo de la hoja, y profundidad, z hacia arriba.
import { writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import * as k from "./vendor/anatomy/kit/iso-kit.mjs";
import * as G from "./vendor/anatomy/kit/lathe.mjs";
import { kitScript } from "./vendor/anatomy/scripts/inline-kit.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const theme = process.argv.includes("--dark") ? "dark" : "light";

const WIDTH = 680;
const HEIGHT = 470;

// ---------------------------------------------------------------- geometría (mundo)
const BASE = { x: -124, y: -42, w: 248, d: 84, r: 5 };
const BASE_H = 12;
const FOOT_H = 6;
const PLATE = { x: -86, y: -24, w: 172, d: 48, r: 2 };
const PT = 5; // cara superior de la placa de referencia
const POST_R = 2.8;
const BACK_POSTS = [[-98, -36], [98, -36]];
const BEAM_Z = 124;
const DIFF_Z = 84; // barras difusas colgadas del pórtico, a ±22 del eje de la hoja
const ARMS_X = [-84, 84];
const RAS_Z = 10.6; // barras rasantes: ~12° sobre la hoja, por encima de la línea de vista de perfil
const PANEL = { x: -88, y: -36, w: 176, d: 3, r: 0.6 };
const PANEL_H = 22;
const CANTO_PANEL = { x: -95, y: -14, w: 3, d: 28, r: 0.6 };
const CANTO_PANEL_H = 20;
const BOX = { x: 103, y: -40, w: 19, d: 20, r: 1.5 };
const BOX_H = 13;
const BUTTON = [-110, 36];
const MON = { x: 96, y: 27, w: 27, d: 3, r: 0.8 };
const MON_Z = [10, 28];
const SENSOR = { x: -86.5, y: -7, w: 3.2, d: 3.6, r: 0.5 };
const EXAG = 2; // unidades por mm de flecha: 1 u = 5 mm, dibujado 10 veces mayor

// Hoja de machete apoyada: espiga a la izquierda, lomo hacia el fondo (y−), filo hacia el frente (y+)
const BLADE = [
  [-81, -3.4], [-62, -3.8], [-60, -6.6], [56, -7.2], [66, -6.2], [73, -3.2], [76, 0.8],
  [74.5, 5], [69, 8.8], [58, 11], [-60, 8.6], [-62, 3.8], [-81, 3.4],
];
const BLADE_H = 0.9;
const EDGE = [[-60, 8.6], [58, 11], [69, 8.8], [74.5, 5]];
const DENT = [24, 1.5];

const P = k.fitProjection(
  [
    ...k.boxCorners(BASE, -BASE_H - FOOT_H, 0),
    [BACK_POSTS[0][0], BACK_POSTS[0][1], BEAM_Z + 23],
    [BACK_POSTS[1][0], BACK_POSTS[1][1], BEAM_Z + 23],
    [0, 14, PT + 30],
  ],
  WIDTH,
  HEIGHT,
  { pad: 26, azimuth: 55 },
);

const at = (point) => k.iso(point, P);
const S = (paths, style) => k.solidSvg(paths, style);
const L = (d, style) => k.lineSvg(d, style);
const D = (points, style) => k.dotsSvg(points, style);
const poly = (points) => k.pathOf(points.map(at), true);
const face = (pts) => k.pathOf(pts.map(at), true);
const byDepth = (points) => [...points].sort((a, b) => k.depthOf([a[0], a[1], 0], P) - k.depthOf([b[0], b[1], 0], P));
const circle = (pt, r, attrs) => { const [cx, cy] = at(pt); return `<circle ${attrs} cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${r}"/>`; };
let seed = 7;
const rand = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);

// Luces: overlay dentro del sólido (antes del contorno) + resplandor difuso detrás
const glowInner = (d, light) => `<path class="lx-glow" data-light="${light}" d="${d}"/>`;
const bloom = (d, light) => `<path class="lx-bloom" data-light="${light}" d="${d}"/>`;
// conector M12 en una cara: tuerca + enchufe, girados sobre el eje de salida
function connector(o, axis) {
  const F = G.frameAlong(o, axis);
  return S(G.disc(0, 1.1, 2.1, F, P), { tone: "mid" }) + S(G.disc(1.1, 3.3, 1.5, F, P), { tone: "mid" });
}
const wire = (route) => k.wireSvg(at(route[0]), at(route[route.length - 1]), { via: route.slice(1, -1).map(at), tone: "mid", size: 0.9 });

// ---------------------------------------------------------------- piezas
function base() {
  const out = [`<path class="iso-halo" d="${k.haloOf(BASE, -BASE_H - FOOT_H, BASE_H, P)}"/>`];
  const feet = [...k.corners(BASE, 14), [0, BASE.y + 14], [0, BASE.y + BASE.d - 14]];
  for (const [x, y] of byDepth(feet)) {
    out.push(S(k.cylinder(x, y, 7, -BASE_H - FOOT_H, 1.8, P, 28), { tone: "lo" }));
    out.push(S(k.cylinder(x, y, 5.2, -BASE_H - FOOT_H + 1.8, FOOT_H - 1.8, P, 28), { tone: "mid", inner: L(k.knurl(x, y, 5.2, -BASE_H - FOOT_H + 2.4, -BASE_H - 0.6, 22, P, 0.3), { tone: "faint" }) }));
  }
  out.push(S(k.slabOf(BASE, -BASE_H, BASE_H, P, 8, 1.4), { tone: "mid", inner: L(k.sideSeam(BASE, -BASE_H / 2, P, 8), { tone: "faint" }) }));
  const inset = k.insetPlan(BASE, 4);
  out.push(L(k.planOutline(inset, 0, P), { tone: "faint" }));
  // ranuras en T de la base de aluminio, de borde a borde del rebaje
  for (const y of [-38, 38]) out.push(L(k.lineOnTop([inset.x, y], [inset.x + inset.w, y], 0, P), { tone: "faint" }));
  const screws = k.corners(BASE, 9);
  out.push(L(screws.map(([x, y]) => k.ring(x, y, 2.2, 0, P, 16)).join(""), { tone: "lo" }));
  out.push(D(screws.map(([x, y]) => at([x, y, 0])), { size: 0.5 }));
  // placa de identificación con tres líneas de texto grabado
  const label = { x: 58, y: 32, w: 24, d: 7, r: 0.8 };
  out.push(S(k.slabOf(label, 0, 0.6, P, 3), { tone: "lo", crease: "none" }));
  [1.8, 3.5, 5.2].forEach((dy, i) => out.push(L(k.lineOnTop([label.x + 2.5, label.y + dy], [label.x + (i ? 14 : 19), label.y + dy], 0.6, P), { tone: "lo", free: true })));
  out.push(D([at([label.x + 1.2, label.y + 1.2, 0.6]), at([label.x + label.w - 1.2, label.y + label.d - 1.2, 0.6])], { size: 0.4 }));
  return out.join("");
}

function edgeBox() {
  const out = [];
  out.push(`<path class="iso-halo" d="${k.haloOf(k.insetPlan(BOX, 2), 0, 0.1, P)}" style="filter:blur(4px)"/>`);
  out.push(S(k.slabOf(BOX, 0, BOX_H, P, 4, 0.6), { tone: "mid", inner: L(k.sideSeam(BOX, 2.2, P, 4), { tone: "faint" }) }));
  for (let x = BOX.x + 3; x <= BOX.x + BOX.w - 3; x += 2) out.push(L(k.lineOnTop([x, BOX.y + 1.2], [x, BOX.y + BOX.d - 1.2], BOX_H, P), { tone: "faint" }));
  out.push(L(k.lineOnTop([BOX.x + 1.2, BOX.y + 1.2], [BOX.x + BOX.w - 1.2, BOX.y + 1.2], BOX_H, P), { tone: "faint" }));
  out.push(L(k.lineOnTop([BOX.x + 1.2, BOX.y + BOX.d - 1.2], [BOX.x + BOX.w - 1.2, BOX.y + BOX.d - 1.2], BOX_H, P), { tone: "faint" }));
  // puertos en la cara frontal (+y): dos Ethernet y dos USB, y los LED de estado
  const fy = BOX.y + BOX.d;
  for (const [x0, x1, z0, z1] of [[105, 108, 3.4, 6.2], [109, 112, 3.4, 6.2], [113.4, 115.4, 3.8, 5.6], [116.2, 118.2, 3.8, 5.6]]) {
    out.push(`<path class="lx-port" d="${face([[x0, fy, z0], [x1, fy, z0], [x1, fy, z1], [x0, fy, z1]])}"/>`);
  }
  out.push(circle([117, fy, 9.6], 1.1, 'class="lx-led" data-led="box"'));
  out.push(D([at([113.5, fy, 9.6]), at([110.5, fy, 9.6])], { size: 0.45, tone: "mid" }));
  out.push(D(k.corners(BOX, 1.6).map(([x, y]) => at([x, y, BOX_H])), { size: 0.4 }));
  return out.join("");
}

function post(x, y, top) {
  const out = [];
  out.push(S(k.cylinder(x, y, POST_R + 1.4, 0, 2.2, P, 24), { tone: "mid" }));
  out.push(D([[x + 2.9, y], [x, y + 2.9], [x - 2.9, y], [x, y - 2.9]].map(([px, py]) => at([px, py, 2.2])), { size: 0.35, tone: "mid" }));
  out.push(S(k.cylinder(x, y, POST_R, 2.2, top - 2.2, P, 28), { tone: "mid", crease: "none", inner: L([30, 60, 90].map((z) => k.sideArc(x, y, POST_R, z, P, 16)).join(""), { tone: "faint" }) }));
  return out.join("");
}

function rasBar(y, light, ledFace) {
  const out = [];
  for (const x of [-70, 70]) out.push(S(k.cylinder(x, y + 1.5, 1.2, 0, RAS_Z, P, 16), { tone: "mid", crease: "none" }));
  const plan = { x: -72, y, w: 144, d: 3, r: 0.8 };
  const paths = k.slabOf(plan, RAS_Z, 2.4, P, 3, 0.4);
  out.push(bloom(paths.fill, light));
  let inner = glowInner(paths.top + paths.shades.join(""), light) + L(k.lineOnTop([plan.x + 0.8, y + 1.5], [plan.x + plan.w - 0.8, y + 1.5], RAS_Z + 2.4, P), { tone: "faint" });
  out.push(S(paths, { tone: "mid", inner }));
  if (ledFace !== undefined) {
    // fila de LEDs en la cara que mira a la hoja (visible solo en la barra trasera)
    const leds = [];
    for (let x = -68; x <= 68; x += 4) leds.push(circle([x, ledFace, RAS_Z + 1.2], 0.45, `class="lx-ledrow" data-light="${light}"`));
    out.push(D(Array.from({ length: 35 }, (_, i) => at([-68 + i * 4, ledFace, RAS_Z + 1.2])), { size: 0.45, tone: "lo" }), leds.join(""));
  }
  for (const x of [-74, 72]) out.push(S(k.slabOf({ x, y: y - 0.4, w: 2, d: 3.8, r: 0.5 }, RAS_Z - 0.4, 3.2, P, 2), { tone: "mid" }));
  out.push(D([-70, 70].map((x) => at([x, y + 1.5, RAS_Z + 2.4])), { size: 0.4 }));
  return out.join("");
}

function diffBar(y, light) {
  const out = [];
  for (const x of ARMS_X) {
    out.push(S(k.cylinder(x, y, 0.9, DIFF_Z + 4, BEAM_Z - DIFF_Z - 4, P, 14), { tone: "mid", crease: "none" }));
    out.push(S(k.cylinder(x, y, 1.7, DIFF_Z + 4, 1.4, P, 18), { tone: "mid" }));
  }
  const plan = { x: -88, y: y - 2, w: 176, d: 4, r: 1 };
  const paths = k.slabOf(plan, DIFF_Z, 4, P, 4, 0.5);
  out.push(bloom(paths.fill, light));
  out.push(S(paths, { tone: "mid", inner: glowInner(paths.top + paths.shades.join(""), light) + L(k.sideSeam(plan, DIFF_Z + 2, P, 4), { tone: "faint" }) }));
  for (const x of [-90, 88]) out.push(S(k.slabOf({ x, y: y - 2.4, w: 2, d: 4.8, r: 0.6 }, DIFF_Z - 0.4, 4.8, P, 2), { tone: "mid" }));
  out.push(D(ARMS_X.map((x) => at([x, y, DIFF_Z + 5.4])), { size: 0.4 }));
  return out.join("");
}

function panel() {
  const out = [];
  const paths = k.slabOf(PANEL, 0, PANEL_H, P, 3, 0.4);
  const front = PANEL.y + PANEL.d;
  const win = [[PANEL.x + 2, front, 2], [PANEL.x + PANEL.w - 2, front, 2], [PANEL.x + PANEL.w - 2, front, PANEL_H - 2], [PANEL.x + 2, front, PANEL_H - 2]];
  out.push(bloom(face(win), "perfil"));
  // textura del difusor: líneas verticales de marco a marco
  let tex = "";
  for (let x = PANEL.x + 13; x < PANEL.x + PANEL.w - 4; x += 11) tex += k.segment([x, front, 2], [x, front, PANEL_H - 2], P);
  out.push(S(paths, { tone: "mid", inner: glowInner(face(win), "perfil") + L(tex, { tone: "faint" }) + L(face(win), { tone: "lo" }) }));
  out.push(D([[PANEL.x + 1, front, 1], [PANEL.x + PANEL.w - 1, front, 1], [PANEL.x + 1, front, PANEL_H - 1], [PANEL.x + PANEL.w - 1, front, PANEL_H - 1]].map(at), { size: 0.4 }));
  return out.join("");
}

function plate() {
  const out = [];
  out.push(S(k.slabOf(PLATE, 0, PT, P, 6, 0.8), { tone: "mid", inner: L(k.sideSeam(PLATE, 1.2, P, 6), { tone: "faint" }) }));
  const specks = [];
  for (let i = 0; i < 300; i++) {
    const x = PLATE.x + 2 + rand() * (PLATE.w - 4);
    const y = PLATE.y + 2 + rand() * (PLATE.d - 4);
    specks.push([...at([x, y, PT]), 0.25 + rand() * 0.6]);
  }
  out.push(D(specks, { size: 0.32, tone: "lo" }));
  // patrón ChArUco grabado (calibración px -> mm): tablero + marcadores en las casillas claras
  const ch = { x: 58, y: -21, w: 24, d: 8, r: 0.3 };
  out.push(S(k.slabOf(ch, PT, 0.3, P, 2), { tone: "lo", crease: "none" }));
  const cells = [], marks = [];
  for (let i = 0; i < 12; i++) for (let j = 0; j < 4; j++) {
    const x0 = ch.x + i * 2, y0 = ch.y + j * 2;
    if ((i + j) % 2 === 0) cells.push(poly([[x0, y0, PT + 0.3], [x0 + 2, y0, PT + 0.3], [x0 + 2, y0 + 2, PT + 0.3], [x0, y0 + 2, PT + 0.3]]));
    else {
      const bits = ((i * 7 + j * 13) % 5) + 1;
      for (let b = 0; b < 4; b++) if (bits & (1 << (b % 3))) marks.push(poly([[x0 + 0.5 + (b % 2) * 0.55, y0 + 0.5 + Math.floor(b / 2) * 0.55, PT + 0.3], [x0 + 0.95 + (b % 2) * 0.55, y0 + 0.5 + Math.floor(b / 2) * 0.55, PT + 0.3], [x0 + 0.95 + (b % 2) * 0.55, y0 + 0.95 + Math.floor(b / 2) * 0.55, PT + 0.3], [x0 + 0.5 + (b % 2) * 0.55, y0 + 0.95 + Math.floor(b / 2) * 0.55, PT + 0.3]]));
    }
  }
  out.push(`<path class="lx-ink" d="${cells.join("")}${marks.join("")}"/>`);
  // regla grabada en el borde frontal: menor cada 10 mm, mayor cada 50 mm
  const strip = { x: -80, y: 19.5, w: 124, d: 3.2, r: 0.5 };
  out.push(S(k.slabOf(strip, PT, 0.4, P, 3), { tone: "lo", crease: "none" }));
  const ticks = k.topTicks(strip.x + 2, strip.x + strip.w - 2, 2, 5, strip.y + 0.4, PT + 0.4, [1, 2], P);
  out.push(L(ticks.minor, { tone: "lo" }), L(ticks.major, { tone: "mid" }));
  return out.join("");
}

function cantoPanel() {
  const paths = k.slabOf(CANTO_PANEL, 0, CANTO_PANEL_H, P, 3, 0.4);
  const fx = CANTO_PANEL.x + CANTO_PANEL.w;
  const win = face([[fx, CANTO_PANEL.y + 2, 2], [fx, CANTO_PANEL.y + CANTO_PANEL.d - 2, 2], [fx, CANTO_PANEL.y + CANTO_PANEL.d - 2, CANTO_PANEL_H - 2], [fx, CANTO_PANEL.y + 2, CANTO_PANEL_H - 2]]);
  let tex = "";
  for (let y = CANTO_PANEL.y + 6; y < CANTO_PANEL.y + CANTO_PANEL.d - 3; y += 4) tex += k.segment([fx, y, 2], [fx, y, CANTO_PANEL_H - 2], P);
  return bloom(win, "canto") + S(paths, { tone: "mid", inner: glowInner(win, "canto") + L(tex, { tone: "faint" }) + L(win, { tone: "lo" }) });
}

function pins() {
  const out = [];
  for (const [x, y] of byDepth([[-70, -8.8], [-40, -8.8], [-83, 0]])) {
    out.push(S(k.cylinder(x, y, 2.4, PT, 0.8, P, 20), { tone: "mid" }));
    out.push(S(k.cylinder(x, y, 1.6, PT + 0.8, 3.2, P, 20), { tone: "mid", inner: L(k.knurl(x, y, 1.6, PT + 1.6, PT + 4, 12, P, 0.2), { tone: "lo" }) }));
    out.push(D([at([x, y, PT + 4])], { size: 0.45, tone: "mid" }));
  }
  return out.join("");
}

function sensor() {
  // sensor de presencia junto al pin de tope: dispara las capturas cuando la hoja asienta
  const out = [];
  out.push(S(k.slabOf(SENSOR, PT, 3.4, P, 2, 0.3), { tone: "mid", inner: L(k.sideSeam(SENSOR, PT + 1.2, P, 2), { tone: "faint" }) }));
  const fx = SENSOR.x + SENSOR.w;
  out.push(`<path class="lx-port" d="${face([[fx, SENSOR.y + 0.8, PT + 1.6], [fx, SENSOR.y + 2.2, PT + 1.6], [fx, SENSOR.y + 2.2, PT + 2.8], [fx, SENSOR.y + 0.8, PT + 2.8]])}"/>`);
  out.push(circle([SENSOR.x + 1.6, SENSOR.y + 1.8, PT + 3.4], 0.75, 'class="lx-led" data-led="sensor"'));
  return out.join("");
}

// ---------------------------------------------------------------- hoja: un solo sólido que se curva
function densify(ring, step) {
  const out = [];
  for (let i = 0; i < ring.length; i++) {
    const a = ring[i], b = ring[(i + 1) % ring.length];
    const n = Math.max(1, Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / step));
    for (let j = 0; j < n; j++) out.push([a[0] + ((b[0] - a[0]) * j) / n, a[1] + ((b[1] - a[1]) * j) / n]);
  }
  return out;
}
const liftAt = (x, mm) => mm * EXAG * Math.pow(Math.max(0, (x + 10) / 86), 2);
function edgeY(x) {
  for (let i = 0; i < EDGE.length - 1; i++) {
    const [ax, ay] = EDGE[i], [bx, by] = EDGE[i + 1];
    if (x <= bx) return ay + ((Math.max(x, ax) - ax) / (bx - ax)) * (by - ay);
  }
  return EDGE[EDGE.length - 1][1];
}
// Igual que extrude() del kit, pero con la altura de cada vértice según la flecha: un solo sólido, sin juntas.
function bentBlade(mm) {
  const ring = densify(BLADE, 1.5);
  const n = ring.length;
  let area = 0;
  for (let i = 0; i < n; i++) { const [ax, ay] = ring[i], [bx, by] = ring[(i + 1) % n]; area += ax * by - bx * ay; }
  const counter = area > 0;
  const [vx, vy] = k.towardViewer(P);
  const { sinA, cosA } = k.cameraOf(P);
  const normals = ring.map(([ax, ay], i) => { const [bx, by] = ring[(i + 1) % n]; const dx = bx - ax, dy = by - ay, l = Math.hypot(dx, dy) || 1; return counter ? [dy / l, -dx / l] : [-dy / l, dx / l]; });
  const facing = normals.map(([nx, ny]) => nx * vx + ny * vy > 1e-9);
  const top = ring.map(([x, y]) => at([x, y, PT + BLADE_H + liftAt(x, mm)]));
  const bottom = ring.map(([x, y]) => at([x, y, PT + liftAt(x, mm)]));
  const orient = (pts) => { let a = 0; for (let i = 0; i < pts.length; i++) { const [ax, ay] = pts[i], [bx, by] = pts[(i + 1) % pts.length]; a += ax * by - bx * ay; } return a < 0 ? [...pts].reverse() : pts; };
  const runs = (want) => {
    const out = []; const start = facing.findIndex((f, i) => f !== facing[(i + n - 1) % n]);
    if (start < 0) return facing[0] === want ? [[...Array(n + 1).keys()].map((i) => i % n)] : [];
    let run = null;
    for (let s = 0; s < n; s++) { const i = (start + s) % n; if (facing[i] === want) { if (!run) run = [i]; run.push((i + 1) % n); } else if (run) { out.push(run); run = null; } }
    if (run) out.push(run);
    return out;
  };
  const outline = [], crease = [];
  for (const run of runs(false)) outline.push(k.pathOf(run.map((i) => top[i])));
  for (const run of runs(true)) { crease.push(k.pathOf(run.map((i) => top[i]))); outline.push(k.pathOf(run.map((i) => bottom[i]))); }
  for (let i = 0; i < n; i++) if (facing[(i + n - 1) % n] !== facing[i]) outline.push(k.pathOf([top[i], bottom[i]]));
  const quads = [], buckets = [[], [], [], []];
  for (let i = 0; i < n; i++) {
    if (!facing[i]) continue;
    const j = (i + 1) % n;
    const q = k.pathOf(orient([top[i], top[j], bottom[j], bottom[i]]), true);
    quads.push(q);
    const [nx, ny] = normals[i];
    buckets[Math.min(3, Math.max(0, Math.floor(((nx * -sinA + ny * cosA + 1) / 2) * 4)))].push(q);
  }
  // bisel del filo: del hombro de la hoja a la punta, ambos extremos sobre el contorno
  const bevel = [[-60.8, 6.68]];
  for (let x = -58; x <= 70; x += 2) bevel.push([x, edgeY(x) - 1.9]);
  bevel.push([75.6, 1.9]);
  const bevelD = k.pathOf(bevel.map(([x, y]) => at([x, y, PT + BLADE_H + liftAt(x, mm)])));
  return {
    paths: { fill: k.pathOf(orient(top), true) + k.pathOf(orient(bottom), true) + quads.join(""), outline: outline.join(""), crease: crease.join(""), top: k.pathOf(orient(top), true), shades: buckets.map((b) => b.join("")) },
    bevel: bevelD,
  };
}

function blade() {
  const holes = L(k.ring(-75, 0, 1.3, PT + BLADE_H, P, 16) + k.ring(-68, 0, 1.3, PT + BLADE_H, P, 16), { tone: "mid" });
  const shapes = [0, 3.4, 3.2].map((mm, i) => {
    const b = bentBlade(mm);
    return `<g data-shape="${i}"${i ? ' style="display:none"' : ""}>${S(b.paths, { tone: "hi", crease: "lo", lit: true, inner: holes + L(b.bevel, { tone: "faint" }) })}</g>`;
  });
  const z = PT + BLADE_H + 0.05;
  const dent = `<g class="lx-dent" data-dent>${L(k.ring(DENT[0], DENT[1], 2.2, z, P, 24), { tone: "red" })}${L(k.ring(DENT[0], DENT[1], 0.9, z, P, 16), { tone: "red" })}</g>`;
  const dentMark = `<g>${L(k.ring(DENT[0], DENT[1], 0.9, z, P, 16), { tone: "lo" })}${L(k.sideArc(DENT[0], DENT[1], 0.55, z, P, 10), { tone: "faint" })}</g>`;
  return `<g data-part="blade"><path class="lx-gap" data-gap d=""/>${shapes.join("")}<g data-part="dent-wrap">${dentMark}${dent}</g></g>`;
}

// ---------------------------------------------------------------- cámaras y pórtico
function topCamera() {
  const out = [];
  out.push(S(k.cylinder(0, 0, 3.6, 92, 2.2, P, 28), { tone: "mid", inner: L(k.sideArc(0, 0, 3.6, 93.1, P, 20), { tone: "faint" }) }));
  out.push(S(k.cylinder(0, 0, 4.4, 94.2, 9.8, P, 32), {
    tone: "mid",
    inner: L(k.knurl(0, 0, 4.4, 95.4, 98.6, 30, P, 0.25), { tone: "lo" }) + L([99.4, 100.6, 101.8].map((z) => k.sideArc(0, 0, 4.4, z, P, 24)).join(""), { tone: "faint" }),
  }));
  const body = { x: -8, y: -6.5, w: 16, d: 13, r: 1.5 };
  out.push(S(k.slabOf(body, 104, 17, P, 4, 0.6), { tone: "mid", inner: L([106, 108, 110, 112, 114, 116, 118].map((z) => k.sideSeam(body, z, P, 4)).join(""), { tone: "faint" }) }));
  out.push(connector([8, 2, 111], [1, 0, 0]));
  out.push(circle([2, 6.5, 118.6], 0.9, 'class="lx-led" data-led="top"'));
  out.push(D([at([-1, 6.5, 118.6]), at([-3, 6.5, 118.6])], { size: 0.4, tone: "mid" }));
  out.push(S(k.slabOf({ x: -7, y: -7, w: 14, d: 14, r: 1 }, 121, 3, P, 3, 0.4), { tone: "mid" }));
  out.push(D(k.corners({ x: -7, y: -7, w: 14, d: 14 }, 1.6).map(([x, y]) => at([x, y, 124])), { size: 0.4 }));
  return out.join("");
}

function sideCamera(origin, axis, body, riser, connAt, connAxis, led) {
  const out = [];
  const F = G.frameAlong(origin, axis);
  out.push(S(G.disc(4.4, 5.6, 2.8, F, P), { tone: "mid", inner: L(G.arcOf(F, 5, 2.8, P), { tone: "faint" }) }));
  out.push(S(G.disc(0, 4.4, 3.4, F, P), { tone: "mid", inner: L(G.arcOf(F, 1.6, 3.4, P) + G.arcOf(F, 2.6, 3.4, P), { tone: "faint" }) }));
  out.push(S(k.slabOf(riser, 0, 2.2, P, 3, 0.4), { tone: "mid" }));
  out.push(D(k.corners(riser, 1.3).map(([x, y]) => at([x, y, 2.2])), { size: 0.4 }));
  out.push(S(k.slabOf(body, 2.2, 9.8, P, 4, 0.6), { tone: "mid", inner: L([4.6, 6.2, 7.8, 9.4].map((z) => k.sideSeam(body, z, P, 4)).join(""), { tone: "faint" }) }));
  out.push(connector(connAt, connAxis));
  out.push(circle(led[0], 0.9, `class="lx-led" data-led="${led[1]}"`));
  return out.join("");
}
const cantoCamera = () => sideCamera([102, 0, 7.4], [-1, 0, 0], { x: 102, y: -6, w: 14, d: 12, r: 1.5 }, { x: 101, y: -8, w: 16, d: 16, r: 1 }, [112, 6, 7], [0, 1, 0], [[116, 2, 10.4], "canto"]);
const perfilCamera = () => sideCamera([0, 32, 7.4], [0, -1, 0], { x: -7, y: 32, w: 14, d: 8, r: 1.5 }, { x: -8, y: 31, w: 16, d: 9.5, r: 1 }, [7, 36, 7], [1, 0, 0], [[3, 40, 10.4], "perfil"]);

function frame() {
  const out = [];
  const beam = { x: -101, y: -39, w: 202, d: 6, r: 1 };
  out.push(S(k.slabOf(beam, BEAM_Z, 4, P, 3, 0.5), { tone: "mid", inner: L(k.sideSeam(beam, BEAM_Z + 2, P, 3), { tone: "faint" }) }));
  out.push(D([-90, -60, -30, 30, 60, 90].map((x) => at([x, -36, BEAM_Z + 4])), { size: 0.4 }));
  for (const x of [ARMS_X[0], 0, ARMS_X[1]]) {
    const arm = { x: x - 3.5, y: -33, w: 7, d: x ? 59 : 41, r: 1 };
    out.push(S(k.slabOf(arm, BEAM_Z, 4, P, 3, 0.5), { tone: "mid", inner: L(k.sideSeam(arm, BEAM_Z + 2, P, 3), { tone: "faint" }) }));
    out.push(D([at([x, -29, BEAM_Z + 4]), at([x, x ? 22 : 4, BEAM_Z + 4])], { size: 0.4 }));
  }
  return out.join("");
}

function stackLight() {
  const out = [];
  const [x, y] = [-92, -36];
  out.push(S(k.cylinder(x, y, 3.8, BEAM_Z + 4, 1.8, P, 24), { tone: "mid" }));
  for (const [id, z] of [["ok", BEAM_Z + 5.8], ["rev", BEAM_Z + 10.8], ["def", BEAM_Z + 15.8]]) {
    const paths = k.cylinder(x, y, 3.3, z, 4.8, P, 28);
    out.push(S(paths, { tone: "mid", inner: `<path class="lx-stack" data-stack="${id}" d="${paths.fill}"/>` + L(k.sideArc(x, y, 3.3, z + 2.4, P, 20), { tone: "faint" }) }));
  }
  out.push(S(k.cylinder(x, y, 3.6, BEAM_Z + 20.6, 1.6, P, 24), { tone: "mid" }));
  out.push(D([at([x, y, BEAM_Z + 22.2])], { size: 0.5, tone: "mid" }));
  return out.join("");
}

function button() {
  const [x, y] = BUTTON;
  return S(k.cylinder(x, y, 5, 0, 2.4, P, 28), { tone: "mid" }) + S(k.cylinder(x, y, 3.6, 2.4, 2.6, P, 28), { tone: "mid" }) + S(k.cylinder(x, y, 4.2, 5, 1.8, P, 28, 0.5), { tone: "mid" });
}

function monitor() {
  const out = [];
  out.push(S(k.slabOf({ x: 103.5, y: 21, w: 12, d: 8, r: 1 }, 0, 1.5, P, 3, 0.4), { tone: "mid" }));
  out.push(S(k.cylinder(109.5, 25, 1.2, 1.5, MON_Z[0] - 1.5, P, 16), { tone: "mid", crease: "none" }));
  out.push(S(k.slabOf(MON, MON_Z[0], MON_Z[1] - MON_Z[0], P, 3, 0.4), { tone: "mid" }));
  out.push(D([MON.x + 4, MON.x + 7, MON.x + 10].map((px) => at([px, MON.y + 1.5, MON_Z[1]])), { size: 0.45, tone: "mid" }));
  const fy = MON.y + MON.d;
  const win = [[MON.x + 1.2, fy, MON_Z[0] + 1.2], [MON.x + MON.w - 1.2, fy, MON_Z[0] + 1.2], [MON.x + MON.w - 1.2, fy, MON_Z[1] - 1.2], [MON.x + 1.2, fy, MON_Z[1] - 1.2]];
  out.push(`<path class="lx-screen" d="${face(win)}"/>`, L(face(win), { tone: "lo" }));
  out.push(`<clipPath id="lx-screen-clip"><path d="${face(win)}"/></clipPath>`);
  const m1 = k.sideMatrix([MON.x + MON.w / 2, fy, MON_Z[1] - 6], MON_Z[1] - 6, P, "left");
  const m2 = k.sideMatrix([MON.x + MON.w / 2, fy, MON_Z[1] - 11.5], MON_Z[1] - 11.5, P, "left");
  out.push(`<g clip-path="url(#lx-screen-clip)"><text class="lx-screen-text" data-screen="1" transform="${m1}" font-size="3.4" text-anchor="middle">LISTO</text><text class="lx-screen-text lx-small" data-screen="2" transform="${m2}" font-size="2.5" text-anchor="middle">esperando pieza</text></g>`);
  return out.join("");
}

// cables (terminales sobre conectores y puertos)
const cableBack = () => wire([[112, 9.3, 7], [112, 11, 0.5], [118.5, 11, 0.5], [118.5, -19.5, 0.5], [118.5, -20, 3]]);
const cableFront = () => wire([[10.3, 36, 7], [11.6, 36, 0.5], [11.6, 41.5, 0.5], [121, 41.5, 0.5], [121, -19.5, 0.5], [121, -20, 3]]);
// cable de la cámara superior: por el costado del brazo, sube a la viga, la recorre por encima y baja por el poste derecho
const cableTop = () => wire([[11.3, 2, 111], [13.6, 2, 111], [13.6, 2, 125], [3.9, 2, 125], [3.9, -32.6, 125], [3.9, -32.6, 128.3], [3.9, -36, 128.3], [100.4, -36, 128.3], [101.3, -36, 126.5], [101.3, -36, 16], [110, -32, 13]]);

// ---------------------------------------------------------------- composición (de atrás hacia adelante)
const svg = k.figureSvg({
  width: WIDTH,
  height: HEIGHT,
  label:
    "Cuna de inspección para la salida de cada puesto de Enderezado: base con placa de granito, pines de tope con sensor de presencia, pórtico con cámara superior, barras de luz difusa colgadas y barras de luz rasante a ras de la placa, panel de contraluz detrás para la vista de perfil, otro en el extremo para la vista de canto, computadora edge, monitor y semáforo. La animación apoya un machete, el sensor dispara las capturas con cada luz, la cara B se toma solo por muestreo y la pieza se desliza al montón o a reproceso según el veredicto.",
  body: [
    base(),
    edgeBox(),
    cableBack(),
    post(...BACK_POSTS[0], BEAM_Z),
    post(...BACK_POSTS[1], BEAM_Z),
    panel(),
    rasBar(-29, "rasante", -26),
    plate(),
    cantoPanel(),
    sensor(),
    pins(),
    blade(),
    cantoCamera(),
    rasBar(26, "rasante"),
    perfilCamera(),
    button(),
    cableFront(),
    monitor(),
    diffBar(-22, "difusa"),
    topCamera(),
    diffBar(22, "difusa"),
    frame(),
    cableTop(),
    stackLight(),
  ],
});

// ---------------------------------------------------------------- zoom: cajas de pantalla por parte
function viewOf(x0, x1, y0, y1, z0, z1, pad = 8) {
  const pts = [];
  for (const x of [x0, x1]) for (const y of [y0, y1]) for (const z of [z0, z1]) pts.push(at([x, y, z]));
  let minX = Math.min(...pts.map((p) => p[0])) - pad, maxX = Math.max(...pts.map((p) => p[0])) + pad;
  let minY = Math.min(...pts.map((p) => p[1])) - pad, maxY = Math.max(...pts.map((p) => p[1])) + pad;
  let w = maxX - minX, h = maxY - minY;
  const ratio = WIDTH / HEIGHT;
  if (w / h < ratio) w = h * ratio; else h = w / ratio;
  w = Math.max(w, WIDTH / 6); h = w / ratio;
  const cx = (minX + maxX) / 2, cy = (minY + maxY) / 2;
  return [cx - w / 2, cy - h / 2, w, h].map((v) => +v.toFixed(1));
}
const VIEWS = {
  general: [0, 0, WIDTH, HEIGHT],
  tope: viewOf(-98, -56, -14, 12, 0, 18),
  camara: viewOf(-14, 16, -10, 10, 90, 126),
  rasante: viewOf(-6, 50, -30, 30, 0, 16),
  perfil: viewOf(24, 86, -36, 40, 0, 26),
  canto: viewOf(64, 120, -16, 14, 0, 22),
  edge: viewOf(100, 124, -42, -16, 0, 16),
  monitor: viewOf(94, 124, 18, 32, 0, 30),
  semaforo: viewOf(-100, -84, -42, -30, 122, 150),
};
const VIEW_NAMES = { general: "General", tope: "Tope y sensor", camara: "Cámara superior", rasante: "Luz rasante", perfil: "Perfil", canto: "Canto", edge: "Edge", monitor: "Monitor", semaforo: "Semáforo" };

// ---------------------------------------------------------------- modelo y animación
const PAGE_CSS = `
.lx{--lx-glow:#ffc531;--lx-bloom:#ffcf4a;--lx-rec:#e5484d;--lx-ok:#30a46c;--lx-rev:#f0a020;--lx-def:#e5484d;--lx-screen:#15191e;--lx-text:#d8dee6}
.iso[data-theme="dark"] .lx{--lx-glow:#ffd257;--lx-bloom:#ffc93d;--lx-screen:#07090b}
.lx .lx-glow{fill:var(--lx-glow);opacity:0;mix-blend-mode:multiply}
.iso[data-theme="dark"] .lx .lx-glow{mix-blend-mode:normal}
.lx .lx-bloom{fill:var(--lx-bloom);opacity:0;filter:blur(7px)}
.lx .lx-gap{fill:var(--lx-glow);opacity:0}
.lx .lx-ledrow{fill:var(--lx-glow);opacity:0}
.lx .lx-port{fill:var(--anatomy-shade-0);stroke:var(--anatomy-lo);stroke-width:.4}
.lx .lx-led{fill:var(--anatomy-paper);stroke:var(--anatomy-mid);stroke-width:.5}
.lx .lx-led[data-on]{fill:var(--lx-rec);stroke:var(--lx-rec)}
.lx .lx-led[data-led="box"][data-on],.lx .lx-led[data-led="sensor"][data-on]{fill:var(--lx-ok);stroke:var(--lx-ok)}
.lx .lx-stack{opacity:0}
.lx .lx-stack[data-stack="ok"]{fill:var(--lx-ok)}.lx .lx-stack[data-stack="rev"]{fill:var(--lx-rev)}.lx .lx-stack[data-stack="def"]{fill:var(--lx-def)}
.lx .lx-ink{fill:var(--anatomy-lo);stroke:none}
.lx .lx-screen{fill:var(--lx-screen);stroke:none}
.lx .lx-screen-text{fill:var(--lx-text);font-family:var(--anatomy-mono);font-weight:700;letter-spacing:.02em}
.lx .lx-screen-text.lx-small{font-weight:400}
.lx .lx-screen-text[data-v="OK"]{fill:var(--lx-ok)}.lx .lx-screen-text[data-v="REVISAR"]{fill:var(--lx-rev)}.lx .lx-screen-text[data-v="DEFECTO"]{fill:var(--lx-def)}
.lx .lx-dent{opacity:0}
.lx .iso-stage{outline:none;touch-action:pan-y;cursor:zoom-in;overflow:hidden}
.lx .iso-stage[data-zoomed]{cursor:zoom-out}
.lx .iso-stage:focus-visible{outline:1px solid var(--anatomy-muted);outline-offset:6px}
.lx .lx-row{display:flex;flex-wrap:wrap;gap:6px;margin:10px 0 0;padding:0;list-style:none;align-items:center}
.lx .lx-row .lx-lab{font:10.5px var(--anatomy-mono);color:var(--anatomy-muted);text-transform:uppercase;letter-spacing:.08em;margin-right:4px}
.lx .lx-steps li{font:11px var(--anatomy-mono);color:var(--anatomy-muted);padding:2px 8px;border:1px solid var(--anatomy-faint);border-radius:3px;transition:color .2s,border-color .2s,background .2s}
.lx .lx-steps li[data-on]{color:var(--anatomy-strong);border-color:var(--anatomy-mid);background:var(--anatomy-page)}
.lx .lx-steps li[data-skip]{text-decoration:line-through;opacity:.55}
.lx .lx-row button{font:11px var(--anatomy-mono);color:var(--anatomy-text);background:none;border:1px solid var(--anatomy-faint);border-radius:3px;padding:3px 9px;cursor:pointer}
.lx .lx-row button[aria-pressed="true"]{color:var(--anatomy-strong);border-color:var(--anatomy-mid);background:var(--anatomy-page)}
.lx .lx-head{display:grid;gap:2px;margin:0 0 18px;font-size:13px;color:var(--anatomy-muted)}
.lx .lx-head b{font:600 13px var(--anatomy-mono);color:var(--anatomy-strong);letter-spacing:.03em}
.lx .lx-head a{color:var(--anatomy-text)}
.lx .lx-note{margin:14px 0 0;padding:10px 12px;border-left:2px solid var(--anatomy-mid);background:var(--anatomy-page);min-height:74px}
.lx .lx-note b{display:block;font:600 12px var(--anatomy-mono);color:var(--anatomy-strong);letter-spacing:.04em;text-transform:uppercase;margin-bottom:3px}
.lx .lx-note span{font-size:13.5px;line-height:1.5;color:var(--anatomy-text)}
.lx .lx-note em{font-style:normal;color:var(--anatomy-strong)}
.lx .lx-play button{min-width:34px}
@media (max-width:560px){.lx .lx-steps li,.lx .lx-row button{font-size:10px}.lx .lx-note{min-height:96px}}
`;

const MODEL = {
  // caraB: true = esta pieza cae en el muestreo de la cara B (1 de cada 10 en planta; aquí 1 de 5 para mostrarlo)
  scen: [
    { name: "OK", lift: 0, golpe: false, caraB: false, verdict: "OK", l1: "OK", l2: "sin defectos", read: "OK · sin defectos", dest: "montón OK" },
    { name: "Golpe", lift: 0, golpe: true, caraB: false, verdict: "DEFECTO", l1: "DEFECTO", l2: "golpe", read: "DEFECTO · golpe en cara A (luz rasante)", dest: "caja de reproceso" },
    { name: "OK · muestreo cara B", lift: 0, golpe: false, caraB: true, verdict: "OK", l1: "OK", l2: "2 caras", read: "OK · cara A y cara B sin defectos", dest: "montón OK" },
    { name: "Torcido", lift: 3.4, golpe: false, caraB: false, verdict: "DEFECTO", l1: "DEFECTO", l2: "torcido 3,4 mm", read: "DEFECTO · flecha 3,4 mm > 3,0 mm", dest: "caja de reproceso" },
    { name: "Revisar", lift: 3.2, golpe: false, caraB: false, verdict: "REVISAR", l1: "REVISAR", l2: "3,2 mm: galga", read: "REVISAR · flecha 3,2 mm, a ±0,3 del límite", dest: "galga y calibrador" },
  ],
  // [id, segundos de animación, segundos añadidos al operario]
  phases: [
    ["coloca", 1.7, 0], ["sensor", 0.5, 0],
    ["A1", 0.9, 0], ["A2", 0.9, 0], ["A3", 0.9, 0], ["A4", 0.9, 0],
    ["voltea", 1.8, 2.0], ["B1", 0.55, 0.125], ["B2", 0.55, 0.125], ["B3", 0.55, 0.125], ["B4", 0.55, 0.125],
    ["infer", 1.1, 0], ["veredicto", 2.4, 0], ["retira", 1.3, 1.0],
  ],
  notes: {
    coloca: ["Apoyar", "El operario termina de enderezar y apoya la hoja contra los pines de tope, sobre la placa de granito: el mismo plano de referencia que hoy se usa para revisar a ojo."],
    sensor: ["Sensor de presencia", "Un sensor junto al pin detecta la hoja asentada y dispara las capturas. Nadie pulsa nada; el pedal queda de respaldo."],
    c1: ["Luz difusa", "Las barras con difusor iluminan de forma pareja y la cámara superior de 12 MP (0,17 mm/px) toma la cara completa. Sirve para huellas, mal pulido y hoja quemada (color)."],
    c2: ["Luz rasante", "Las barras a ≈ 12° sobre la placa hacen que el relieve proyecte sombra: golpes, poros y ampollas aparecen aunque no cambien de color. EfficientAD marca la zona anómala."],
    c3: ["Perfil a contraluz", "La cámara a ras de placa mira hacia el panel encendido: donde la hoja no toca el granito, pasa luz. Así se mide en mm la flecha del torcido y el ondulado, lo que hoy se juzga a ojo."],
    c4: ["Canto a contraluz", "Desde la punta se ve la sección transversal contra el panel del extremo: un arco hacia un solo lado es enconchado; si alterna, es ondulado."],
    voltea: ["Cara B por muestreo", "Voltear cuesta ≈ 2 s, por eso solo se hace en 1 de cada 10 piezas. En el piloto se voltea el 100 % para medir cuántos defectos aparecen solo en la cara B."],
    infer: ["Inferencia en el edge", "Una Jetson Orin NX analiza las imágenes en ≈ 0,8 s mientras el operario ya toma la siguiente hoja: nadie espera a la IA. Si el edge falla, la pieza sigue marcada «sin inspeccionar»."],
    veredicto: ["Veredicto", "El semáforo y el monitor muestran OK, DEFECTO o REVISAR, y el resultado con sus imágenes va al historial de la UI. REVISAR = medida cerca del límite: se confirma con galga o calibrador."],
    retira: ["Deslizar", "La pieza va al montón si está OK o a la caja de reproceso si no. Es el único movimiento extra de rutina: ≈ 1 s por pieza, a medir con cronometraje en el piloto."],
  },
  views: { 1: ["difusa", "superior · luz difusa"], 2: ["rasante", "superior · luz rasante"], 3: ["perfil", "perfil a contraluz"], 4: ["canto", "canto a contraluz"] },
  led: { difusa: "top", rasante: "top", perfil: "perfil", canto: "canto" },
  follow: { coloca: "tope", sensor: "tope", A1: "camara", A2: "rasante", A3: "perfil", A4: "canto", voltea: "general", B1: "camara", B2: "rasante", B3: "perfil", B4: "canto", infer: "edge", veredicto: "monitor", retira: "general" },
  VIEWS,
};

const live = `
const P = ${JSON.stringify(P)};
const M = ${JSON.stringify(MODEL)};
const PT = ${PT}, EDGE = ${JSON.stringify(EDGE)}, EXAG = ${EXAG}, W = ${WIDTH}, H = ${HEIGHT};
const root = document.querySelector(".lx");
const stage = root.querySelector(".iso-stage");
const svg = stage.querySelector("svg");
const readout = root.querySelector("[data-readout]");
const bladeG = svg.querySelector('[data-part="blade"]');
const shapes = [...svg.querySelectorAll("[data-shape]")];
const gap = svg.querySelector("[data-gap]");
const dent = svg.querySelector("[data-dent]");
const dentWrap = svg.querySelector('[data-part="dent-wrap"]');
const lights = {};
for (const el of svg.querySelectorAll("[data-light]")) (lights[el.dataset.light] ||= []).push(el);
const leds = Object.fromEntries([...svg.querySelectorAll("[data-led]")].map((el) => [el.dataset.led, el]));
const stack = Object.fromEntries([...svg.querySelectorAll("[data-stack]")].map((el) => [el.dataset.stack, el]));
const scr1 = svg.querySelector('[data-screen="1"]'), scr2 = svg.querySelector('[data-screen="2"]');
const steps = [...root.querySelectorAll(".lx-steps li")];
const pieceBtns = [...root.querySelectorAll("[data-piece]")];
const viewBtns = [...root.querySelectorAll("[data-view]")];
const followBtn = root.querySelector("[data-follow]");
const noteTitle = root.querySelector("[data-note-title]"), noteText = root.querySelector("[data-note-text]");
const playBtn = root.querySelector("[data-play]");
let stepMode = false;
const still = matchMedia("(prefers-reduced-motion: reduce)");
const level = { difusa: 0, rasante: 0, perfil: 0, canto: 0, gap: 0, dent: 0, stack: 0 };
const ease = (t) => t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
const easeOut = (t) => 1 - Math.pow(1 - t, 3);
const fmt = (v, d = 1) => v.toFixed(d).replace(".", ",");
const edgeY = (x) => { for (let i = 0; i < EDGE.length - 1; i++) { const [ax, ay] = EDGE[i], [bx, by] = EDGE[i + 1]; if (x <= bx) return ay + ((Math.max(x, ax) - ax) / (bx - ax)) * (by - ay); } return EDGE[EDGE.length - 1][1]; };
const liftAt = (x, mm) => mm * EXAG * Math.pow(Math.max(0, (x + 10) / 86), 2);

let piece = 0, t = 0, touring = true, paused = false, idle = 0, frame = 0, last = 0, visible = false;
let phases = [], TOTAL = 0, follow = false, viewName = "general";
const vb = [0, 0, W, H], vbTarget = [0, 0, W, H];

function setPhases() {
  const s = M.scen[piece];
  phases = M.phases.filter(([id]) => s.caraB || !(id === "voltea" || /^B[1-4]$/.test(id)));
  TOTAL = phases.reduce((acc, p) => acc + p[1], 0);
  steps.forEach((li) => (li.dataset.step === "cara-b" && !s.caraB ? li.setAttribute("data-skip", "") : li.removeAttribute("data-skip")));
}
function phaseAt(time) {
  let acc = 0, added = 0;
  for (const [id, anim, extra] of phases) {
    if (time < acc + anim) return { id, u: (time - acc) / anim, added: added + extra * ((time - acc) / anim) };
    acc += anim; added += extra;
  }
  return { id: phases[phases.length - 1][0], u: 1, added };
}
const addedTotal = () => phases.reduce((acc, p) => acc + p[2], 0);

function setView(name) {
  viewName = name;
  vbTarget.splice(0, 4, ...M.VIEWS[name]);
  viewBtns.forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.view === name)));
  name === "general" ? stage.removeAttribute("data-zoomed") : stage.setAttribute("data-zoomed", "");
  run();
}
function setFollow(on) {
  follow = on;
  followBtn.setAttribute("aria-pressed", String(on));
  followBtn.textContent = on ? "zoom automático: sí" : "zoom automático: no";
  if (!on) setView("general");
  run();
}

function setPiece(i) {
  piece = (i + M.scen.length) % M.scen.length;
  const s = M.scen[piece];
  const shape = s.lift === 0 ? 0 : s.lift === 3.4 ? 1 : 2;
  shapes.forEach((el, j) => (el.style.display = j === shape ? "" : "none"));
  dentWrap.style.display = s.golpe ? "" : "none";
  if (s.lift > 0) {
    const top = [], bottom = [];
    for (let x = -10; x <= 71; x += 3) { const y = edgeY(x) - 0.6; top.push(iso([x, y, PT + liftAt(x, s.lift)], P)); bottom.push(iso([x, y, PT], P)); }
    gap.setAttribute("d", "M" + [...top, ...bottom.reverse()].map((p) => p[0].toFixed(1) + " " + p[1].toFixed(1)).join("L") + "Z");
  } else gap.setAttribute("d", "");
  pieceBtns.forEach((b, j) => b.setAttribute("aria-pressed", String(j === piece)));
  setPhases();
  stage.setAttribute("aria-valuetext", "Pieza " + (piece + 1) + ": " + s.name);
}

function draw(dt) {
  const s = M.scen[piece];
  const ph = phaseAt(t);
  const calm = still.matches;
  // posición de la hoja: baja hasta el tope, se levanta para voltear, se desliza a su destino
  let off = [0, 0, 0], opacity = 1;
  if (ph.id === "coloca") { const e = 1 - easeOut(ph.u); off = [0, 14 * e, 30 * e]; opacity = Math.min(1, ph.u / 0.25); }
  if (ph.id === "voltea") off = [0, 0, 18 * Math.sin(Math.PI * ease(ph.u))];
  if (ph.id === "retira") { const e = ease(ph.u); off = s.verdict === "OK" ? [0, -10 * e, 26 * e] : [0, 22 * e, 14 * e]; opacity = 1 - Math.max(0, (ph.u - 0.55) / 0.45); }
  bladeG.setAttribute("transform", translateAlong(P, off));
  bladeG.style.opacity = opacity.toFixed(3);
  const cap = /^[AB][1-4]$/.test(ph.id) ? +ph.id[1] : 0;
  const want = { difusa: 0, rasante: 0, perfil: 0, canto: 0 };
  if (cap) want[M.views[cap][0]] = 1;
  const faceB = ph.id[0] === "B" || (ph.id === "voltea" && ph.u > 0.5) || (s.caraB && ["infer", "veredicto", "retira"].includes(ph.id));
  const seated = ph.id === "coloca" ? ph.u > 0.92 : ph.id === "voltea" ? (ph.u < 0.15 || ph.u > 0.85) : ph.id !== "retira" || ph.u < 0.15;
  const detected = s.golpe && !faceB && (ph.id === "A2" ? ph.u > 0.5 : ["A3", "A4", "infer", "veredicto"].includes(ph.id));
  const verdictOn = ph.id === "veredicto" || ph.id === "retira";
  const k1 = calm ? 1 : 1 - Math.exp(-dt / 0.07);
  for (const key of Object.keys(want)) level[key] += (want[key] - level[key]) * k1;
  level.gap += ((cap === 3 && s.lift > 0 ? 1 : 0) - level.gap) * k1;
  level.dent += ((detected ? 1 : 0) - level.dent) * k1;
  level.stack += ((verdictOn ? 1 : 0) - level.stack) * (calm ? 1 : 1 - Math.exp(-dt / 0.12));
  for (const [name, els] of Object.entries(lights)) for (const el of els) el.style.opacity = ((el.classList.contains("lx-bloom") ? 0.55 : 0.92) * level[name]).toFixed(3);
  gap.style.opacity = (0.95 * level.gap).toFixed(3);
  dent.style.opacity = level.dent.toFixed(3);
  dentWrap.style.opacity = faceB && ph.id !== "voltea" ? "0" : "1";
  for (const [name, el] of Object.entries(leds)) {
    let on = false;
    if (name === "box") on = ph.id === "infer" && Math.floor(t * 8) % 2 === 0;
    else if (name === "sensor") on = seated;
    else on = !!cap && M.led[M.views[cap][0]] === name;
    on ? el.setAttribute("data-on", "") : el.removeAttribute("data-on");
  }
  for (const [id, el] of Object.entries(stack)) el.style.opacity = (id === { OK: "ok", REVISAR: "rev", DEFECTO: "def" }[s.verdict] ? level.stack : 0).toFixed(3);
  // monitor
  let l1 = "LISTO", l2 = "apoye la pieza", v = "";
  if (ph.id === "sensor") { l1 = "PIEZA"; l2 = "detectada"; }
  else if (cap) { l1 = "CARA " + ph.id[0] + " " + cap + "/4"; l2 = M.views[cap][0]; }
  else if (ph.id === "voltea") { l1 = "VOLTEAR"; l2 = "muestreo cara B"; }
  else if (ph.id === "infer") { l1 = "ANALIZANDO"; l2 = "edge · 0,8 s"; }
  else if (verdictOn) { l1 = s.l1; l2 = s.l2; v = s.verdict; }
  if (scr1.textContent !== l1) scr1.textContent = l1;
  if (scr2.textContent !== l2) scr2.textContent = l2;
  scr1.dataset.v = v; scr2.dataset.v = v;
  // pasos, lectura y zoom automático
  const stepKey = ph.id === "coloca" ? "apoyar" : ph.id === "sensor" ? "sensor" : cap && ph.id[0] === "A" ? "c" + cap : ph.id === "voltea" || ph.id[0] === "B" ? "cara-b" : ph.id === "infer" ? "infer" : ph.id === "veredicto" ? "veredicto" : "deslizar";
  steps.forEach((li) => (li.dataset.step === stepKey ? li.setAttribute("data-on", "") : li.removeAttribute("data-on")));
  const noteKey = cap ? "c" + cap : ph.id;
  const note = M.notes[noteKey];
  const nTitle = (ph.id[0] === "B" ? "Cara B · " : "") + note[0] + " · pieza " + (piece + 1) + ": " + s.name;
  const nText = note[1] + (ph.id === "veredicto" ? " Esta pieza: " + s.read + "." : "");
  if (noteTitle.textContent !== nTitle) noteTitle.textContent = nTitle;
  if (noteText.textContent !== nText) noteText.textContent = nText;
  let text;
  if (ph.id === "coloca") text = "pieza " + (piece + 1) + " · apoyar contra el tope (reemplaza dejarla en el montón)";
  else if (ph.id === "sensor") text = "sensor de presencia: hoja asentada → dispara, nadie pulsa nada";
  else if (cap) text = "cara " + ph.id[0] + " · " + cap + "/4 " + M.views[cap][1] + " · 0,125 s";
  else if (ph.id === "voltea") text = "muestreo: voltear para la cara B · +2,0 s";
  else if (ph.id === "infer") text = "inferencia 0,8 s en paralelo: el operario ya toma la siguiente hoja";
  else if (ph.id === "veredicto") text = s.read + " · añadido ≈ " + fmt(addedTotal()) + " s";
  else text = "deslizar a " + s.dest + " · añadido " + fmt(ph.added) + " s";
  if (readout.textContent !== text) readout.textContent = text;
  if (follow && M.follow[ph.id] !== viewName) { viewName = M.follow[ph.id]; vbTarget.splice(0, 4, ...M.VIEWS[viewName]); viewBtns.forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.view === viewName))); }
  const kz = calm ? 1 : 1 - Math.exp(-dt / 0.3);
  let moving = false;
  for (let i = 0; i < 4; i++) { const d = vbTarget[i] - vb[i]; if (Math.abs(d) > 0.05) moving = true; vb[i] += d * kz; }
  if (!moving) for (let i = 0; i < 4; i++) vb[i] = vbTarget[i];
  svg.setAttribute("viewBox", vb.map((n) => n.toFixed(2)).join(" "));
}

function phaseStart(i) { let acc = 0; for (let j = 0; j < i; j++) acc += phases[j][1]; return acc; }
function currentIndex() { let acc = 0; for (let i = 0; i < phases.length; i++) { if (t < acc + phases[i][1] - 1e-6) return i; acc += phases[i][1]; } return phases.length - 1; }
function step(dir) {
  stepMode = true; paused = true; touring = false;
  let i = currentIndex() + dir;
  if (i >= phases.length) { setPiece(piece + 1); i = 0; }
  if (i < 0) { setPiece(piece - 1); i = phases.length - 1; }
  // se detiene dentro del paso, con la luz ya encendida
  t = phaseStart(i) + Math.min(phases[i][1] * 0.6, 0.55);
  playBtn.textContent = "▶ reproducir"; playBtn.setAttribute("aria-pressed", "false");
  run();
}
function play() {
  stepMode = false; paused = false; touring = true;
  playBtn.textContent = "❚❚ pausa"; playBtn.setAttribute("aria-pressed", "true");
  run();
}
function tick(now) {
  const dt = last ? Math.min((now - last) / 1000, 1 / 30) : 1 / 60;
  last = now;
  if (touring && !paused) {
    t += dt;
    if (t >= TOTAL) { t = 0; setPiece(piece + 1); }
  } else if (!paused && !touring) {
    idle += dt;
    if (idle > 3) touring = true;
  }
  draw(dt);
  frame = visible ? requestAnimationFrame(tick) : 0;
}
const run = () => { if (!frame && visible) { last = 0; frame = requestAnimationFrame(tick); } };
new IntersectionObserver((entries) => { visible = entries[entries.length - 1].isIntersecting; if (visible) run(); }, { rootMargin: "120px 0px" }).observe(stage);

// cursor: recorre el ciclo; clic: acerca ×3 donde se hace clic, otro clic vuelve a la vista general
stage.addEventListener("pointermove", (event) => {
  if (event.pointerType !== "mouse" || stepMode) return;
  const box = svg.getBoundingClientRect();
  const share = Math.min(1, Math.max(0, (event.clientX - box.left) / box.width));
  touring = false; idle = 0; t = share * (TOTAL - 0.001);
});
stage.addEventListener("pointerleave", () => { idle = 0; });
stage.addEventListener("click", (event) => {
  if (follow) setFollow(false);
  if (viewName !== "general") { setView("general"); return; }
  const box = svg.getBoundingClientRect();
  const fx = (event.clientX - box.left) / box.width, fy = (event.clientY - box.top) / box.height;
  const w = W / 3, h = H / 3;
  const x = Math.min(W - w, Math.max(0, vb[0] + fx * vb[2] - w / 2)), y = Math.min(H - h, Math.max(0, vb[1] + fy * vb[3] - h / 2));
  M.VIEWS.punto = [x, y, w, h];
  setView("punto");
});
stage.addEventListener("keydown", (event) => {
  if (event.key === "ArrowRight") step(1);
  else if (event.key === "ArrowLeft") step(-1);
  else if (/^[1-5]$/.test(event.key)) { setPiece(+event.key - 1); t = 0; }
  else if (event.key === " ") { stepMode || paused ? play() : step(0); }
  else if (event.key === "Escape") { setFollow(false); setView("general"); }
  else return;
  event.preventDefault(); idle = 0; run();
});
pieceBtns.forEach((b, j) => b.addEventListener("click", () => { setPiece(j); t = 0; if (stepMode) step(0); else { touring = true; paused = false; run(); } }));
viewBtns.forEach((b) => b.addEventListener("click", () => { if (follow) setFollow(false); setView(b.dataset.view); }));
followBtn.addEventListener("click", () => setFollow(!follow));
root.querySelector("[data-prev]").addEventListener("click", () => step(-1));
root.querySelector("[data-next]").addEventListener("click", () => step(1));
playBtn.addEventListener("click", () => (stepMode || paused ? play() : step(0)));

setPiece(0);
if (still.matches) { setPiece(3); t = 1.7 + 0.5 + 0.9 * 2 + 0.4; touring = false; paused = true; }
draw(1);
window.__lupa = { step, play, setPiece, setView, setFollow, at: (time) => { t = time; touring = false; paused = true; draw(1); }, play: () => { paused = false; touring = true; run(); }, phases: () => phases, total: () => TOTAL };
`;

const stepList = [["apoyar", "apoyar"], ["sensor", "sensor"], ["c1", "difusa"], ["c2", "rasante"], ["c3", "perfil"], ["c4", "canto"], ["cara-b", "cara B (muestreo)"], ["infer", "inferencia"], ["veredicto", "veredicto"], ["deslizar", "deslizar"]];
const stepsHtml = `<ol class="lx-row lx-steps" aria-hidden="true">${stepList.map(([key, label], i) => `<li data-step="${key}">${i + 1} ${label}</li>`).join("")}</ol>`;
const noteHtml = `<div class="lx-note" aria-live="polite"><b data-note-title>Apoyar</b><span data-note-text></span></div>`;
const playHtml = `<ul class="lx-row lx-play"><li class="lx-lab">Paso a paso</li><li><button type="button" data-prev aria-label="Paso anterior">◀</button></li><li><button type="button" data-play aria-pressed="true">❚❚ pausa</button></li><li><button type="button" data-next aria-label="Paso siguiente">▶</button></li></ul>`;
const piecesHtml = `<ul class="lx-row"><li class="lx-lab">Pieza</li>${MODEL.scen.map((s, i) => `<li><button type="button" data-piece="${i}" aria-pressed="${i === 0}">${i + 1} · ${s.name}</button></li>`).join("")}</ul>`;
const viewsHtml = `<ul class="lx-row"><li class="lx-lab">Zoom</li>${Object.entries(VIEW_NAMES).map(([key, label]) => `<li><button type="button" data-view="${key}" aria-pressed="${key === "general"}">${label}</button></li>`).join("")}<li><button type="button" data-follow aria-pressed="false">zoom automático: no</button></li></ul>`;

const body = k.plateHtml({
  fig: "Fig 1",
  title: "Cuna de inspección PC08",
  hint: "← →: paso a paso · clic: zoom · 1–5: pieza",
  readout: "pieza 1 · apoyar contra el tope",
  keys: [
    { mark: "lit", label: "Hoja de machete, la pieza que se inspecciona" },
    { mark: "raised", label: "Luz encendida en cada captura (ámbar)" },
    { mark: "red", label: "Cámara grabando y defecto detectado" },
    { mark: "green", label: "Sensor de presencia y edge activos" },
  ],
  caption:
    "Propuesta del equipo Lupa para la salida de cada puesto de Enderezado. El operario apoya la hoja contra los pines de tope; el sensor de presencia dispara cuatro capturas en ≈ 0,5 s: luz difusa y luz rasante con la cámara superior de 12 MP, perfil a contraluz con el panel trasero y canto a contraluz desde la punta. La inferencia (0,8 s) corre mientras el operario toma la siguiente hoja, y la pieza se desliza al montón o a reproceso según el semáforo. La cara B solo se toma por muestreo (1 de cada 10 en planta; aquí 1 de cada 5 para mostrarlo). Tiempo añadido estimado ≈ 1 s por pieza, a medir con cronometraje en el piloto. Se omiten los paneles de la cabina para ver el interior. Las capturas van en cámara lenta y la flecha del torcido se dibuja 10 veces mayor. El umbral de 3 mm es ilustrativo hasta que IMACASA confirme la tolerancia; datos simulados.",
  body: `<div class="iso-stage" tabindex="0" role="slider" aria-label="Cuna de inspección: flechas izquierda y derecha avanzan paso a paso; espacio reproduce o pausa; teclas 1 a 5 eligen la pieza; clic para acercar; Escape vuelve a la vista general" aria-valuemin="0" aria-valuemax="4" aria-valuenow="0">${svg}</div>${noteHtml}${stepsHtml}${playHtml}${piecesHtml}${viewsHtml}`,
});

const out = theme === "dark" ? "oscuro.html" : "index.html";
const html = k.pageHtml({ title: "Cuna de inspección PC08 · Prueba de concepto · Equipo Lupa", theme, body: `<div class="lx"><header class="lx-head"><b>Equipo Lupa · IMACASA PC08 Enderezado</b><span>Prueba de concepto: cómo funcionaría la cuna de inspección propuesta en el Checkpoint 1.</span><nav><a href="https://github.com/MiorLear/imacasa-pc08-lupa">Código</a> · <a href="https://github.com/MiorLear/imacasa-pc08-lupa/blob/main/docs/reporte/CP1_EquipoLupa_PC08_publico.pdf">Reporte (PDF)</a> · <a href="${theme === "dark" ? "./" : "oscuro.html"}">${theme === "dark" ? "Tema claro" : "Tema oscuro"}</a></nav></header>${body}</div>`, script: kitScript() + live, width: 820 })
  .replace("</style>", PAGE_CSS + "</style>")
  .replace('<html lang="en">', '<html lang="es">');
writeFileSync(join(HERE, out), html);
console.log("wrote", out, (html.length / 1024).toFixed(0) + " KB");
