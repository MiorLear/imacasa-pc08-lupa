"use strict";
const $ = (selector) => document.querySelector(selector);
const esc = (value) =>
  String(value ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const fmtTs = (iso) =>
  new Date(iso).toLocaleString("es-SV", {
    dateStyle: "short",
    timeStyle: "medium",
    timeZone: "America/El_Salvador",
  });
const fmtTime = (iso) =>
  new Date(iso).toLocaleTimeString("es-SV", {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    timeZone: "America/El_Salvador",
  });
const pct = (x) =>
  x != null && Number.isFinite(Number(x)) ? (Number(x) * 100).toFixed(1) + " %" : "—";
const num = (x) => Number(x).toLocaleString("es-SV");
const VIEW_NAMES = {
  "superior-difusa": "Difusa",
  "superior-rasante": "Rasante",
  "perfil-contraluz": "Perfil",
  "canto-contraluz": "Canto",
  superficie: "Superficie", canto: "Canto", oblicua: "Oblicua",
  instrumento: "Instrumento",
  "superior-escala": "Escala",
};
const VIEWS = {
  PC08: ["superficie", "canto", "oblicua"],
  PC10: ["superior-difusa"],
  PC12: ["superior-difusa"],
};
const SECTION_NAMES = {
  live: "Inspección",
  board: "Vista de línea",
  kpi: "Indicadores",
  hist: "Trazabilidad",
  manual: "Validación de calidad",
  upload: "Biblioteca de imágenes",
};
const ACTIONS = {
  OK: "Continuar según el criterio de calidad.",
  DEFECTO: "Separar para evaluación y posible corrección.",
  REVISAR: "Confirmar con calidad o con un instrumento.",
};
let CAT,
  ME,
  liveStation = "PC08",
  activeView = "live",
  paused = false,
  shownEvent = null,
  page = 0,
  STATS = {},
  statsTimer,
  statsRequest,
  uploadURL;
let historyRequest = 0;
const PAGE = 25,
  lastBy = {},
  feed = [];

function showError(error) {
  const banner = $("#app-error");
  banner.textContent =
    error.message || "No se pudo completar la operación. Intenta de nuevo.";
  banner.hidden = false;
}
function run(task) {
  return Promise.resolve().then(task).catch(showError);
}
async function api(path, options = {}) {
  const response = await fetch(path, {
    credentials: "same-origin",
    ...options,
  });
  if (response.status === 401) {
    location.href = "/login";
    throw new Error("La sesión ha terminado.");
  }
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw new Error(
      typeof data.detail === "string"
        ? data.detail
        : "No se pudo consultar el servicio.",
    );
  }
  return response.json();
}
function defName(code) {
  return CAT?.defectos[code]?.nombre || "Sin hallazgo registrado";
}
function multiTag(code) {
  const stations = CAT.defectos[code]?.estaciones;
  return stations?.length > 1
    ? `<span class="multi">${stations.map(esc).join(" · ")}</span>`
    : "";
}
function pill(verdict) {
  return `<span class="pill ${esc(verdict)}">${esc(verdict)}</span>`;
}
function canValidate() {
  return ["calidad", "admin"].includes(ME?.rol);
}
function viewName(view) {
  return VIEW_NAMES[view] || view || "—";
}
function switchView(view, focus = true) {
  if (!SECTION_NAMES[view] || (view === "manual" && !canValidate())) return;
  activeView = view;
  document.querySelectorAll("#tabs button").forEach((button) => {
    const selected = button.dataset.v === view;
    button.classList.toggle("on", selected);
    if (selected) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  });
  document
    .querySelectorAll(".view")
    .forEach((section) =>
      section.classList.toggle("on", section.id === "v-" + view),
    );
  $("#breadcrumb-view").textContent = SECTION_NAMES[view];
  $("#app-error").hidden = true;
  if (focus) {
    const heading = $("#v-" + view + " h1");
    heading.setAttribute("tabindex", "-1");
    heading.focus({ preventScroll: true });
  }
  if (view === "hist") run(loadHistory);
  if (view === "board") run(refreshStats);
  if (view === "kpi") run(loadKpis);
  if (view === "upload") renderLibrary();
}
$("#tabs").addEventListener("click", (event) => {
  const button = event.target.closest("button[data-v]");
  if (button) switchView(button.dataset.v);
});

