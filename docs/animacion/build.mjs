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

// ---------------------------------------------------------------- guion de la presentación
// Escena 1 recorre todos los pasos con calma; las demás se detienen solo en el paso que explica su defecto.
const LONG = { intro: 4.6, coloca: 3.4, sensor: 2.8, A1: 4.0, A2: 4.0, A3: 4.2, A4: 3.8, voltea: 3.8, B1: 0.9, B2: 0.9, B3: 0.9, B4: 0.9, infer: 3.6, veredicto: 4.4, retira: 2.8 };
const SHORT = { coloca: 3.0, sensor: 0.6, A1: 0.6, A2: 0.6, A3: 0.6, A4: 0.6, voltea: 1.8, B1: 0.45, B2: 0.45, B3: 0.45, B4: 0.45, infer: 1.0, veredicto: 4.2, retira: 1.4 };
const FOLLOW = { intro: "general", coloca: "tope", sensor: "tope", A1: "camara", A2: "rasante", A3: "perfil", A4: "canto", voltea: "general", B1: "general", B2: "general", B3: "general", B4: "general", infer: "edge", veredicto: "monitor", retira: "general" };
const ADDED = { voltea: 2.0, B1: 0.125, B2: 0.125, B3: 0.125, B4: 0.125, retira: 1.0 };

const SCENES = [
  { name: "Recorrido completo", sub: "Una pieza sin defectos, paso a paso: así inspeccionaría la cuna cada machete.", focus: "all",
    lift: 0, golpe: false, caraB: false, verdict: "OK", l1: "OK", l2: "sin defectos", dest: "montón OK",
    final: "OK: semáforo verde. El resultado y las imágenes quedan en el historial de la UI." },
  { name: "Golpe", sub: "Una abolladura no cambia de color: solo la luz rasante la delata.", focus: ["A2"],
    lift: 0, golpe: true, caraB: false, verdict: "DEFECTO", l1: "DEFECTO", l2: "golpe", dest: "caja de reproceso",
    final: "DEFECTO: EfficientAD marca el golpe en la captura con luz rasante. La pieza va a reproceso." },
  { name: "Muestreo de cara B", sub: "Voltear cuesta ≈ 2 s: solo 1 de cada 10 piezas se revisa por las dos caras.", focus: ["voltea"],
    lift: 0, golpe: false, caraB: true, verdict: "OK", l1: "OK", l2: "2 caras", dest: "montón OK",
    final: "OK en las dos caras. En el piloto se voltea el 100 % para medir si la cara B aporta defectos." },
  { name: "Torcido", sub: "La punta se levanta del granito: el contraluz de perfil mide la flecha en mm.", focus: ["A3"],
    lift: 3.4, golpe: false, caraB: false, verdict: "DEFECTO", l1: "DEFECTO", l2: "torcido 3,4 mm", dest: "caja de reproceso",
    final: "DEFECTO: flecha de 3,4 mm, sobre el umbral de 3,0 mm (ilustrativo hasta que IMACASA confirme la tolerancia)." },
  { name: "Revisar", sub: "Cuando la medida queda cerca del límite, decide el instrumento.", focus: ["A3"],
    lift: 3.2, golpe: false, caraB: false, verdict: "REVISAR", l1: "REVISAR", l2: "3,2 mm: galga", dest: "galga y calibrador",
    final: "REVISAR: 3,2 mm queda dentro de ±0,3 mm del límite. Se confirma con galga o calibrador sobre el granito." },
];
for (const [i, sc] of SCENES.entries()) {
  const ids = ["coloca", "sensor", "A1", "A2", "A3", "A4", ...(sc.caraB ? ["voltea", "B1", "B2", "B3", "B4"] : []), "infer", "veredicto", "retira"];
  sc.beats = [];
  if (i === 0) sc.beats.push(["intro", LONG.intro, "general", 1, 0]);
  for (const id of ids) {
    const long = sc.focus === "all" || sc.focus.includes(id) || id === "veredicto";
    const dur = sc.focus === "all" || sc.focus.includes(id) ? LONG[id] : SHORT[id];
    sc.beats.push([id, dur, long ? FOLLOW[id] : "general", long ? 1 : 0, ADDED[id] || 0]);
  }
  sc.total = sc.beats.reduce((acc, b) => acc + b[1], 0);
}

