"use strict";
const $ = (s) => document.querySelector(s);
const fmtTs = (iso) => new Date(iso).toLocaleString("es-HN", { dateStyle: "short", timeStyle: "medium" });
const pct = (x) => (x * 100).toFixed(1) + " %";
let CAT = null, ME = null, liveStation = "PC08";
const lastBy = {};          // estacion -> ultimo evento
const feed = [];            // ultimos eventos (todas las estaciones)

async function api(path) {
  const r = await fetch(path, { credentials: "same-origin" });
  if (r.status === 401) { location.href = "/login"; throw new Error("401"); }
  return r.json();
}

function defName(code) { return code ? CAT.defectos[code].nombre : "—"; }
function multiTag(code) {
  const st = code && CAT.defectos[code].estaciones;
  return st && st.length > 1 ? `<span class="multi" title="Defecto compartido">${st.join(" · ")}</span>` : "";
}

/* ---------------- pestañas ---------------- */
$("#tabs").addEventListener("click", (e) => {
  const b = e.target.closest("button"); if (!b) return;
  document.querySelectorAll("#tabs button").forEach((x) => x.classList.toggle("on", x === b));
  document.querySelectorAll(".view").forEach((v) => v.classList.toggle("on", v.id === "v-" + b.dataset.v));
  if (b.dataset.v === "board") loadBoard();
  if (b.dataset.v === "hist") loadHistory();
});

/* ---------------- en vivo ---------------- */
function buildSeg() {
  $("#seg-live").innerHTML = Object.entries(CAT.estaciones).map(([k, v]) =>
    `<button data-s="${k}" class="${k === liveStation ? "on" : ""}">${k} ${v.nombre}${v.implementada ? "" : "<small>(sim.)</small>"}</button>`).join("");
  $("#seg-live").onclick = (e) => {
    const b = e.target.closest("button"); if (!b) return;
    liveStation = b.dataset.s;
    buildSeg();
    showLive(lastBy[liveStation]);
    renderFeed();
  };
}

const VIEWS = {
  PC08: ["superior-difusa", "superior-rasante", "perfil-contraluz", "canto-contraluz"],
  PC10: ["superior-difusa"], PC12: ["superior-difusa"],
};
function showViews(ev) {
  $("#views").innerHTML = VIEWS[liveStation].map((v) => `<span class="${ev && ev.vista === v ? "on" : ""}">${v}</span>`).join("");
  $("#views-note").textContent = liveStation === "PC08"
    ? "PC08: cuatro capturas por pieza. Superficie con luz difusa y rasante; geometría (torcido, ondulado, enconchado) con contraluz sobre la placa de referencia. Se muestra la vista que produjo el veredicto."
    : "Estación de otro equipo: datos simulados para mostrar la integración de las tres estaciones en una sola UI.";
}
function showLive(ev) {
  showViews(ev);
  if (!ev) {
    $("#live-verdict").className = "verdict"; $("#live-verdict").textContent = "—";
    $("#live-img").removeAttribute("src"); $("#live-meta").textContent = "esperando pieza…";
    return;
  }
  const v = $("#live-verdict");
  v.className = "verdict " + ev.veredicto; v.textContent = ev.veredicto;
  $("#live-st").textContent = `${ev.estacion} · ${ev.estacion_nombre}`;
  $("#live-piece").textContent = ev.pieza;
  $("#live-def").innerHTML = ev.defecto ? defName(ev.defecto) + multiTag(ev.defecto) : "Sin defecto";
  $("#live-conf").textContent = pct(ev.confianza);
  $("#live-bar").style.width = ev.confianza * 100 + "%";
  $("#live-meas").textContent = ev.medida_mm != null ? ev.medida_mm + " mm" : "—";
  $("#live-view").textContent = ev.vista + (ev.fuente === "instrumento" ? ` (por ${ev.usuario})` : "");
  $("#live-ts").textContent = fmtTs(ev.ts);
  if (ev.fuente === "camara" && ev.tiene_img !== 0) {
    $("#live-img").src = "/api/image/" + ev.id;
    $("#live-meta").textContent = `${ev.estacion} · ${ev.vista} · ${ev.pieza}`;
  } else {
    $("#live-img").removeAttribute("src");
    $("#live-meta").textContent = "registro de instrumento (sin imagen)";
  }
}