function buildSeg() {
  $("#seg-live").innerHTML = Object.entries(CAT.estaciones)
    .map(
      ([station, info]) =>
        `<button data-s="${station}" class="${station === liveStation ? "on" : ""}" aria-pressed="${station === liveStation}">${station} <small>${esc(info.nombre)}</small></button>`,
    )
    .join("");
}
function selectStation(station) {
  if (!CAT.estaciones[station]) return;
  liveStation = station;
  $(".case-controls").hidden=station!=="PC08";
  setPaused(false);
  buildSeg();
  stopExhibition();
  if (station === "PC08") startExhibition();
  else showLive(lastBy[station]);
  renderFeed();
  renderSummary();
}
$("#seg-live").addEventListener("click", (event) => {
  const button = event.target.closest("button[data-s]");
  if (button) selectStation(button.dataset.s);
});
function setPaused(value) {
  paused=value;
  $('#pause').setAttribute('aria-pressed',String(value));
  $('#pause').textContent=value?'Reanudar exhibición':'Pausar exhibición';
  $('#inspection-state').classList.toggle('is-paused',value);
  $('#inspection-state-title').textContent=value?'Caso seleccionado':'Exhibición del dataset';
  $('#inspection-state-copy').textContent=value?'La imagen queda fija para revisarla. Solo se registra al evaluar o validar.':'Las muestras rotan sin generar registros de inspección.';
  $('#resume-live').hidden=!value;
}
$('#resume-live').onclick=()=>startExhibition();
$('#pause').onclick=()=>{if(paused)startExhibition();else {stopExhibition();setPaused(true)}};
function caseFinding(event) {
  if(event?.analysis?.method==='pc08-modeb')return event.analysis.message;
  if(event?.analysis)return event.analysis.hypotheses.join(' · ')||'Sin clasificación automática';
  return event?.defecto?defName(event.defecto):event?.fuente==='instrumento'?'Sin defecto confirmado':'Sin hallazgo';
}
function showLive(event) {
  shownEvent=event||null;
  const shown=event?.kind==='exhibicion'&&!!event?.veredicto,pending=event?.kind==='exhibicion'&&event?.pending,reference=event?.kind==='exhibicion'&&!shown,upload=event?.kind==='carga',a0=event?.analysis;
  const model=a0?.method==='pc08-modeb',a=model?null:a0;
  $('#camera-label').textContent=liveStation+' · '+CAT.estaciones[liveStation].nombre;
  $('#views').innerHTML=event?.vista?'<span class="on">'+esc(viewName(event.vista))+'</span>':'';
  $('#views-note').textContent=liveStation!=='PC08'?'Estación reservada para integración futura.':shown?'Resultado del modelo sobre esta muestra del dataset. La exhibición no guarda registros; usa Ampliar captura para revisar los filtros.':reference?'Referencia sintética. La etiqueta pertenece al dataset y no es una predicción.':upload?'Archivo de este caso. No se añade al dataset ni a la exhibición.':'Captura conservada con esta evaluación. '+(model?'Las cajas marcan las regiones donde el modelo ve el defecto.':'Las regiones son indicios exploratorios.');
  const verdict=event?.veredicto;
  $('#decision-panel').className='panel decision-panel'+(verdict?' '+verdict:'');
  $('#live-verdict').className='verdict'+(verdict?' '+verdict:'');
  $('#live-verdict').textContent=pending?'Analizando…':reference||upload?'Sin evaluar':a?'Revisión requerida':verdict||'Sin evaluaciones';
  $('#decision-symbol').textContent=reference||upload?'—':{OK:'✓',DEFECTO:'×',REVISAR:'!'}[verdict]||'—';
  $('#decision-action').textContent=pending?'El modelo está revisando la muestra.':reference||upload?'Selecciona Evaluar caso y guardar para ejecutar el análisis.':a?a.message:ACTIONS[verdict]||'Selecciona una muestra o sube una imagen.';
  $('#live-def').textContent=pending?'Analizando…':reference?(event?.error||'Sin análisis ejecutado'):upload?'Archivo preparado':caseFinding(event);
  $('#live-conf').textContent=event?.fuente==='instrumento'?'Confirmación de calidad':a||reference||upload?'No disponible':event?pct(event.confianza):'—';
  $('#live-bar').style.width=model?Math.round(100*event.confianza)+'%':'0%';
  $('#live-piece').textContent=event?.pieza||'—';
  $('#live-st').textContent=event?liveStation+' · '+CAT.estaciones[liveStation].nombre:'—';
  $('#live-meas').textContent=event?.medida_mm!=null?event.medida_mm+' mm':'—';
  $('#live-view').textContent=event?viewName(event.vista):'—';
  $('#live-ts').textContent=event?.ts?fmtTs(event.ts):'No registrada';
  $('#review-piece').hidden=!event?.id||!canValidate()||event.fuente==='instrumento';
  const partition={train:'Muestra usada en entrenamiento',test:'Muestra reservada para prueba',external:'Archivo externo; generalización sin validar'}[model?a0.input_partition:a?.ml?.input_partition]||'';
  $('#analysis-message').textContent=model?['Modelo '+a0.model_version+' · modo b (veredicto y localización)',partition,'Confianza sin calibrar: margen respecto al umbral','Inferencia '+a0.predict.inference_ms+' ms'].filter(Boolean).join('. ')+'.':a?(a.trained_model?'ML experimental · '+a.ml.version+'. '+partition+'. Puntuaciones sin calibrar; umbral 0,50. Las cajas provienen de filtros. ':'Método exploratorio. '+(a.ml?.reason||'')+' ')+(a.capture_assumption||'')+' No confirma ausencia de defectos.':'';
  $('#model-report-link').hidden=!a?.trained_model;
  $('#case-checks-details').hidden=!a;$('#case-checks-details').open=!!a?.trained_model;
  $('#case-checks').innerHTML=a?a.checks.map(c=>'<div><strong>'+esc(c.class)+(c.ml_score!=null?' <b class="ml-score">'+Number(c.ml_score).toFixed(3)+' / 1</b>':'')+'</strong><span>'+esc(checkStatus(c.status))+'</span></div>').join(''):'';
  $('#region-toggle-label').hidden=!a0?.regions?.length;
  // En exhibición las cajas se muestran de entrada para que el resultado se vea en la rotación.
  $('#region-toggle').checked=!!(shown&&event.overlay);
  const url=shown&&event.overlay?event.overlay:event?.image_url;
  $('#live-img').hidden=!url;$('#frame-empty').hidden=!!url;$('#enlarge-live').disabled=!url;
  if(url)$('#live-img').src=url;else $('#live-img').removeAttribute('src');
  $('#frame-source').textContent=shown?'EXHIBICIÓN · RESULTADO DEL MODELO':reference?'REFERENCIA SINTÉTICA':upload?'ARCHIVO DEL CASO':event?.kind==='evaluacion'?'CASO GUARDADO':'SIN CAPTURA';
  $('#live-meta').textContent=event?[event.pieza,viewName(event.vista),event.ts?fmtTime(event.ts):'Sin registrar'].join(' · '):'Sin captura';
  $('#frame-empty strong').textContent=liveStation==='PC08'?'Sin captura seleccionada':'Integración futura';
  $('#frame-empty span').textContent=liveStation==='PC08'?'Selecciona una imagen del dataset.':'Esta estación todavía no recibe evaluaciones.';
}
function checkStatus(value){return ({indicio_ml_experimental:'Supera el umbral · revisar',bajo_umbral_ml_no_concluyente:'Bajo el umbral · no descarta el defecto',no_evaluable_en_esta_vista:'No evaluable con esta captura',pendiente_clasificacion_ml:'Textura localizada; clase pendiente',sin_indicio_en_ventana_no_concluyente:'Sin indicio concluyente',sin_indicio_cromatico_no_concluyente:'Sin indicio cromático concluyente',indicio_cromatico_compatible_quemada:'Indicio cromático compatible con quemada'})[value]||value.replaceAll('_',' ')}
$('#region-toggle').onchange=()=>{const on=$('#region-toggle').checked;if(shownEvent?.overlay)$('#live-img').src=on?shownEvent.overlay:shownEvent.image_url;else if(shownEvent?.id)$('#live-img').src=shownEvent.image_url+(on?'?overlay=1':'')};
$("#live-img").onerror = () => {
  $("#enlarge-live").disabled = true;
  $("#live-img").hidden = true;
  $("#frame-empty").hidden = false;
  $("#frame-empty strong").textContent = "Captura no disponible";
  $("#frame-empty span").textContent =
    "El resultado sigue conservado en el historial.";
};
function renderFeed() {
  // No sustituir el botón que una persona está recorriendo con el teclado.
  if ($("#feed").contains(document.activeElement)) return;
  const items = feed
    .filter((event) => event.estacion === liveStation)
    .slice(0, 5);
  $("#feed").innerHTML =
    items
      .map(
        (event) =>
          `<li><button type="button" class="feed-select" data-event-id="${Number(event.id)}" aria-pressed="${paused && shownEvent?.id === event.id}" aria-label="Revisar ${esc(event.pieza)}: ${esc(event.veredicto)}"><span class="feed-piece"><strong>${esc(event.pieza)}</strong><span class="muted">${esc(caseFinding(event))}${event.fuente === "instrumento" ? " · Instrumento" : ""}</span></span>${pill(event.veredicto)}<span class="feed-time">${fmtTime(event.ts)}</span><span class="feed-open" aria-hidden="true">↗</span></button></li>`,
      )
      .join("") ||
    '<li class="empty-list">Sin inspecciones en esta estación.</li>';
}
$("#feed").addEventListener("focusout", (event) => {
  if (!event.currentTarget.contains(event.relatedTarget)) renderFeed();
});
$("#feed").addEventListener("click", (click) => {
  const button = click.target.closest("button[data-event-id]");
  if (!button) return;
  const event = feed.find((item) => item.id === Number(button.dataset.eventId) && item.estacion === liveStation);
  if (!event) return;
  selectRecordedCase(event);
  $("#decision-panel").focus({ preventScroll: true });
  renderFeed();
  $(".inspection-grid").scrollIntoView({
    behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth",
    block: "start",
  });
});
$("#enlarge-live").onclick = () => {
  if (!shownEvent || $("#enlarge-live").disabled) return;
  // Fijar la captura antes de ampliar evita cambiar de pieza debajo del diálogo.
  setPaused(true);
  renderFeed();
  stopExhibition();
  const e=shownEvent,model=e.analysis?.method==='pc08-modeb';
  openDetail({
    cap:`${e.pieza} · ${viewName(e.vista)}${e.ts?' · '+fmtTs(e.ts):' · Sin registrar'}`,
    original:e.image_url,
    result:e.overlay||(e.id&&e.analysis?.regions?.length?e.image_url+'?overlay=1':null),
    filters:e.kind==='exhibicion'&&e.sample_id&&e.veredicto?'/api/samples/'+encodeURIComponent(e.sample_id)+'/filters':e.id&&model?'/api/cases/'+Number(e.id)+'/filters':null,
  });
};
// Detalle: captura, resultado con cajas y cada filtro que aplicó el modelo.
let detailToken=0;
function openDetail({cap,original,result,filters}){
  const token=++detailToken,tabs=[{key:'captura',title:'Captura',desc:'Imagen conservada tal como se recibió.',image:original}];
  if(result)tabs.push({key:'resultado',title:'Resultado',desc:'Regiones donde el modelo ubica el defecto.',image:result});
  const paint=(list,active,note)=>{
    $('#dlg-tabs').innerHTML=list.map(t=>'<button type="button" role="tab" data-k="'+esc(t.key)+'" aria-selected="'+(t.key===active)+'">'+esc(t.title)+'</button>').join('')+(note?'<span class="dlg-note">'+esc(note)+'</span>':'');
    const t=list.find(x=>x.key===active)||list[0];
    $('#dlg-img').src=t.image;$('#dlg-img').alt=t.title;$('#dlg-desc').textContent=t.desc||'';
    $('#dlg-tabs').onclick=(ev)=>{const b=ev.target.closest('button[data-k]');if(b)paint(list,b.dataset.k,note)};
  };
  $('#dlg-cap').textContent=cap;
  paint(tabs,result?'resultado':'captura',filters?'Cargando filtros…':'');
  $('#dlg').showModal();
  if(!filters)return;
  api(filters).then(data=>{
    if(token!==detailToken)return;
    const extra=data.panels.filter(p=>p.key!=='original').map(p=>({...p,title:p.title}));
    const current=$('#dlg-tabs [aria-selected="true"]')?.dataset.k||'captura';
    paint([...tabs,...extra],current,'');
  }).catch(err=>{if(token===detailToken)paint(tabs,$('#dlg-tabs [aria-selected="true"]')?.dataset.k||'captura','Filtros no disponibles: '+err.message)});
}
function renderSummary() {
  const stats = STATS[liveStation] || { conteo: {}, top: [] };
  const counts = stats.conteo;
  const ok = counts.OK || 0,
    bad = counts.DEFECTO || 0,
    review = counts.REVISAR || 0,
    total = ok + bad + review;
  $("#metric-total").textContent = num(total);
  $("#metric-ok").textContent = num(ok);
  $("#metric-bad").textContent = num(bad);
  $("#metric-review").textContent = num(review);
  $("#metric-rate").textContent = total
    ? pct(ok / total) + " de los registros"
    : "Sin registros en las últimas 24 h";
  const max = Math.max(...stats.top.map((item) => item.n), 1);
  $("#defect-bars").innerHTML =
    stats.top
      .map(
        (item) =>
          `<div class="defect-row"><div><span>${esc(item.nombre)}</span><strong>${num(item.n)} registros</strong></div><div class="defect-track"><i style="width:${(item.n / max) * 100}%"></i></div></div>`,
      )
      .join("") ||
    '<p class="muted small">Sin defectos registrados en este periodo.</p>';
}
async function refreshStats() {
  if (statsRequest) return statsRequest;
  statsRequest = api("/api/stats?horas=24")
    .then((stats) => {
      STATS = stats;
      renderSummary();
      renderCards();
    })
    .finally(() => {
      statsRequest = null;
    });
  return statsRequest;
}
function scheduleStats() {
  if (!statsTimer)
    statsTimer = setTimeout(() => {
      statsTimer = null;
      run(refreshStats);
    }, 1500);
}
function renderCards() {
  $("#cards").innerHTML = Object.entries(CAT.estaciones)
    .map(([station, info]) => {
      const counts = STATS[station]?.conteo || {},
        ok = counts.OK || 0,
        bad = counts.DEFECTO || 0,
        review = counts.REVISAR || 0,
        total = ok + bad + review;
      const last = lastBy[station],
        hasImage = last?.fuente === "camara" && last.tiene_img !== 0;
      return `<article class="panel card"><div class="station-card-head"><strong class="station-id">${station}</strong><span class="tag">${station === "PC08" ? "ESTACIÓN PROPUESTA" : "INTEGRACIÓN FUTURA"}</span></div><h3>${esc(info.nombre)}</h3><div class="thumb">${hasImage ? `<img src="/api/image/${Number(last.id)}" alt="Última captura de ${station}">` : "<span>Sin imagen conservada</span>"}${last ? pill(last.veredicto) : ""}</div><div class="stats"><div><b>${num(ok)}</b><span>OK</span></div><div><b>${num(bad)}</b><span>Defecto</span></div><div><b>${num(review)}</b><span>Revisar</span></div></div><div class="bar" aria-hidden="true"><i style="width:${total ? (ok / total) * 100 : 0}%;background:var(--ok)"></i><i style="width:${total ? (bad / total) * 100 : 0}%;background:var(--bad)"></i><i style="width:${total ? (review / total) * 100 : 0}%;background:#c58b2e"></i></div><p class="card-note">${num(total)} casos y validaciones<br>Historial de esta estación.</p><button class="btn full-width" data-open-station="${station}">Abrir estación</button></article>`;
    })
    .join("");
}
$("#cards").addEventListener("click", (event) => {
  const button = event.target.closest("button[data-open-station]");
  if (button) {
    selectStation(button.dataset.openStation);
    switchView("live");
  }
});
$("#refresh-board").onclick = () => run(refreshStats);
function remember(event) {
  lastBy[event.estacion] = event;
  if(!feed.some(item=>item.id===event.id))feed.unshift(event);
  feed.length = Math.min(feed.length, 200);
}
function connect() {
  const stream = new EventSource("/api/stream");
  stream.onopen = () => {
    $("#live-dot").classList.add("live");
    $("#conn").textContent = "Servicio conectado";
  };
  stream.onerror = () => {
    $("#live-dot").classList.remove("live");
    $("#conn").textContent = "Reconectando…";
  };
  stream.addEventListener("inspeccion", (message) => {
    try {
      const event = JSON.parse(message.data);
      remember(event);
      if (event.estacion === liveStation) {
        // El resultado solicitado o la muestra elegida conservan el foco.
        renderFeed();
      }
      if (activeView === "board") renderCards();
      scheduleStats();
    } catch {
      showError(new Error("Se recibió un registro que no se pudo mostrar."));
    }
  });
  window.addEventListener("pagehide", () => stream.close(), { once: true });
}
$("#kiosk").onclick = () => {
  document.body.classList.add("kiosk");
  document.documentElement.requestFullscreen?.().catch(() => {});
};
$("#exit-kiosk").onclick = () => {
  document.body.classList.remove("kiosk");
  if (document.fullscreenElement) document.exitFullscreen?.().catch(() => {});
};
document.addEventListener("fullscreenchange", () => {
  if (!document.fullscreenElement) document.body.classList.remove("kiosk");
});