const NOTES = {
  intro: ["Prueba de concepto", ""],
  coloca: ["Apoyar", "El operario termina de enderezar y apoya la hoja contra los pines de tope, sobre la placa de granito."],
  sensor: ["Sensor de presencia", "Un sensor junto al tope detecta la hoja asentada y dispara las capturas. Nadie pulsa nada."],
  c1: ["Luz difusa", "Luz pareja y cámara superior de 12 MP (0,17 mm/px): huellas, mal pulido y hoja quemada (color)."],
  c2: ["Luz rasante", "Barras a ≈ 12° sobre la placa: el relieve proyecta sombra. Así aparecen golpes, poros y ampollas."],
  c3: ["Perfil a contraluz", "Cámara a ras de placa contra el panel encendido: donde la hoja no toca el granito, pasa luz. Torcido y ondulado, medidos en mm."],
  c4: ["Canto a contraluz", "Desde la punta, contra el panel del extremo: un arco hacia un solo lado es enconchado."],
  voltea: ["Voltear (muestreo)", "Voltear cuesta ≈ 2 s, por eso la cara B se revisa solo en 1 de cada 10 piezas."],
  infer: ["Inferencia en el edge", "La Jetson Orin NX decide en ≈ 0,8 s mientras el operario ya toma la siguiente hoja: nadie espera a la IA."],
  veredicto: ["Veredicto", ""],
  retira: ["Deslizar", "La pieza va al montón o a reproceso. Es el único movimiento extra de rutina: ≈ 1 s por pieza, a medir."],
};

// ---------------------------------------------------------------- estilos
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