function renderFeed() {
  $("#feed").innerHTML = feed.filter((e) => e.estacion === liveStation).slice(0, 15).map((e) =>
    `<li><span class="pill ${e.veredicto}">${e.veredicto}</span><span>${e.pieza}<br><span class="muted">${e.defecto ? defName(e.defecto) : "—"}</span></span><span class="muted">${new Date(e.ts).toLocaleTimeString("es-HN")}</span></li>`).join("");
}

function connect() {
  const es = new EventSource("/api/stream");
  es.onopen = () => { $("#live-dot").classList.add("live"); $("#conn").textContent = "en vivo"; };
  es.onerror = () => { $("#live-dot").classList.remove("live"); $("#conn").textContent = "reconectando…"; };
  es.addEventListener("inspeccion", (m) => {
    const ev = JSON.parse(m.data);
    lastBy[ev.estacion] = ev;
    feed.unshift(ev); feed.length = Math.min(feed.length, 200);
    if (ev.estacion === liveStation) { showLive(ev); renderFeed(); }
    if ($("#v-board").classList.contains("on")) updateCard(ev.estacion);
  });
}

$("#kiosk").onclick = () => { document.body.classList.add("kiosk"); document.documentElement.requestFullscreen?.().catch(() => {}); };
$("#exit-kiosk").onclick = () => { document.body.classList.remove("kiosk"); document.exitFullscreen?.().catch(() => {}); };

/* ---------------- tablero ---------------- */
let STATS = {};
async function loadBoard() {
  STATS = await api("/api/stats?horas=24");
  $("#cards").innerHTML = Object.keys(CAT.estaciones).map((s) => `<div class="panel card" id="card-${s}"></div>`).join("");
  Object.keys(CAT.estaciones).forEach(updateCard);
}
function updateCard(s) {
  const el = $("#card-" + s); if (!el) return;
  const info = CAT.estaciones[s], st = STATS[s] || { conteo: {}, top: [] }, last = lastBy[s];
  const c = st.conteo, ok = c.OK || 0, bad = c.DEFECTO || 0, rev = c.REVISAR || 0, tot = ok + bad + rev || 1;
  el.innerHTML = `
    <h3>${s} · ${info.nombre} <span class="tag">${info.implementada ? "Lupa" : "simulada"}</span>
      ${last ? `<span class="pill ${last.veredicto}" style="margin-left:auto">${last.veredicto}</span>` : ""}</h3>
    <div class="thumb">${last && last.fuente === "camara" && last.tiene_img !== 0 ? `<img src="/api/image/${last.id}" alt="">` : ""}</div>
    <div class="stats"><div><b>${ok}</b><span>OK</span></div><div><b style="color:var(--bad)">${bad}</b><span>Defecto</span></div><div><b style="color:var(--warn)">${rev}</b><span>Revisar</span></div></div>
    <div class="bar"><i style="width:${ok / tot * 100}%;background:var(--ok)"></i><i style="width:${bad / tot * 100}%;background:var(--bad)"></i><i style="width:${rev / tot * 100}%;background:var(--warn)"></i></div>
    <p class="muted" style="font-size:13px;margin:10px 0 0">Tasa de defecto: <b>${(bad / tot * 100).toFixed(1)} %</b><br>
    Más frecuentes: ${st.top.map((t) => `${t.nombre} (${t.n})`).join(", ") || "—"}</p>`;
}