function fillFilters() {
  const form = $("#filters");
  form.elements.estacion.innerHTML =
    '<option value="">Todas</option>' +
    Object.entries(CAT.estaciones)
      .map(
        ([station, info]) =>
          `<option value="${station}">${station} · ${esc(info.nombre)}</option>`,
      )
      .join("");
  form.elements.defecto.innerHTML =
    '<option value="">Todos</option>' +
    Object.entries(CAT.defectos)
      .map(
        ([code, info]) =>
          `<option value="${code}">${esc(info.nombre)} · ${info.estaciones.join("/")}</option>`,
      )
      .join("");
  form.elements.estacion.value = "PC08";
}
function queryFilters() {
  const params = new URLSearchParams();
  for (const [key, value] of new FormData($("#filters")))
    if (value) params.set(key, value);
  return params;
}
async function loadHistory() {
  const ticket = ++historyRequest,
    params = queryFilters();
  params.set("limit", PAGE);
  params.set("offset", page * PAGE);
  const data = await api("/api/history?" + params);
  if (ticket !== historyRequest) return;
  const pages = Math.max(1, Math.ceil(data.total / PAGE));
  if (page >= pages) {
    page = pages - 1;
    return loadHistory();
  }
  const defect = params.get("defecto"),
    stations = CAT.defectos[defect]?.estaciones;
  $("#multi-banner").hidden = !(
    stations?.length > 1 && !params.get("estacion")
  );
  if (!$("#multi-banner").hidden)
    $("#multi-banner").textContent =
      `${defName(defect)} se registra en ${stations.join(" y ")}. La columna Estación distingue su origen.`;
  $("#rows").innerHTML =
    data.items
      .map(
        (row) =>
          `<tr><td class="h-ts" data-label="Fecha y hora">${fmtTs(row.ts)}</td><td data-label="Estación">${esc(row.estacion)}</td><td class="mono h-piece" data-label="Pieza">${esc(row.pieza)}</td><td class="h-verdict" data-label="Veredicto">${pill(row.veredicto)}</td><td data-label="Hallazgo">${esc(caseFinding(row))}</td><td class="num" data-label="Confianza">${row.fuente === "instrumento" ? "No aplica" : pct(row.confianza)}</td><td class="num" data-label="Medida">${row.medida_mm != null ? esc(row.medida_mm) + " mm" : "—"}</td><td data-label="Origen">${row.fuente === "instrumento" ? "Calidad" : row.fuente === "archivo" ? "Archivo de caso" : "Dataset"}${row.usuario ? " · " + esc(row.usuario) : ""}</td><td class="h-actions" data-label="Imagen">${row.tiene_img ? `<button class="text-btn" data-img="${Number(row.id)}" data-regions="${row.analysis?.regions?.length ? 1 : 0}" data-model="${row.analysis?.method === "pc08-modeb" ? 1 : 0}" data-cap="${esc(row.pieza + " · " + viewName(row.vista))}">Ver imagen</button><button class="text-btn" data-case="${Number(row.id)}">Abrir caso</button>` : "—"}</td></tr>`,
      )
      .join("") ||
    '<tr><td colspan="9" class="muted">Sin resultados para estos filtros.</td></tr>';
  $("#page").textContent =
    `Página ${page + 1} de ${pages} · ${num(data.total)} registros`;
  $("#prev").disabled = page === 0;
  $("#next").disabled = page + 1 >= pages;
  $("#csv").href = "/api/history.csv?" + queryFilters();
}
$("#filters").addEventListener("submit", (event) => {
  event.preventDefault();
  page = 0;
  run(loadHistory);
});
$("#reset").onclick = () => {
  HTMLFormElement.prototype.reset.call($("#filters"));
  page = 0;
  run(loadHistory);
};
$("#prev").onclick = () => {
  if (page > 0) {
    page--;
    run(loadHistory);
  }
};
$("#next").onclick = () => {
  page++;
  run(loadHistory);
};
$("#open-history").onclick = () => {
  $("#filters").elements.estacion.value = liveStation;
  page = 0;
  switchView("hist");
};
$("#rows").addEventListener("click", (event) => {
  const caseButton=event.target.closest("button[data-case]");
  if(caseButton){run(async()=>{const record=await api("/api/cases/"+Number(caseButton.dataset.case));selectRecordedCase(record);switchView("live");});return;}
  const button = event.target.closest("button[data-img]");
  if (!button) return;
  const iid=Number(button.dataset.img);
  openDetail({cap:button.dataset.cap+' · Captura del caso',original:'/api/image/'+iid,result:button.dataset.regions==='1'?'/api/image/'+iid+'?overlay=1':null,filters:button.dataset.model==='1'?'/api/cases/'+iid+'/filters':null});
});
$("#dlg").addEventListener("click", (event) => {
  if (event.target === event.currentTarget) {
    const box = event.currentTarget.getBoundingClientRect();
    if (
      event.clientX < box.left ||
      event.clientX > box.right ||
      event.clientY < box.top ||
      event.clientY > box.bottom
    )
      event.currentTarget.close();
  }
});
function fillManualDefects() {
  $("#m-def").innerHTML =
    '<option value="">Sin defecto</option>' +
    CAT.por_estacion[$("#m-st").value]
      .map((code) => `<option value="${code}">${esc(defName(code))}</option>`)
      .join("");
}
function fillManual() {
  $("#m-st").innerHTML = Object.entries(CAT.estaciones)
    .map(
      ([station, info]) =>
        `<option value="${station}">${station} · ${esc(info.nombre)}</option>`,
    )
    .join("");
  fillManualDefects();
  $("#m-st").onchange = fillManualDefects;
}
$("#review-piece").onclick = () => {
  if (!shownEvent) return;
  const event = { ...shownEvent },
    form = $("#manual-form");
  form.elements.estacion.value = event.estacion;
  fillManualDefects();
  form.elements.pieza.value = event.pieza;
  form.elements.defecto.value = event.defecto || "";
  form.elements.medida_mm.value = event.medida_mm ?? "";
  form.elements.veredicto.value = event.veredicto === "OK" ? "OK" : "DEFECTO";
  $("#m-msg").textContent =
    "Confirma el veredicto y la medida antes de guardar.";
  switchView("manual");
};
$("#manual-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.target,
    button = form.querySelector('button[type="submit"]'),
    message = $("#m-msg");
  button.disabled = true;
  const body = Object.fromEntries(new FormData(form));
  body.pieza = body.pieza.trim();
  body.medida_mm = body.medida_mm === "" ? null : Number(body.medida_mm);
  if (!body.pieza) {
    message.textContent = "Escribe el identificador de la pieza.";
    message.className = "form-message error";
    button.disabled = false;
    return;
  }
  try {
    await api("/api/manual", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    message.textContent = `Validación guardada para ${body.pieza}. Puedes consultarla en Trazabilidad.`;
    message.className = "form-message success";
    await refreshStats();
  } catch (error) {
    message.textContent = error.message;
    message.className = "form-message error";
  } finally {
    button.disabled = false;
  }
});
run(async () => {
  [ME, CAT] = await Promise.all([api("/api/me"), api("/api/catalog")]);
  $("#who").textContent = ME.usuario;
  $("#avatar").textContent = ME.usuario.slice(0, 2).toUpperCase();
  $("#user-role").textContent =
    {
      calidad: "Equipo de calidad",
      admin: "Administración",
      operador: "Operación · evaluación de casos",
    }[ME.rol] || ME.rol;
  $("#tab-manual").hidden = !canValidate();
  $("#today").textContent = new Date().toLocaleDateString("es-SV", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "America/El_Salvador",
  });
  buildSeg();
  fillFilters();
  fillManual();
  const [history, ...latest] = await Promise.all([
    api("/api/history?limit=90"),
    ...Object.keys(CAT.estaciones).map((station) =>
      api("/api/history?limit=1&estacion=" + station),
    ),
  ]);
  history.items.slice().reverse().forEach(remember);
  latest.forEach((result) => {
    if (result.items[0]) lastBy[result.items[0].estacion] = result.items[0];
  });
  await loadSamples();
  startExhibition();
  renderFeed();
  await refreshStats();
  connect();
  setInterval(() => {
    if (!document.hidden) run(refreshStats);
  }, 30000);
});