/* ---- presentación a pantalla completa ---- */
.iso-page{width:100%!important;margin:0!important}
.pres{display:grid;grid-template-rows:auto minmax(0,1fr) auto auto;height:100vh;height:100dvh;background:var(--anatomy-card)}
.pres-top{display:flex;align-items:center;gap:18px;padding:14px 24px;border-bottom:1px solid var(--anatomy-faint);flex-wrap:wrap}
.pres-brand{display:grid;line-height:1.25}
.pres-brand b{font:600 13px var(--anatomy-mono);color:var(--anatomy-strong);letter-spacing:.04em}
.pres-brand span{font-size:12px;color:var(--anatomy-muted)}
.pres-scenes{display:flex;gap:6px;margin:0 auto;padding:0;list-style:none;flex-wrap:wrap}
.pres-scenes button{font:12px var(--anatomy-mono);color:var(--anatomy-muted);background:none;border:1px solid var(--anatomy-faint);border-radius:999px;padding:5px 12px;cursor:pointer;transition:all .2s}
.pres-scenes button[aria-pressed="true"]{color:var(--anatomy-card);background:var(--anatomy-strong);border-color:var(--anatomy-strong)}
.pres-tools{display:flex;gap:6px;align-items:center}
.pres button.tool,.pres a.tool{font:11.5px var(--anatomy-mono);color:var(--anatomy-text);background:none;border:1px solid var(--anatomy-faint);border-radius:4px;padding:5px 10px;cursor:pointer;text-decoration:none}
.pres button.tool[aria-pressed="true"]{color:var(--anatomy-strong);border-color:var(--anatomy-mid)}
.pres-stage{position:relative;overflow:hidden;outline:none}
.pres-stage svg.iso-svg{width:100%;height:100%}
.pres-overlay{position:absolute;inset:0;display:grid;place-items:center;padding:24px;background:color-mix(in srgb,var(--anatomy-card) 86%,transparent);opacity:0;pointer-events:none;transition:opacity .6s}
.pres-overlay[data-on]{opacity:1}
.pres-overlay div{max-width:940px;text-align:center}
.pres-overlay small{display:block;font:12px var(--anatomy-mono);color:var(--anatomy-muted);letter-spacing:.12em;text-transform:uppercase;margin-bottom:14px}
.pres-overlay h1{font-size:clamp(26px,3.6vw,44px);line-height:1.12;margin:0 0 14px;color:var(--anatomy-strong);font-weight:650}
.pres-overlay p{font-size:clamp(15px,1.6vw,19px);margin:0 auto 10px;color:var(--anatomy-text);max-width:620px}
.pres-overlay p.fine{font:11.5px var(--anatomy-mono);color:var(--anatomy-muted);margin-top:18px}
.pres-card{position:absolute;left:24px;top:22px;max-width:min(460px,70%);padding:14px 18px;border-radius:6px;background:var(--anatomy-strong);color:var(--anatomy-card);opacity:0;transform:translateY(-8px);transition:opacity .45s,transform .45s;pointer-events:none}
.pres-card[data-on]{opacity:1;transform:none}
.pres-card small{display:block;font:11px var(--anatomy-mono);letter-spacing:.12em;text-transform:uppercase;opacity:.7;margin-bottom:4px}
.pres-card b{display:block;font-size:22px;line-height:1.2;margin-bottom:4px}
.pres-card span{font-size:14px;line-height:1.45;opacity:.9}
.pres-verdict{position:absolute;right:24px;top:22px;font:700 clamp(18px,2.4vw,28px) var(--anatomy-mono);letter-spacing:.06em;padding:8px 16px;border-radius:6px;color:#fff;opacity:0;transform:translateY(-8px);transition:opacity .4s,transform .4s}
.pres-verdict[data-on]{opacity:1;transform:none}
.pres-verdict[data-v="OK"]{background:var(--lx-ok)}.pres-verdict[data-v="DEFECTO"]{background:var(--lx-def)}.pres-verdict[data-v="REVISAR"]{background:var(--lx-rev)}
.pres-caption{display:grid;grid-template-columns:auto 1fr;gap:4px 18px;align-items:baseline;padding:14px 28px 10px;border-top:1px solid var(--anatomy-faint);min-height:88px}
.pres-caption b{font:600 13px var(--anatomy-mono);letter-spacing:.08em;text-transform:uppercase;color:var(--anatomy-strong);white-space:nowrap}
.pres-caption span{font-size:clamp(16px,1.55vw,21px);line-height:1.45;color:var(--anatomy-strong)}
.pres-caption em{grid-column:2;font:11.5px var(--anatomy-mono);font-style:normal;color:var(--anatomy-muted)}
.pres-bottom{display:flex;align-items:center;gap:14px;padding:10px 24px 14px;flex-wrap:wrap}
.pres-progress{flex:1 1 320px;display:flex;gap:4px;min-width:200px}
.pres-progress button{position:relative;height:6px;border:0;padding:0;border-radius:3px;background:var(--anatomy-faint);cursor:pointer;overflow:hidden}
.pres-progress button i{position:absolute;inset:0 auto 0 0;width:0;background:var(--anatomy-mid)}
.pres-progress button[aria-pressed="true"] i{background:var(--anatomy-strong)}
.pres-ctrl{display:flex;gap:6px;align-items:center}
.pres-ctrl button.tool{min-width:36px}
.pres-explore{display:flex;gap:5px;flex-wrap:wrap;align-items:center}
.pres-explore span{font:10.5px var(--anatomy-mono);color:var(--anatomy-muted);text-transform:uppercase;letter-spacing:.08em}
.pres-explore button{font:11px var(--anatomy-mono);color:var(--anatomy-muted);background:none;border:1px solid var(--anatomy-faint);border-radius:4px;padding:3px 8px;cursor:pointer}
.pres-explore button[aria-pressed="true"]{color:var(--anatomy-strong);border-color:var(--anatomy-mid)}
.pres-readout{font:11px var(--anatomy-mono);color:var(--anatomy-muted);margin-left:auto}
@media (max-width:760px){.pres{height:auto;min-height:100dvh;grid-template-rows:auto 62vh auto auto}.pres-scenes{margin:0}.pres-caption{grid-template-columns:1fr}.pres-caption em{grid-column:1}.pres-card{left:12px;top:12px}.pres-verdict{right:12px;top:auto;bottom:12px}.pres-readout{margin-left:0}}
`;

const MODEL = {
  scenes: SCENES,
  notes: NOTES,
  views: { 1: ["difusa", "superior · luz difusa"], 2: ["rasante", "superior · luz rasante"], 3: ["perfil", "perfil a contraluz"], 4: ["canto", "canto a contraluz"] },
  led: { difusa: "top", rasante: "top", perfil: "perfil", canto: "canto" },
  VIEWS,
};

// ---------------------------------------------------------------- bucle de la presentación
const live = `
const P = ${JSON.stringify(P)};
const M = ${JSON.stringify(MODEL)};
const PT = ${PT}, EDGE = ${JSON.stringify(EDGE)}, EXAG = ${EXAG}, W = ${WIDTH}, H = ${HEIGHT};
const root = document.querySelector(".pres");
const stage = root.querySelector(".pres-stage");
const svg = stage.querySelector("svg");
const $ = (sel) => root.querySelector(sel);
const readout = $("[data-readout]");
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
const sceneBtns = [...root.querySelectorAll("[data-scene]")];
const barBtns = [...root.querySelectorAll("[data-bar]")];
const viewBtns = [...root.querySelectorAll("[data-view]")];
const followBtn = $("[data-follow]"), playBtn = $("[data-play]");
const intro = $("[data-intro]"), card = $("[data-card]"), cardNum = $("[data-card-num]"), cardName = $("[data-card-name]"), cardSub = $("[data-card-sub]");
const verdictTag = $("[data-verdict]");
const capTitle = $("[data-cap-title]"), capText = $("[data-cap-text]"), capFine = $("[data-cap-fine]");
const still = matchMedia("(prefers-reduced-motion: reduce)");
const level = { difusa: 0, rasante: 0, perfil: 0, canto: 0, gap: 0, dent: 0, stack: 0 };
const ease = (t) => t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
const easeOut = (t) => 1 - Math.pow(1 - t, 3);
const fmt = (v, d = 1) => v.toFixed(d).replace(".", ",");
const edgeY = (x) => { for (let i = 0; i < EDGE.length - 1; i++) { const [ax, ay] = EDGE[i], [bx, by] = EDGE[i + 1]; if (x <= bx) return ay + ((Math.max(x, ax) - ax) / (bx - ax)) * (by - ay); } return EDGE[EDGE.length - 1][1]; };
const liftAt = (x, mm) => mm * EXAG * Math.pow(Math.max(0, (x + 10) / 86), 2);
const setOn = (el, on) => (on ? el.setAttribute("data-on", "") : el.removeAttribute("data-on"));

let scene = 0, t = 0, playing = !still.matches, follow = true, viewName = "general", frame = 0, last = 0, visible = false;
const vb = [0, 0, W, H], vbTarget = [0, 0, W, H];
const S = () => M.scenes[scene];

function beatAt(time) {
  let acc = 0, added = 0;
  const beats = S().beats;
  for (let i = 0; i < beats.length; i++) {
    const [id, dur, view, long, extra] = beats[i];
    if (time < acc + dur || i === beats.length - 1) {
      const u = Math.min(1, Math.max(0, (time - acc) / dur));
      return { i, id, u, view, long, added: added + extra * u, start: acc };
    }
    acc += dur; added += extra;
  }
}
const beatStart = (i) => S().beats.slice(0, i).reduce((acc, b) => acc + b[1], 0);
const addedTotal = () => S().beats.reduce((acc, b) => acc + b[4], 0);

function setScene(i) {
  scene = (i + M.scenes.length) % M.scenes.length;
  const s = S();
  const shape = s.lift === 0 ? 0 : s.lift === 3.4 ? 1 : 2;
  shapes.forEach((el, j) => (el.style.display = j === shape ? "" : "none"));
  dentWrap.style.display = s.golpe ? "" : "none";
  if (s.lift > 0) {
    const top = [], bottom = [];
    for (let x = -10; x <= 71; x += 3) { const y = edgeY(x) - 0.6; top.push(iso([x, y, PT + liftAt(x, s.lift)], P)); bottom.push(iso([x, y, PT], P)); }
    gap.setAttribute("d", "M" + [...top, ...bottom.reverse()].map((p) => p[0].toFixed(1) + " " + p[1].toFixed(1)).join("L") + "Z");
  } else gap.setAttribute("d", "");
  sceneBtns.forEach((b, j) => b.setAttribute("aria-pressed", String(j === scene)));
  barBtns.forEach((b, j) => b.setAttribute("aria-pressed", String(j === scene)));
  cardNum.textContent = "Escena " + (scene + 1) + " de " + M.scenes.length;
  cardName.textContent = s.name;
  cardSub.textContent = s.sub;
}
function setView(name) {
  viewName = name;
  vbTarget.splice(0, 4, ...M.VIEWS[name]);
  viewBtns.forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.view === name)));
  run();
}
function setFollow(on) {
  follow = on;
  followBtn.setAttribute("aria-pressed", String(on));
  followBtn.textContent = on ? "Zoom automático ✓" : "Zoom automático";
  if (!on) setView("general");
  run();
}
function setPlaying(on) {
  playing = on;
  playBtn.textContent = on ? "❚❚" : "▶";
  playBtn.setAttribute("aria-label", on ? "Pausa" : "Reproducir");
  run();
}
function step(dir) {
  setPlaying(false);
  let i = beatAt(t).i + dir;
  if (i >= S().beats.length) { setScene(scene + 1); i = 0; }
  if (i < 0) { setScene(scene - 1); i = S().beats.length - 1; }
  const dur = S().beats[i][1];
  t = beatStart(i) + Math.min(dur * 0.7, Math.max(dur - 0.05, 0.6));
  run();
}