/* ---------------- historial ---------------- */
let page = 0; const PAGE = 25;
function fillFilters() {
  const f = $("#filters");
  f.estacion.innerHTML = `<option value="">Todas</option>` + Object.entries(CAT.estaciones).map(([k, v]) => `<option value="${k}">${k} ${v.nombre}</option>`).join("");
  f.defecto.innerHTML = `<option value="">Todos</option>` + Object.entries(CAT.por_estacion).map(([s, ds]) =>
    `<optgroup label="${s} ${CAT.estaciones[s].nombre}">` + ds.map((d) =>
      `<option value="${d}">${defName(d)}${CAT.defectos[d].estaciones.length > 1 ? " (PC10 · PC12)" : ""}</option>`).join("") + "</optgroup>").join("");
}
function qs() {
  const f = new FormData($("#filters")); const p = new URLSearchParams();
  for (const [k, v] of f) if (v) p.set(k, v);
  return p;
}
async function loadHistory() {
  const p = qs(); p.set("limit", PAGE); p.set("offset", page * PAGE);
  const d = await api("/api/history?" + p);
  const def = p.get("defecto");
  const banner = $("#multi-banner");
  if (def && CAT.defectos[def].estaciones.length > 1 && !p.get("estacion")) {
    banner.hidden = false;
    banner.textContent = `${defName(def)} se registra en ${CAT.defectos[def].estaciones.join(" y ")}. Es el mismo código de defecto; la columna Estación indica dónde se detectó. Filtra por estación para separarlos.`;
  } else banner.hidden = true;
  $("#rows").innerHTML = d.items.map((r) => `<tr>
    <td>${fmtTs(r.ts)}</td><td>${r.estacion} ${r.estacion_nombre}</td><td>${r.pieza}</td>
    <td><span class="pill ${r.veredicto}">${r.veredicto}</span></td>
    <td>${r.defecto ? defName(r.defecto) + multiTag(r.defecto) : "—"}</td>
    <td class="num">${pct(r.confianza)}</td><td class="num">${r.medida_mm != null ? r.medida_mm + " mm" : "—"}</td>
    <td>${r.fuente === "camara" ? "cámara" : r.fuente}${r.usuario ? " · " + r.usuario : ""}</td>
    <td>${r.tiene_img ? `<a href="#" data-img="${r.id}" data-cap="${r.pieza} · ${r.vista}">ver</a>` : "—"}</td></tr>`).join("")
    || `<tr><td colspan="9" class="muted">Sin resultados para estos filtros.</td></tr>`;
  const pages = Math.max(1, Math.ceil(d.total / PAGE));
  $("#page").textContent = `Página ${page + 1} de ${pages} · ${d.total} registros`;
  $("#prev").disabled = page === 0; $("#next").disabled = page + 1 >= pages;
  const csv = qs(); $("#csv").href = "/api/history.csv?" + csv;
}
$("#filters").addEventListener("submit", (e) => { e.preventDefault(); page = 0; loadHistory(); });
$("#reset").onclick = () => { $("#filters").reset(); page = 0; loadHistory(); };
$("#prev").onclick = () => { page--; loadHistory(); };
$("#next").onclick = () => { page++; loadHistory(); };
$("#rows").addEventListener("click", (e) => {
  const a = e.target.closest("a[data-img]"); if (!a) return;
  e.preventDefault();
  $("#dlg-img").src = "/api/image/" + a.dataset.img; $("#dlg-cap").textContent = a.dataset.cap;
  $("#dlg").showModal();
});

/* ---------------- registro manual ---------------- */
function fillManual() {
  $("#m-st").innerHTML = Object.entries(CAT.estaciones).map(([k, v]) => `<option value="${k}">${k} ${v.nombre}</option>`).join("");
  const sync = () => { $("#m-def").innerHTML = `<option value="">(ninguno)</option>` + CAT.por_estacion[$("#m-st").value].map((d) => `<option value="${d}">${defName(d)}</option>`).join(""); };
  $("#m-st").onchange = sync; sync();
}
$("#manual-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const f = Object.fromEntries(new FormData(e.target));
  f.medida_mm = f.medida_mm ? parseFloat(f.medida_mm) : null;
  const r = await fetch("/api/manual", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(f) });
  $("#m-msg").textContent = r.ok ? "Registrado." : "Error: " + (await r.json()).detail;
});

/* ---------------- inicio ---------------- */
(async () => {
  [ME, CAT] = await Promise.all([api("/api/me"), api("/api/catalog")]);
  $("#who").textContent = `${ME.usuario} · ${ME.rol}`;
  $("#tab-manual").hidden = !["calidad", "admin"].includes(ME.rol);
  buildSeg(); fillFilters(); fillManual();
  const h = await api("/api/history?limit=60");
  h.items.reverse().forEach((ev) => { lastBy[ev.estacion] = ev; feed.unshift(ev); });
  showLive(lastBy[liveStation]); renderFeed();
  connect();
})();