// La exhibición es solo una presentación local: nunca POST ni escritura de historial.
let sampleItems=[], sampleIndex=0, exhibitionTimer=null, pendingCaseFile=null, casePreviewURL=null, evaluatingCase=false;
let sampleToken=0, exhibitionRun=0;
// Barra de progreso sobre la captura mientras el servidor procesa la imagen.
// El tiempo real no se conoce: avanza de forma asintótica hasta 90 % y se completa al llegar el resultado.
const progress={token:0,timer:null,show:null,
  start(label,expectedMs=800){
    const token=++this.token,t0=performance.now();clearInterval(this.timer);clearTimeout(this.show);
    $('#processing-label').textContent=label;$('#processing-fill').style.width='0%';$('#processing-time').textContent='0,0 s';
    $('#processing').classList.remove('done');
    // Un resultado en caché llega en milisegundos: no se muestra la barra para evitar parpadeo.
    this.show=setTimeout(()=>{if(token===this.token)$('#processing').hidden=false},150);
    this.timer=setInterval(()=>{
      const t=performance.now()-t0,pctv=Math.round(90*(1-Math.exp(-t/expectedMs)));
      $('#processing-fill').style.width=pctv+'%';$('#processing-bar').setAttribute('aria-valuenow',String(pctv));
      $('#processing-time').textContent=(t/1000).toFixed(1).replace('.',',')+' s';
    },100);
    return token;
  },
  done(token){
    if(token!==this.token)return;
    clearInterval(this.timer);clearTimeout(this.show);
    if($('#processing').hidden)return;
    $('#processing-fill').style.width='100%';$('#processing-bar').setAttribute('aria-valuenow','100');$('#processing').classList.add('done');
    setTimeout(()=>{if(token===this.token)$('#processing').hidden=true},350);
  }};