function draw(dt) {
  const s = S();
  const ph = beatAt(t);
  const calm = still.matches;
  let off = [0, 0, 0], opacity = 1;
  if (ph.id === "intro") opacity = 0;
  if (ph.id === "coloca") { const e = 1 - easeOut(Math.min(1, ph.u * 1.4)); off = [0, 14 * e, 30 * e]; opacity = Math.min(1, ph.u / 0.2); }
  if (ph.id === "voltea") off = [0, 0, 18 * Math.sin(Math.PI * ease(ph.u))];
  if (ph.id === "retira") { const e = ease(ph.u); off = s.verdict === "OK" ? [0, -10 * e, 26 * e] : [0, 22 * e, 14 * e]; opacity = 1 - Math.max(0, (ph.u - 0.55) / 0.45); }
  bladeG.setAttribute("transform", translateAlong(P, off));
  bladeG.style.opacity = opacity.toFixed(3);
  const cap = /^[AB][1-4]$/.test(ph.id) ? +ph.id[1] : 0;
  const want = { difusa: 0, rasante: 0, perfil: 0, canto: 0 };
  if (cap) want[M.views[cap][0]] = 1;
  const faceB = ph.id[0] === "B" || (ph.id === "voltea" && ph.u > 0.5) || (s.caraB && ["infer", "veredicto", "retira"].includes(ph.id));
  const seated = ph.id === "intro" ? false : ph.id === "coloca" ? ph.u > 0.75 : ph.id === "voltea" ? (ph.u < 0.15 || ph.u > 0.85) : ph.id !== "retira" || ph.u < 0.15;
  const detected = s.golpe && !faceB && (ph.id === "A2" ? ph.u > 0.4 : ["A3", "A4", "infer", "veredicto"].includes(ph.id));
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
  // monitor de la estación
  let l1 = "LISTO", l2 = "apoye la pieza", v = "";
  if (ph.id === "sensor") { l1 = "PIEZA"; l2 = "detectada"; }
  else if (cap) { l1 = "CARA " + ph.id[0] + " " + cap + "/4"; l2 = M.views[cap][0]; }
  else if (ph.id === "voltea") { l1 = "VOLTEAR"; l2 = "muestreo cara B"; }
  else if (ph.id === "infer") { l1 = "ANALIZANDO"; l2 = "edge · 0,8 s"; }
  else if (verdictOn) { l1 = s.l1; l2 = s.l2; v = s.verdict; }
  if (scr1.textContent !== l1) scr1.textContent = l1;
  if (scr2.textContent !== l2) scr2.textContent = l2;
  scr1.dataset.v = v; scr2.dataset.v = v;
  // capas de presentación: portada, tarjeta de escena, etiqueta de veredicto y subtítulo
  setOn(intro, ph.id === "intro");
  setOn(card, ph.id === "coloca" && ph.u < 0.92);
  setOn(verdictTag, verdictOn && ph.u < (ph.id === "retira" ? 0.6 : 2));
  verdictTag.dataset.v = s.verdict; verdictTag.textContent = s.verdict;
  const key = cap ? "c" + cap : ph.id;
  let title = M.notes[key][0], text = M.notes[key][1];
  if (ph.id[0] === "B") title = "Cara B · " + M.views[cap][0];
  if (ph.id === "veredicto") text = s.final;
  if (!ph.long) text = s.sub;
  if (ph.id === "intro") { title = "Equipo Lupa"; text = "Prueba de concepto: cómo funcionaría la cuna de inspección en la salida de cada puesto de Enderezado."; }
  if (capTitle.textContent !== title) capTitle.textContent = title;
  if (capText.textContent !== text) capText.textContent = text;
  let fine;
  if (ph.id === "intro") fine = "datos simulados";
  else if (cap) fine = "cara " + ph.id[0] + " · " + cap + "/4 " + M.views[cap][1] + " · 0,125 s (en cámara lenta)";
  else if (ph.id === "voltea") fine = "+2,0 s solo en las piezas de muestreo";
  else if (ph.id === "infer") fine = "inferencia 0,8 s en paralelo";
  else if (verdictOn) fine = "tiempo añadido al operario en esta pieza ≈ " + fmt(addedTotal()) + " s · destino: " + s.dest;
  else fine = "pieza " + (scene + 1) + " de " + M.scenes.length;
  if (capFine.textContent !== fine) capFine.textContent = fine;
  const ro = "escena " + (scene + 1) + "/" + M.scenes.length + " · " + fmt(t, 0) + " / " + fmt(s.total, 0) + " s";
  if (readout.textContent !== ro) readout.textContent = ro;
  barBtns.forEach((b, j) => { b.firstChild.style.width = (j < scene ? 100 : j === scene ? (100 * t) / s.total : 0).toFixed(1) + "%"; });
  // zoom automático: sigue el paso
  if (follow && ph.view !== viewName) { viewName = ph.view; vbTarget.splice(0, 4, ...M.VIEWS[viewName]); viewBtns.forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.view === viewName))); }
  const kz = calm ? 1 : 1 - Math.exp(-dt / 0.45);
  let moving = false;
  for (let i = 0; i < 4; i++) { const d = vbTarget[i] - vb[i]; if (Math.abs(d) > 0.05) moving = true; vb[i] += d * kz; }
  if (!moving) for (let i = 0; i < 4; i++) vb[i] = vbTarget[i];
  svg.setAttribute("viewBox", vb.map((n) => n.toFixed(2)).join(" "));
}

function tick(now) {
  const dt = last ? Math.min((now - last) / 1000, 1 / 30) : 1 / 60;
  last = now;
  if (playing) {
    t += dt;
    if (t >= S().total) { t = 0; setScene(scene + 1); }
  }
  draw(dt);
  frame = visible ? requestAnimationFrame(tick) : 0;
}
const run = () => { if (!frame && visible) { last = 0; frame = requestAnimationFrame(tick); } };
new IntersectionObserver((entries) => { visible = entries[entries.length - 1].isIntersecting; if (visible) run(); }, { rootMargin: "120px 0px" }).observe(stage);
document.addEventListener("visibilitychange", () => { last = 0; });

const goScene = (j) => { setScene(j); t = 0; run(); };
sceneBtns.forEach((b, j) => b.addEventListener("click", () => goScene(j)));
barBtns.forEach((b, j) => b.addEventListener("click", () => goScene(j)));
viewBtns.forEach((b) => b.addEventListener("click", () => { setFollow(false); setView(b.dataset.view); }));
followBtn.addEventListener("click", () => setFollow(!follow));
playBtn.addEventListener("click", () => setPlaying(!playing));
$("[data-prev]").addEventListener("click", () => step(-1));
$("[data-next]").addEventListener("click", () => step(1));
$("[data-full]").addEventListener("click", () => (document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen?.()).catch?.(() => {}));
stage.addEventListener("click", () => setPlaying(!playing));
document.addEventListener("keydown", (event) => {
  if (event.target.closest && event.target.closest("button") && (event.key === " " || event.key === "Enter")) return;
  if (event.key === "ArrowRight") step(1);
  else if (event.key === "ArrowLeft") step(-1);
  else if (event.key === " ") setPlaying(!playing);
  else if (/^[1-5]$/.test(event.key)) goScene(+event.key - 1);
  else if (event.key === "f" || event.key === "F") $("[data-full]").click();
  else if (event.key === "z" || event.key === "Z") setFollow(!follow);
  else if (event.key === "Escape") { setFollow(false); setView("general"); }
  else return;
  event.preventDefault();
});