const RESULT_MIN_MS=2500, CYCLE_MS=8000;
function stopExhibition(){exhibitionRun++;clearTimeout(exhibitionTimer);exhibitionTimer=null;}
function disposeCasePreview(){if(casePreviewURL)URL.revokeObjectURL(casePreviewURL);casePreviewURL=null;}
function resetCaseFile(){disposeCasePreview();pendingCaseFile=null;$('#case-file').value='';$('#upload-case-view').hidden=true;}
// Muestra la imagen, pide el análisis (sin guardar) y resuelve cuando el resultado ya está en pantalla.
async function showSample(sample){
  if(!sample)return;
  const token=++sampleToken;
  $('#sample-select').value=sample.id;
  $('#sample-reference').textContent='Etiqueta de referencia: '+sample.labels.join(' + ')+' · '+sample.batch+' · no es una predicción';
  const base={kind:'exhibicion',image_url:sample.image_url,sample_id:sample.id,pieza:sample.id,vista:({S:'superficie',C:'canto',T:'oblicua'})[sample.view],fuente:'dataset'};
  showLive({...base,pending:sample.view==='S'||sample.view==='C'});
  $('#evaluate-case').disabled=false;
  $('#evaluate-case').textContent='Evaluar caso y guardar';
  if(sample.view!=='S'&&sample.view!=='C'){if(token===sampleToken)showLive(base);return true;}
  const p=progress.start('Procesando imagen · '+(sample.view==='S'?'superficie':'canto'),sample.view==='S'?700:250);
  try{
    const r=await api('/api/samples/'+encodeURIComponent(sample.id)+'/analysis');
    progress.done(p);
    if(token!==sampleToken)return false;
    showLive({...base,veredicto:r.veredicto,confianza:r.confianza,analysis:r.analysis,overlay:r.overlay});
  }catch(err){
    progress.done(p);
    if(token!==sampleToken)return false;
    showLive({...base,error:'Análisis no disponible: '+err.message});
  }
  return true;
}
function startExhibition(){
  stopExhibition();resetCaseFile();
  if(liveStation!=='PC08')return;
  setPaused(false);
  if(!sampleItems.length){showLive(null);$('#case-message').textContent='El catálogo está vacío. Configura DATASET_DIR en el servidor.';$('#evaluate-case').disabled=true;return;}
  const run=++exhibitionRun;
  const step=async()=>{
    if(run!==exhibitionRun||paused)return;
    if(document.hidden||evaluatingCase){exhibitionTimer=setTimeout(step,1000);return;}
    const t0=performance.now();
    const ok=await showSample(sampleItems[sampleIndex%sampleItems.length]);
    if(run!==exhibitionRun||paused||!ok)return;
    // El resultado queda al menos RESULT_MIN_MS en pantalla aunque el análisis tarde.
    const wait=Math.max(RESULT_MIN_MS,CYCLE_MS-(performance.now()-t0));
    exhibitionTimer=setTimeout(()=>{sampleIndex=(sampleIndex+1)%sampleItems.length;step();},wait);
  };
  step();
}
function chooseSample(id){
  const index=sampleItems.findIndex(s=>s.id===id);if(index<0)return;
  liveStation='PC08';$('.case-controls').hidden=false;buildSeg();resetCaseFile();stopExhibition();sampleIndex=index;setPaused(true);showSample(sampleItems[index]);
  $('#case-message').textContent='Muestra seleccionada. Solo se guardará un registro al evaluar el caso.';
  if(activeView!=='live')switchView('live');
}
function selectRecordedCase(record){
 stopExhibition();resetCaseFile();liveStation=record.estacion;buildSeg();$('.case-controls').hidden=liveStation!=='PC08';setPaused(true);
 if(record.sample_id){sampleIndex=sampleItems.findIndex(s=>s.id===record.sample_id);showSample(sampleItems[sampleIndex]);}
 else $('#sample-reference').textContent='Archivo conservado con el caso · fuera del dataset';
 showLive(record);$('#evaluate-case').disabled=!record.sample_id;
 $('#evaluate-case').textContent='Evaluar de nuevo y guardar';
 $('#case-message').textContent=record.sample_id?'Caso archivado. Una nueva evaluación generará otro registro.':'Caso archivado de un archivo. Para otro análisis, elige una muestra o sube una imagen.';
}
async function loadSamples(){
  const data=await api('/api/samples');sampleItems=data.items;
  $('#sample-select').innerHTML=sampleItems.map(s=>'<option value="'+esc(s.id)+'">'+esc(s.id+' · '+s.labels.join(' + '))+'</option>').join('');
  renderLibrary();
}
function renderLibrary(){
  const q=$('#library-search').value.toLocaleLowerCase(),view=$('#library-view').value;
  const shown=sampleItems.filter(s=>(!view||s.view===view)&&(!q||(s.id+' '+s.labels.join(' ')).toLocaleLowerCase().includes(q)));
  $('#library-count').textContent=shown.length+' de '+sampleItems.length+' imágenes';
  $('#sample-grid').innerHTML=shown.map(s=>'<button class="sample-card" data-sample="'+esc(s.id)+'"><img loading="lazy" src="'+esc(s.image_url)+'" alt="Referencia sintética '+esc(s.labels.join(' + '))+'"><strong>'+esc(s.labels.join(' + '))+'</strong><span>'+esc(s.id)+' · '+esc(({S:'Superficie',C:'Canto',T:'Oblicua'})[s.view])+'</span><small>'+esc(s.batch)+' · Seleccionar para un caso</small></button>').join('');
}
$('#sample-select').onchange=e=>chooseSample(e.target.value);
$('#library-search').oninput=renderLibrary;$('#library-view').onchange=renderLibrary;
$('#sample-grid').onclick=e=>{const b=e.target.closest('[data-sample]');if(b)chooseSample(b.dataset.sample)};
$('#pick-case-file').onclick=()=>$('#case-file').click();
$('#case-file').onchange=e=>{
 const file=e.target.files[0];if(!file)return;
 if(!['image/jpeg','image/png','image/webp'].includes(file.type)||file.size>15*1024*1024){$('#case-message').textContent='Selecciona JPG, PNG o WebP de hasta 15 MB.';return;}
 stopExhibition();resetCaseFile();pendingCaseFile=file;casePreviewURL=URL.createObjectURL(file);setPaused(true);
 $('#upload-case-view').hidden=false;$('#case-file-name').textContent=file.name;$('#sample-reference').textContent='Archivo para este caso · no se añade a la exhibición';
 showLive({kind:'carga',pieza:file.name,vista:({S:'superficie',C:'canto',T:'oblicua'})[$('#case-view').value],image_url:casePreviewURL,fuente:'archivo'});
 $('#case-message').textContent='Archivo preparado. Al evaluar se conservarán la captura y el resultado en el historial, fuera del dataset.';
 $('#evaluate-case').disabled=false;$('#evaluate-case').textContent='Evaluar caso y guardar';
};
$('#case-view').onchange=()=>{if(pendingCaseFile)showLive({kind:'carga',pieza:pendingCaseFile.name,vista:({S:'superficie',C:'canto',T:'oblicua'})[$('#case-view').value],image_url:casePreviewURL,fuente:'archivo'})};
$('#discard-case-file').onclick=()=>chooseSample($('#sample-select').value);
$('#evaluate-case').onclick=()=>run(async()=>{
 if(evaluatingCase)return;
 stopExhibition();setPaused(true);evaluatingCase=true;
 $('#evaluate-case').disabled=true;$('#sample-select').disabled=true;$('#pick-case-file').disabled=true;
 $('#case-message').textContent='Analizando y guardando el caso…';
 const body=new FormData();
 if(pendingCaseFile){body.append('file',pendingCaseFile);body.append('view',$('#case-view').value)}else body.append('sample_id',$('#sample-select').value);
 const p=progress.start('Analizando y guardando el caso…',900);
 try{
   const result=await api('/api/evaluate',{method:'POST',body});
   progress.done(p);
   showLive(result);
   if(!feed.some(e=>e.id===result.id))remember(result);
   renderFeed();await refreshStats();
   $('#case-message').textContent='Caso '+result.pieza+' guardado en la base de datos. Puedes abrirlo desde Trazabilidad.';
   $('#inspection-state-title').textContent='Evaluación guardada';
   $('#inspection-state-copy').textContent='La captura y los indicios están conservados. El resultado requiere revisión de calidad.';
   $('#evaluate-case').textContent='Evaluar de nuevo y guardar';
 }catch(error){progress.done(p);$('#case-message').textContent=error.message;throw error}
 finally{evaluatingCase=false;$('#evaluate-case').disabled=false;$('#sample-select').disabled=false;$('#pick-case-file').disabled=false;}
});
window.addEventListener('pagehide',()=>{stopExhibition();disposeCasePreview()});
let installPrompt;
window.addEventListener('beforeinstallprompt',event=>{event.preventDefault();installPrompt=event;$('#install-app').hidden=false});
$('#install-app').onclick=async()=>{if(installPrompt){await installPrompt.prompt();installPrompt=null;$('#install-app').hidden=true}};
if('serviceWorker' in navigator)navigator.serviceWorker.register('/sw.js').catch(()=>{});