setScene(0);
setFollow(true);
if (still.matches) { setScene(3); t = beatStart(4) + 1; setPlaying(false); }
else setPlaying(true);
draw(1);
window.__lupa = { setScene, setView, setFollow, setPlaying, step, at: (time) => { t = time; setPlaying(false); for (let i = 0; i < 12; i++) draw(1); }, beats: () => S().beats, total: () => S().total };
`;

// ---------------------------------------------------------------- página
const otherTheme = theme === "dark" ? `<a class="tool" href="./">Tema claro</a>` : `<a class="tool" href="oscuro.html">Tema oscuro</a>`;
const page = `<div class="lx pres">
  <header class="pres-top">
    <div class="pres-brand"><b>Equipo Lupa · IMACASA PC08</b><span>Cuna de inspección · prueba de concepto</span></div>
    <ol class="pres-scenes">${SCENES.map((s, i) => `<li><button type="button" data-scene="${i}" aria-pressed="${i === 0}">${i + 1} · ${s.name}</button></li>`).join("")}</ol>
    <div class="pres-tools"><button type="button" class="tool" data-follow aria-pressed="true">Zoom automático ✓</button><button type="button" class="tool" data-full>Pantalla completa</button>${otherTheme}<a class="tool" href="https://github.com/MiorLear/imacasa-pc08-lupa">Código y reporte</a></div>
  </header>
  <div class="pres-stage" tabindex="0" role="region" aria-label="Animación de la cuna de inspección. Flechas: paso a paso; espacio: pausa; 1 a 5: escena; F: pantalla completa; Z: zoom automático">
    ${svg}
    <div class="pres-overlay" data-intro data-on><div>
      <small>Checkpoint 1 · Ingeniería de la IA · PC08 Enderezado</small>
      <h1>Cuna de inspección asistida por IA</h1>
      <p>Cómo se inspeccionaría cada machete al salir del puesto de Enderezado, sin atrasar al operario: cuatro capturas con luz distinta, inferencia en el edge y un veredicto en el semáforo.</p>
      <p class="fine">Datos simulados · capturas en cámara lenta · torcido dibujado 10× · sin paneles de cabina</p>
    </div></div>
    <div class="pres-card" data-card><small data-card-num>Escena 1 de 5</small><b data-card-name></b><span data-card-sub></span></div>
    <div class="pres-verdict" data-verdict></div>
  </div>
  <div class="pres-caption" aria-live="polite"><b data-cap-title>Equipo Lupa</b><span data-cap-text></span><em data-cap-fine></em></div>
  <footer class="pres-bottom">
    <div class="pres-ctrl"><button type="button" class="tool" data-prev aria-label="Paso anterior">◀</button><button type="button" class="tool" data-play aria-label="Pausa">❚❚</button><button type="button" class="tool" data-next aria-label="Paso siguiente">▶</button></div>
    <div class="pres-progress">${SCENES.map((s, i) => `<button type="button" data-bar="${i}" aria-label="Escena ${i + 1}: ${s.name}" style="flex:${s.total.toFixed(1)}"><i></i></button>`).join("")}</div>
    <div class="pres-explore"><span>Explorar</span>${Object.entries(VIEW_NAMES).map(([key, label]) => `<button type="button" data-view="${key}" aria-pressed="${key === "general"}">${label}</button>`).join("")}</div>
    <span class="pres-readout" data-readout></span>
  </footer>
</div>`;

const out = theme === "dark" ? "oscuro.html" : "index.html";
const html = k.pageHtml({ title: "Cuna de inspección PC08 · Prueba de concepto · Equipo Lupa", theme, body: page, script: kitScript() + live, width: 1200 })
  .replace("</style>", PAGE_CSS + "</style>")
  .replace('<html lang="en">', '<html lang="es">');
writeFileSync(join(HERE, out), html);
console.log("wrote", out, (html.length / 1024).toFixed(0) + " KB", "· escenas:", SCENES.map((s) => s.total.toFixed(1) + " s").join(", "));