// ------------------------------------------------------------------ indicadores
let kpiHours=24, kpiTimer=null;
const fmtPct=(v,d=1)=>v==null?'—':(100*v).toFixed(d).replace('.',',')+' %';
const fmtNum=(v,d=0)=>v==null?'—':Number(v).toLocaleString('es',{maximumFractionDigits:d,minimumFractionDigits:d});
function kpiTile(label,value,sub,status){
  const st=status?'<span class="kpi-status '+status[0]+'">'+status[1]+'</span>':'';
  return '<div class="kpi-tile"><span class="kpi-label">'+esc(label)+'</span><b>'+value+'</b><span class="kpi-sub-line">'+sub+'</span>'+st+'</div>';
}
async function loadKpis(){
  const d=await api('/api/kpis?horas='+kpiHours);
  const v=d.validacion,ms=d.inferencia_ms;
  // Umbral de reentrenamiento del plan MLOps: más de 5 % de veredictos corregidos por Calidad.
  const corrStatus=v.tasa_correccion==null?null:v.tasa_correccion>0.05?['warn','! Sobre 5 %: revisar reentrenamiento']:['good','✓ Dentro del umbral de 5 %'];
  $('#kpi-tiles').innerHTML=[
    kpiTile('Piezas inspeccionadas',fmtNum(d.piezas),fmtNum(d.ultima_hora)+' en la última hora'),
    kpiTile('Tasa de defecto',fmtPct(d.tasa_defecto),fmtNum(d.defecto)+' con defecto · '+fmtNum(d.ok)+' OK'),
    kpiTile('Corregidas por Calidad',fmtPct(v.tasa_correccion),v.validadas?fmtNum(v.corregidas)+' de '+fmtNum(v.validadas)+' validadas · '+v.falsas_alarmas+' falsas alarmas, '+v.omisiones+' omisiones':'Sin validaciones de Calidad en la ventana',corrStatus),
    kpiTile('Cobertura de validación',fmtPct(v.cobertura),'Piezas evaluadas con medición de Calidad'),
    kpiTile('Tiempo de inferencia',ms.mediana==null?'—':fmtNum(ms.mediana)+' ms','Mediana · p95 '+(ms.p95==null?'—':fmtNum(ms.p95)+' ms')),
    kpiTile('Confianza media',fmtPct(d.confianza_media,0),'Margen respecto al umbral, sin calibrar'),
  ].join('');
  $('#kpi-leg-rev').hidden=!d.revisar;
  $('#kpi-scale').textContent=d.serie.escala==='hora'?'hora':'día';
  renderKpiChart(d.serie);
  const views=Object.entries(d.por_vista);
  const maxV=Math.max(1,...views.map(([,x])=>x.total));
  $('#kpi-views').innerHTML=views.length?views.map(([name,x])=>'<div class="kpi-vrow"><span class="kpi-vname">'+esc(viewName(name))+'</span><div class="kpi-vbar" aria-hidden="true"><i class="ok" style="width:'+(100*(x.total-x.defecto)/maxV)+'%"></i><i class="bad" style="width:'+(100*x.defecto/maxV)+'%"></i></div><span class="kpi-vval">'+fmtNum(x.total)+' · '+fmtPct(x.total?x.defecto/x.total:null,0)+' defecto</span></div>').join(''):'<p class="muted">Sin evaluaciones en la ventana.</p>';
  const srcName={api:'API /predict',dataset:'Dataset',archivo:'Archivo subido'};
  $('#kpi-sources').innerHTML=Object.entries(d.por_fuente).map(([k,n])=>'<span class="chip">'+esc(srcName[k]||k)+' <b>'+fmtNum(n)+'</b></span>').join('')||'<span class="muted">—</span>';
  renderKpiModel(d.modelo);
  clearTimeout(kpiTimer);
  kpiTimer=setTimeout(()=>{if(activeView==='kpi')run(loadKpis)},30000);
}
function renderKpiChart(serie){
  const pts=serie.puntos,el=$('#kpi-chart');
  const label=t=>serie.escala==='hora'?new Date(t+':00Z').toLocaleTimeString('es',{hour:'2-digit',minute:'2-digit'}):new Date(t+'T12:00:00Z').toLocaleDateString('es',{day:'2-digit',month:'short'});
  $('#kpi-table-rows').innerHTML=pts.map(p=>'<tr><td>'+esc(label(p.t))+'</td><td>'+p.OK+'</td><td>'+p.DEFECTO+'</td><td>'+(p.REVISAR||0)+'</td><td>'+(p.OK+p.DEFECTO+(p.REVISAR||0))+'</td></tr>').join('');
  if(!pts.length){el.innerHTML='<p class="kpi-empty">Sin evaluaciones en esta ventana. Evalúa un caso o envía imágenes a /predict.</p>';return}
  const tot=p=>p.OK+p.DEFECTO+(p.REVISAR||0),max=Math.max(...pts.map(tot));
  const step=max<=5?1:Math.ceil(max/4);const top=Math.ceil(max/step)*step;
  const grid=[];for(let g=0;g<=top;g+=step)grid.push('<div class="kpi-gl" style="bottom:'+(100*g/top)+'%"><span>'+g+'</span></div>');
  const every=Math.ceil(pts.length/8);
  el.innerHTML='<div class="kpi-plot">'+grid.join('')+'<div class="kpi-bars">'+pts.map((p,i)=>{
    const h=k=>(100*(p[k]||0)/top)+'%';
    return '<button class="kpi-bar" data-i="'+i+'" aria-label="'+esc(label(p.t)+': '+p.OK+' OK, '+p.DEFECTO+' con defecto')+'"><span class="stack"><i class="rev" style="height:'+h('REVISAR')+'"></i><i class="bad" style="height:'+h('DEFECTO')+'"></i><i class="ok" style="height:'+h('OK')+'"></i></span><small>'+(i%every===0?esc(label(p.t)):'')+'</small></button>';
  }).join('')+'</div></div>';
  const tip=$('#kpi-tip');
  const showTip=b=>{const p=pts[+b.dataset.i];tip.innerHTML='<strong>'+esc(label(p.t))+'</strong><span>✓ OK '+p.OK+'</span><span>× Defecto '+p.DEFECTO+'</span>'+(p.REVISAR?'<span>! Revisar '+p.REVISAR+'</span>':'')+'<span>Total '+tot(p)+'</span>';tip.hidden=false;
    const r=b.getBoundingClientRect(),c=el.getBoundingClientRect();tip.style.left=Math.min(c.width-150,Math.max(0,r.left-c.left+r.width/2-70))+'px';tip.style.top=(r.top-c.top-8)+'px'};
  el.onmouseover=e=>{const b=e.target.closest('.kpi-bar');if(b)showTip(b)};el.onfocusin=e=>{const b=e.target.closest('.kpi-bar');if(b)showTip(b)};
  el.onmouseleave=()=>tip.hidden=true;el.onfocusout=()=>tip.hidden=true;
}
function renderKpiModel(m){
  if(!m){$('#kpi-model').innerHTML='<h2>Modelo en servicio</h2><p class="muted">No hay modelo configurado.</p>';return}
  const s=m.superficie.prueba,c=m.canto.prueba;
  $('#kpi-model').innerHTML='<div class="kpi-panel-head"><h2>Modelo en servicio · v'+esc(m.version)+'</h2><span class="kpi-meta">Entrenado '+esc(fmtTs(m.creado))+' · '+fmtNum(m.dataset.images)+' imágenes '+(m.dataset.synthetic?'sintéticas':'')+' ('+esc(m.dataset.name)+')</span></div>'+
  '<div class="kpi-model-grid"><div class="kpi-scroll"><table><caption>Prueba con familias reservadas</caption><thead><tr><th>Indicador</th><th>Superficie</th><th>Canto</th><th>Meta del piloto</th></tr></thead><tbody>'+
  '<tr><td>Detección (sensibilidad)</td><td>'+fmtPct(s.sensitivity,0)+'</td><td>'+fmtPct(c.sensitivity,0)+'</td><td>≥ 90 %</td></tr>'+
  '<tr><td>Falsas alarmas</td><td>'+fmtPct(s.false_alarm_rate,0)+'</td><td>'+fmtPct(c.false_alarm_rate,0)+'</td><td>≤ 2 %</td></tr>'+
  '<tr><td>Localización (IoU ≥ 0,1)</td><td>'+fmtPct(s.loc_hit_iou10,0)+'</td><td>'+fmtPct(c.loc_hit_iou10,0)+'</td><td>—</td></tr>'+
  '<tr><td>Imágenes de prueba</td><td>'+s.images+'</td><td>'+c.images+'</td><td>—</td></tr></tbody></table></div>'+
  '<ul class="kpi-notes"><li>Superficie: parches 64×64 con filtros morfológicos y de textura, clasificador '+esc(m.superficie.detector.toUpperCase())+'; umbral de imagen '+fmtNum(m.superficie.umbral_imagen,2)+', de caja '+fmtNum(m.superficie.umbral_caja,2)+'.</li>'+
  '<li>Canto: medición geométrica del perfil ('+esc(m.canto.metodo)+'), flecha del arco y relieve local contra umbral.</li>'+
  '<li>Vista S/C: '+fmtNum(m.vista.images)+' imágenes, '+m.vista.lofo_errors+' errores dejando fuera cada familia.</li>'+
  '<li>Pocas imágenes de prueba y datos sintéticos: los valores son una referencia, no el desempeño en planta.</li></ul></div>';
}
$('#kpi-range').addEventListener('click',e=>{const b=e.target.closest('button[data-h]');if(!b)return;kpiHours=+b.dataset.h;
  document.querySelectorAll('#kpi-range button').forEach(x=>x.setAttribute('aria-pressed',String(x===b)));run(loadKpis)});
$('#refresh-kpi').onclick=()=>run(loadKpis);
