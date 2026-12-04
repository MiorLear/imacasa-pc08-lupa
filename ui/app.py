"""
Prototipo de UI del Equipo Lupa (IMACASA, inspeccion visual de machetes).

- Login con usuario y contrasena (hash PBKDF2, sesion firmada en cookie HttpOnly).
- Vista en tiempo real por Server-Sent Events: imagen entrante, estacion, veredicto,
  tipo de defecto y confianza. Tres estaciones (PC08 implementada; PC10 y PC12 simuladas).
- Historial filtrable por estacion, fecha, defecto y veredicto, con exportacion CSV.
- Registro manual de resultados de instrumento (lo que la camara no resuelve).

Dataset sintético; clasificación experimental opcional y regiones por filtros.
"""
from __future__ import annotations

import asyncio
import csv
import hashlib
import hmac
import io
import json
import os
import random
import secrets
import sqlite3
import time
import base64
import uuid
from contextlib import asynccontextmanager, closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import FastAPI, Form, HTTPException, Request, UploadFile, File
from starlette.concurrency import run_in_threadpool
from PIL import Image, ImageDraw
from pc08_runtime import SampleCatalog, prepare_image, analyze_image, MAX_BYTES
from pc08_ml import ModelBundle, attach_prediction
from modeb.infer import Predictor
from modeb.explain import explain
from collections import OrderedDict
import numpy as np
from fastapi.responses import (FileResponse, JSONResponse, RedirectResponse,
                               Response, StreamingResponse)
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from catalog import DEFECTS, STATION_DEFECTS, STATIONS, stations_of
from render import render

BASE = Path(__file__).parent
DB_PATH = os.environ.get("DB_PATH", str(BASE / "data" / "inspecciones.db"))
SESSION_SECRET = os.environ.get("SESSION_SECRET") or secrets.token_hex(32)
SIM_SPEED = float(os.environ.get("SIM_SPEED", "1.0"))
VERSION = "0.4.0"
# Paquete del modo (b). Vacío = sin modelo (solo análisis exploratorio en la UI).
MODEB_DIR = os.environ.get("MODEB_DIR", str(BASE / "models" / "pc08-modeb")).strip()

# --------------------------------------------------------------------- usuarios
# UI_USERS="usuario:clave:rol;..."  roles: operador | calidad | admin
ROLES = {"operador", "calidad", "admin"}


def _hash(password: str, salt: bytes) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200_000)


USERS: dict[str, dict] = {}
for item in filter(None, os.environ.get("UI_USERS", "").split(";")):
    user, pwd, role = (item.split(":") + ["operador"])[:3]
    salt = secrets.token_bytes(16)
    USERS[user.strip()] = {"salt": salt, "hash": _hash(pwd, salt), "rol": role.strip() if role.strip() in ROLES else "operador"}

FAILED: dict[str, list[float]] = {}   # usuario -> intentos fallidos recientes (bloqueo 60 s tras 5)


# --------------------------------------------------------------------- base de datos
def db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


SCHEMA = """
CREATE TABLE IF NOT EXISTS inspecciones (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL,              -- ISO 8601 UTC
  estacion TEXT NOT NULL,        -- PC08 | PC10 | PC12
  pieza TEXT NOT NULL,           -- id de pieza (lote-consecutivo)
  veredicto TEXT NOT NULL,       -- OK | DEFECTO | REVISAR
  defecto TEXT,                  -- codigo del catalogo o NULL
  confianza REAL NOT NULL,
  vista TEXT NOT NULL,           -- camara/vista que produjo el hallazgo
  medida_mm REAL,                -- para defectos geometricos
  fuente TEXT NOT NULL,          -- camara | instrumento
  usuario TEXT,                  -- quien registro (solo instrumento)
  svg TEXT
);
CREATE INDEX IF NOT EXISTS ix_ts ON inspecciones(ts);
CREATE INDEX IF NOT EXISTS ix_est_def ON inspecciones(estacion, defecto);
"""

# probabilidades del simulador (solo demo; la tasa real se medira en el piloto)
P_DEFECT = {"PC08": 0.14, "PC10": 0.10, "PC12": 0.10}
P_REVIEW = 0.06
GEOM_LIMIT_MM = {"TORCIDO": 3.0, "ONDULADO_LOMO": 1.0, "ENCONCHADO": 1.0}   # umbrales ilustrativos


def simulate(station: str, now: datetime, seq: int) -> dict:
    rng = random.Random(f"{station}-{now.timestamp()}-{seq}")
    lote = now.strftime("%y%m%d")
    pieza = f"{station}-{lote}-{seq:05d}"
    r = rng.random()
    defect, measure = None, None
    if r < P_DEFECT[station]:
        verdict = "DEFECTO"
        defect = rng.choice(STATION_DEFECTS[station])
        conf = rng.uniform(0.72, 0.99)
    elif r < P_DEFECT[station] + P_REVIEW:
        verdict = "REVISAR"   # zona gris: lo decide el inspector o el instrumento
        defect = rng.choice(STATION_DEFECTS[station])
        conf = rng.uniform(0.45, 0.70)
    else:
        verdict = "OK"
        conf = rng.uniform(0.90, 0.995)
    view = DEFECTS[defect][1] if defect else rng.choice(
        ["superior-difusa", "superior-rasante", "perfil-contraluz"] if station == "PC08" else ["superior-difusa"])
    if view in ("instrumento", "superior-escala"):
        view = "superior-difusa"
    if defect in GEOM_LIMIT_MM:
        lim = GEOM_LIMIT_MM[defect]
        measure = round(rng.uniform(lim * 1.1, lim * 3) if verdict == "DEFECTO" else rng.uniform(lim * 0.8, lim * 1.1), 1)
    label = DEFECTS[defect][0] if defect else ""
    svg = render(station, view, defect, label, conf, measure, seed=hash(pieza))
    return {"ts": now.isoformat(timespec="seconds"), "estacion": station, "pieza": pieza, "veredicto": verdict,
            "defecto": defect, "confianza": round(conf, 3), "vista": view, "medida_mm": measure,
            "fuente": "camara", "usuario": None, "svg": svg}


def insert(conn: sqlite3.Connection, ev: dict) -> int:
    cur = conn.execute(
        "INSERT INTO inspecciones(ts,estacion,pieza,veredicto,defecto,confianza,vista,medida_mm,fuente,usuario,svg)"
        " VALUES(:ts,:estacion,:pieza,:veredicto,:defecto,:confianza,:vista,:medida_mm,:fuente,:usuario,:svg)", ev)
    extras={k:ev[k] for k in ['kind','sample_id','image_blob','image_mime','analysis_json','image_sha256'] if k in ev}
    if 'kind' not in extras and ev.get('fuente')=='instrumento':extras['kind']='validacion'
    if extras:
        conn.execute('UPDATE inspecciones SET '+','.join(k+'=?' for k in extras)+' WHERE id=?',list(extras.values())+[cur.lastrowid])
    conn.commit()
    return cur.lastrowid


def seed_history(conn: sqlite3.Connection) -> None:
    if conn.execute("SELECT COUNT(*) FROM inspecciones").fetchone()[0]:
        return
    now = datetime.now(timezone.utc)
    seq = {s: 0 for s in STATIONS}
    t = now - timedelta(days=7)
    while t < now:
        for s in STATIONS:
            seq[s] += 1
            ev = simulate(s, t + timedelta(seconds=random.randint(0, 50)), seq[s])
            ev["svg"] = None if ev["veredicto"] == "OK" else ev["svg"]
            insert(conn, ev)
        t += timedelta(minutes=random.randint(18, 40))


# --------------------------------------------------------------------- tiempo real
subscribers: set[asyncio.Queue] = set()


def public(row: dict) -> dict:
    d = {k: v for k, v in row.items() if k not in ("svg","image_blob","analysis_json")}
    if row.get('analysis_json'):
        d['analysis']=json.loads(row['analysis_json'])
    if row.get('kind')=='evaluacion' and d.get('analysis',{}).get('method')!='pc08-modeb':d['confianza']=None
    has_image=bool(row['tiene_img']) if 'tiene_img' in row else bool(row.get('svg') or row.get('image_blob'))
    d['tiene_img']=int(has_image)
    if d.get('id') and has_image:d['image_url']='/api/image/'+str(d['id'])
    if d.get("defecto"):
        d["defecto_nombre"] = DEFECTS[d["defecto"]][0]
    d["estacion_nombre"] = STATIONS[d["estacion"]]["nombre"]
    return d


async def broadcast(ev: dict) -> None:
    for q in list(subscribers):
        if q.qsize() < 100:
            q.put_nowait(ev)


async def simulator(conn: sqlite3.Connection) -> None:
    seq = {s: 1000 for s in STATIONS}
    period = {"PC08": 3.0, "PC10": 4.5, "PC12": 5.0}
    next_at = {s: time.monotonic() + i for i, s in enumerate(STATIONS)}
    while True:
        await asyncio.sleep(0.25)
        for s in STATIONS:
            if time.monotonic() >= next_at[s]:
                seq[s] += 1
                ev = simulate(s, datetime.now(timezone.utc), seq[s])
                ev["id"] = insert(conn, ev)
                await broadcast(public(ev))
                next_at[s] = time.monotonic() + period[s] / SIM_SPEED * random.uniform(0.7, 1.3)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = db()
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(SCHEMA)
    columns={r[1] for r in conn.execute('PRAGMA table_info(inspecciones)')}
    for name,definition in {'kind':"TEXT NOT NULL DEFAULT 'simulacion'",'sample_id':'TEXT','image_blob':'BLOB','image_mime':'TEXT','analysis_json':'TEXT','image_sha256':'TEXT'}.items():
        if name not in columns:conn.execute('ALTER TABLE inspecciones ADD COLUMN '+name+' '+definition)
    conn.commit()
    _app.state.samples=SampleCatalog(os.environ.get('DATASET_DIR',str(BASE/'data'/'dataset')))
    model_dir=os.environ.get('MODEL_DIR','').strip()
    _app.state.models=ModelBundle(model_dir) if model_dir else None
    _app.state.predictor=Predictor(MODEB_DIR) if MODEB_DIR else None
    task=None
    if os.environ.get('ENABLE_LEGACY_SIMULATOR')=='1':
        seed_history(conn)
        task=asyncio.create_task(simulator(conn))
    _app.state.conn = conn
    yield
    if task:
        task.cancel()
        try:await task
        except asyncio.CancelledError:pass
    conn.close()


app = FastAPI(title="Sistema de control de calidad", lifespan=lifespan, docs_url=None, redoc_url=None)
app.add_middleware(SessionMiddleware, secret_key=SESSION_SECRET, session_cookie="lupa_sesion",
                   max_age=8 * 3600, same_site="strict", https_only=os.environ.get("COOKIE_SECURE") == "1")
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")


@app.get('/manifest.webmanifest')
def webmanifest():
    return FileResponse(BASE/'static'/'manifest.webmanifest',media_type='application/manifest+json')


@app.get('/sw.js')
def service_worker():
    return FileResponse(BASE/'static'/'sw.js',media_type='application/javascript',headers={'Cache-Control':'no-cache','Service-Worker-Allowed':'/'})


@app.get('/health')
def health():
    return {'status':'ok'}


def bearer_actor(request):
    """Autenticación del API: HTTP Basic (API_USER:API_TOKEN, `curl -u`) o Bearer API_TOKEN."""
    scheme,_,value=request.headers.get('authorization','').partition(' ')
    expected=os.environ.get('API_TOKEN','')
    user=os.environ.get('API_USER','lupa')
    ok=False
    if expected and scheme.lower()=='bearer':
        ok=hmac.compare_digest(value.strip().encode(),expected.encode())
    elif expected and scheme.lower()=='basic':
        try:given_user,_,given=base64.b64decode(value.strip(),validate=True).decode('utf-8').partition(':')
        except (ValueError,UnicodeDecodeError):given_user,given='',''
        # Se comparan ambos campos siempre, en tiempo constante.
        ok=hmac.compare_digest(given_user.encode(),user.encode()) & hmac.compare_digest(given.encode(),expected.encode())
    if not ok:
        raise HTTPException(401,'Credenciales requeridas',headers={'WWW-Authenticate':'Basic realm="lupa-pc08", charset="UTF-8"'})
    return {'usuario':'servicio','rol':'servicio'}


def api_actor(request):
    if request.headers.get('authorization'):return bearer_actor(request)
    return current_user(request)


@app.get('/info')
def service_info(request: Request):
    bearer_actor(request)
    pred=app.state.predictor
    man=pred.manifest if pred else None
    return {'equipo':os.environ.get('EQUIPO','Lupa'),'estacion':'PC08 Enderezado','version':VERSION,
            'modo':'b' if pred else 'a','mode':'b' if pred else 'a',
            'modelo':{'nombre':'pc08-modeb','version':man['version'],
                      'superficie':'parches 64x64 + gradient boosting + cabeza de imagen ('+man['surface']['run']+')',
                      'canto':'medición de perfil: flecha del arco y relieve local ('+man['canto']['method']+')',
                      'vista':'reconocimiento automático superficie/canto ('+man['view_version']+')',
                      'datos':{'dataset':man['dataset']['name'],'manifest_sha256':man['dataset']['manifest_sha256'],'sinteticos':True},
                      'artefactos_sha256':man['artifacts'],
                      'prueba_bloqueada':{'superficie':man['surface']['test'],'canto':man['canto']['test']},
                      'confidence':man['confidence']} if pred else None,
            'endpoints':{'predict':'POST /predict (multipart, campo file; opcional view=S|C)','health':'GET /health'},
            'timestamp':datetime.now(timezone.utc).isoformat(timespec='seconds')}


VIEWS={'S':'superficie','C':'canto','T':'oblicua'}


def run_predict(im,view=None):
    """Imagen PIL ya orientada -> contrato de /predict (incluye inference_ms)."""
    t0=time.perf_counter()
    out=app.state.predictor.predict(np.asarray(im),view=view)
    out['inference_ms']=round((time.perf_counter()-t0)*1000,1)
    out['model_version']=app.state.predictor.version
    return out


def modeb_analysis(result):
    """Resultado de /predict en el formato de análisis que guarda y dibuja la UI."""
    regions=[{'id':'R'+str(i+1),'kind':'defecto','score':d['score'],
              'bbox_xyxy':[d['bbox'][0],d['bbox'][1],d['bbox'][0]+d['bbox'][2],d['bbox'][1]+d['bbox'][3]]} for i,d in enumerate(result['detections'])]
    n=len(regions)
    message=('Defecto detectado en '+str(n)+(' región' if n==1 else ' regiones')+' · vista '+VIEWS[result['view']]) if result['verdict']=='DEFECTO' else 'Sin defecto detectado · vista '+VIEWS[result['view']]
    return {'method':'pc08-modeb','model_version':result['model_version'],'mode':'b','view':result['view'],
            'regions':regions,'hypotheses':[],'checks':[],'message':message,'trained_model':True,
            'probabilities_calibrated':False,'image_size':result['image_size'],'predict':result}


@app.post('/predict')
async def predict(request: Request,file: UploadFile|None=File(None),view: str=Form('')):
    """Contrato de la Entrega 2: veredicto, confianza, modo y cajas [x, y, w, h] en px de la imagen recibida."""
    bearer_actor(request)
    if not app.state.predictor:raise HTTPException(503,'Modelo no configurado (MODEB_DIR).')
    if file is None:raise HTTPException(422,'Envía la imagen en el campo multipart "file".')
    view=view.strip().upper() or None
    if view not in (None,'S','C'):raise HTTPException(422,'view debe ser S (superficie) o C (canto).')
    raw=await file.read(MAX_BYTES+1)
    try:im,normalized=await run_in_threadpool(prepare_image,raw)
    except ValueError as exc:raise HTTPException(422,str(exc)) from exc
    result=await run_in_threadpool(run_predict,im,view)
    # Trazabilidad: cada veredicto queda en el historial con la versión de modelo.
    ev={'ts':datetime.now(timezone.utc).isoformat(timespec='seconds'),'estacion':'PC08',
        'pieza':'API-'+uuid.uuid4().hex[:10].upper(),'veredicto':result['verdict'],'defecto':None,
        'confianza':result['confidence'],'vista':VIEWS[result['view']],'medida_mm':None,'fuente':'api','usuario':'servicio',
        'svg':None,'kind':'evaluacion','sample_id':None,'image_blob':normalized,'image_mime':'image/jpeg',
        'image_sha256':hashlib.sha256(normalized).hexdigest(),'analysis_json':json.dumps(modeb_analysis(result),ensure_ascii=False)}
    with closing(db()) as conn:ev['id']=insert(conn,ev)
    await broadcast(public(ev))
    return {k:result[k] for k in ('verdict','confidence','mode','detections','image_size','inference_ms')}


@app.get('/api/samples')
def sample_list(request: Request,view: str='',q: str=''):
    api_actor(request)
    items=[s for s in app.state.samples.items if (not view or s['view']==view) and (not q or q.casefold() in (' '.join(s['labels'])+' '+s['id']).casefold())]
    return {'total':len(items),'items':[app.state.samples.public(s) for s in items],
            'label_status':'referencia_tentativa','model_status':'clasificacion_ml_experimental' if app.state.models else 'reglas_exploratorias_sin_modelo_ml'}


@app.get('/api/models/report')
def model_report(request: Request):
    api_actor(request)
    if not app.state.models:raise HTTPException(404,'No hay modelos configurados.')
    return FileResponse(app.state.models.root/'report.html',media_type='text/html',headers={'Cache-Control':'private, no-store'})


@app.get('/api/samples/{sid}/image')
def sample_image(request: Request,sid: str):
    api_actor(request)
    row=app.state.samples.by_id.get(sid)
    if not row:raise HTTPException(404,'Muestra no encontrada')
    mime={'.jpg':'image/jpeg','.jpeg':'image/jpeg','.png':'image/png','.webp':'image/webp'}[Path(row['file']).suffix.lower()]
    return FileResponse(app.state.samples.root/row['file'],media_type=mime,headers={'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff'})


def _cached(store,key,size,make):
    """Caché LRU en memoria; las muestras del dataset no cambian mientras corre el servicio."""
    if key in store:
        store.move_to_end(key);return store[key]
    value=make();store[key]=value
    while len(store)>size:store.popitem(last=False)
    return value


ANALYSIS_CACHE:OrderedDict=OrderedDict()
FILTER_CACHE:OrderedDict=OrderedDict()


def overlay_jpeg(im,regions):
    """Imagen PIL + regiones -> JPEG con las cajas dibujadas (mismo estilo que /api/image?overlay=1)."""
    im=im.convert('RGB').copy();draw=ImageDraw.Draw(im);lw=max(3,im.width//250)
    for r in regions:
        draw.rectangle(r['bbox_xyxy'],outline='#e5482b',width=lw)
        tag=r['id']+(' '+format(r['score'],'.2f') if r.get('score') is not None else '')
        draw.text((r['bbox_xyxy'][0],max(0,r['bbox_xyxy'][1]-6*lw)),tag,fill='#e5482b',font_size=5*lw)
    buf=io.BytesIO();im.save(buf,format='JPEG',quality=88)
    return 'data:image/jpeg;base64,'+base64.b64encode(buf.getvalue()).decode()


def sample_rgb(sid):
    sample=app.state.samples.by_id.get(sid)
    if not sample:raise HTTPException(404,'Muestra no encontrada')
    im,_=prepare_image(app.state.samples.read(sid))
    return sample,im


@app.get('/api/samples/{sid}/analysis')
async def sample_analysis(request: Request,sid: str):
    """Veredicto de una muestra del dataset sin registrarla en el historial (modo exhibición)."""
    api_actor(request)
    if not app.state.predictor:raise HTTPException(503,'Modelo no configurado (MODEB_DIR).')
    def make():
        sample,im=sample_rgb(sid)
        if sample['view'] not in ('S','C'):
            return {'sample_id':sid,'veredicto':None,'confianza':None,'vista':VIEWS.get(sample['view']),
                    'analysis':{'message':'El modelo solo evalúa superficie y canto','regions':[]},'overlay':None,'filtros':False}
        result=run_predict(im,sample['view']);analysis=modeb_analysis(result)
        return {'sample_id':sid,'veredicto':result['verdict'],'confianza':result['confidence'],'vista':VIEWS[sample['view']],
                'analysis':analysis,'overlay':overlay_jpeg(im,analysis['regions']) if analysis['regions'] else None,'filtros':True}
    return await run_in_threadpool(_cached,ANALYSIS_CACHE,sid,256,make)


@app.get('/api/samples/{sid}/filters')
async def sample_filters(request: Request,sid: str):
    api_actor(request)
    if not app.state.predictor:raise HTTPException(503,'Modelo no configurado (MODEB_DIR).')
    def make():
        sample,im=sample_rgb(sid)
        if sample['view'] not in ('S','C'):raise HTTPException(422,'El modelo solo evalúa superficie y canto.')
        return {'vista':VIEWS[sample['view']],'panels':explain(np.asarray(im),sample['view'],app.state.predictor)}
    return await run_in_threadpool(_cached,FILTER_CACHE,('s',sid),24,make)


@app.get('/api/cases/{iid}/filters')
async def case_filters(request: Request,iid: int):
    api_actor(request)
    if not app.state.predictor:raise HTTPException(503,'Modelo no configurado (MODEB_DIR).')
    with closing(db()) as conn:
        row=conn.execute('SELECT image_blob,analysis_json FROM inspecciones WHERE id=?',(iid,)).fetchone()
    if not row or not row['image_blob']:raise HTTPException(404,'Sin imagen')
    view=(json.loads(row['analysis_json'] or '{}')).get('view')
    if view not in ('S','C'):raise HTTPException(422,'Este caso no tiene vista de superficie o canto.')
    def make():
        im=Image.open(io.BytesIO(row['image_blob'])).convert('RGB')
        return {'vista':VIEWS[view],'panels':explain(np.asarray(im),view,app.state.predictor)}
    return await run_in_threadpool(_cached,FILTER_CACHE,('c',iid),24,make)


@app.post('/api/evaluate')
async def evaluate_case(request: Request,sample_id: str=Form(''),view: str=Form('S'),file: UploadFile|None=File(None)):
    actor=api_actor(request)
    if bool(sample_id)==bool(file):raise HTTPException(422,'Selecciona una muestra o sube una imagen, solo una de las dos.')
    if sample_id:
        sample=app.state.samples.by_id.get(sample_id)
        if not sample:raise HTTPException(404,'Muestra no encontrada')
        raw=app.state.samples.read(sample_id);view=sample['view'];source='dataset'
    else:
        raw=await file.read(MAX_BYTES+1);source='archivo'
    if view not in VIEWS:raise HTTPException(422,'Selecciona una vista válida.')
    verdict,confidence='REVISAR',0.
    try:
        im,normalized=await run_in_threadpool(prepare_image,raw)
        if app.state.predictor and view in ('S','C'):
            result=await run_in_threadpool(run_predict,im,view)
            analysis=modeb_analysis(result);verdict,confidence=result['verdict'],result['confidence']
        else:
            analysis=await run_in_threadpool(analyze_image,im,view)
            analysis=await run_in_threadpool(attach_prediction,analysis,im,view,app.state.models)
    except ValueError as exc:raise HTTPException(422,str(exc)) from exc
    analysis['input_sha256']=hashlib.sha256(raw).hexdigest()
    if analysis.get('method')=='pc08-modeb':
        man=app.state.predictor.manifest
        held=set(man['surface']['test_groups'])|set(man['canto']['test_groups'])
        analysis['input_partition']=('test' if sample['split_group'] in held else 'train') if sample_id else 'external'
    elif analysis.get('trained_model'):
        entry=app.state.models.registry['views'][view]
        analysis['ml']['input_partition']='train' if sample_id in entry['train_ids'] else 'test' if sample_id in entry['test_ids'] else 'external'
    ev={'ts':datetime.now(timezone.utc).isoformat(timespec='seconds'),'estacion':'PC08',
        'pieza':'CASO-'+uuid.uuid4().hex[:10].upper(),'veredicto':verdict,'defecto':None,
        'confianza':confidence,'vista':VIEWS[view],'medida_mm':None,
        'fuente':source,'usuario':actor['usuario'],'svg':None,'kind':'evaluacion',
        'sample_id':sample_id or None,'image_blob':normalized,'image_mime':'image/jpeg',
        'image_sha256':hashlib.sha256(normalized).hexdigest(),'analysis_json':json.dumps(analysis,ensure_ascii=False)}
    with closing(db()) as conn:ev['id']=insert(conn,ev)
    event=public(ev)
    await broadcast(event)
    return JSONResponse(event,status_code=201)


@app.get('/api/cases/{iid}')
def case_detail(request: Request,iid: int):
    api_actor(request)
    with closing(db()) as conn:
        row=conn.execute('SELECT '+COLS+', (image_blob IS NOT NULL OR svg IS NOT NULL) AS tiene_img FROM inspecciones WHERE id=? AND kind<>?',(iid,'simulacion')).fetchone()
    if not row:raise HTTPException(404,'Caso no encontrado')
    return public(dict(row))


def current_user(request: Request) -> dict:
    user = request.session.get("user")
    if not user or user not in USERS:
        raise HTTPException(status_code=401, detail="Inicia sesion")
    return {"usuario": user, "rol": USERS[user]["rol"]}


# --------------------------------------------------------------------- paginas
@app.get("/")
def root(request: Request):
    return RedirectResponse("/app" if request.session.get("user") in USERS else "/login", status_code=303)


@app.get("/login")
def login_page():
    return FileResponse(BASE / "static" / "login.html")


@app.post("/login")
def login(request: Request, usuario: str = Form(...), clave: str = Form(...)):
    usuario = usuario.strip()
    recent = [t for t in FAILED.get(usuario, []) if time.time() - t < 60]
    if len(recent) >= 5:
        return RedirectResponse("/login?e=bloqueado", status_code=303)
    u = USERS.get(usuario)
    ok = u is not None and hmac.compare_digest(_hash(clave, u["salt"]), u["hash"])
    if not ok:
        FAILED[usuario] = recent + [time.time()]
        return RedirectResponse("/login?e=1", status_code=303)
    FAILED.pop(usuario, None)
    request.session.clear()
    request.session["user"] = usuario
    return RedirectResponse("/app", status_code=303)


@app.post("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=303)


@app.get("/app")
def app_page(request: Request):
    if request.session.get("user") not in USERS:
        return RedirectResponse("/login", status_code=303)
    return FileResponse(BASE / "static" / "index.html")


# --------------------------------------------------------------------- API
@app.get("/api/me")
def me(request: Request):
    return current_user(request)


@app.get("/api/catalog")
def catalog(request: Request):
    current_user(request)
    return {
        "estaciones": STATIONS,
        "defectos": {k: {"nombre": v[0], "vista": v[1], "salida": v[2], "estaciones": stations_of(k)}
                     for k, v in DEFECTS.items()},
        "por_estacion": STATION_DEFECTS,
    }


@app.get("/api/stream")
async def stream(request: Request):
    current_user(request)
    q: asyncio.Queue = asyncio.Queue()
    subscribers.add(q)

    async def gen():
        try:
            yield "retry: 3000\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    ev = await asyncio.wait_for(q.get(), timeout=15)
                    yield f"event: inspeccion\ndata: {json.dumps(ev)}\n\n"
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
        finally:
            subscribers.discard(q)

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


def _filters(estacion, defecto, veredicto, desde, hasta):
    where, args = ["kind <> 'simulacion'"], []
    if estacion:
        where.append("estacion = ?"); args.append(estacion)
    if defecto:
        where.append("defecto = ?"); args.append(defecto)
    if veredicto:
        where.append("veredicto = ?"); args.append(veredicto)
    if desde:
        where.append("ts >= ?"); args.append(desde)
    if hasta:
        where.append("ts < ?"); args.append(hasta + "T23:59:59" if len(hasta) == 10 else hasta)
    return (" WHERE " + " AND ".join(where)) if where else "", args


COLS = "id,ts,estacion,pieza,veredicto,defecto,confianza,vista,medida_mm,fuente,usuario,kind,sample_id,analysis_json"


@app.get("/api/history")
def history(request: Request, estacion: str = "", defecto: str = "", veredicto: str = "",
            desde: str = "", hasta: str = "", limit: int = 50, offset: int = 0):
    current_user(request)
    w, a = _filters(estacion, defecto, veredicto, desde, hasta)
    # Cada petición tiene su conexión: el simulador escribe en paralelo y la UI
    # consulta varias estaciones a la vez. No compartir cursores entre hilos.
    with closing(db()) as conn:
        total = conn.execute(f"SELECT COUNT(*) FROM inspecciones{w}", a).fetchone()[0]
        rows = conn.execute(f"SELECT {COLS}, (svg IS NOT NULL OR image_blob IS NOT NULL) AS tiene_img FROM inspecciones{w} ORDER BY ts DESC,id DESC LIMIT ? OFFSET ?",
                            a + [max(1, min(limit, 500)), max(0, offset)]).fetchall()
    return {"total": total, "items": [public(dict(r)) for r in rows]}


@app.get("/api/history.csv")
def history_csv(request: Request, estacion: str = "", defecto: str = "", veredicto: str = "",
                desde: str = "", hasta: str = ""):
    current_user(request)
    w, a = _filters(estacion, defecto, veredicto, desde, hasta)
    with closing(db()) as conn:
        rows = conn.execute(f"SELECT {COLS} FROM inspecciones{w} ORDER BY ts DESC", a).fetchall()
    buf = io.StringIO()
    wr = csv.writer(buf)
    wr.writerow(COLS.split(","))
    for r in rows:
        item=dict(r)
        if item.get('kind')=='evaluacion':item['confianza']=None
        wr.writerow([item[k] for k in COLS.split(',')])
    return Response(buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=historial_inspecciones.csv"})


@app.get("/api/stats")
def stats(request: Request, horas: int = 24):
    current_user(request)
    since = (datetime.now(timezone.utc) - timedelta(hours=horas)).isoformat(timespec="seconds")
    out = {}
    with closing(db()) as conn:
        for s in STATIONS:
            rows = conn.execute("SELECT veredicto, COUNT(*) n FROM inspecciones WHERE kind<>'simulacion' AND estacion=? AND ts>=? GROUP BY veredicto",
                                (s, since)).fetchall()
            counts = {r["veredicto"]: r["n"] for r in rows}
            top = conn.execute("SELECT defecto, COUNT(*) n FROM inspecciones WHERE kind<>'simulacion' AND estacion=? AND ts>=? AND veredicto='DEFECTO'"
                               " AND defecto IS NOT NULL GROUP BY defecto ORDER BY n DESC LIMIT 3", (s, since)).fetchall()
            out[s] = {"conteo": counts, "top": [{"defecto": r["defecto"], "nombre": DEFECTS[r["defecto"]][0], "n": r["n"]} for r in top]}
    return out


@app.get('/api/kpis')
def kpis(request: Request, horas: int = 24):
    """Indicadores de la operación en PC08 a partir del historial (horas=0: todo el historial)."""
    current_user(request)
    now = datetime.now(timezone.utc)
    since = (now - timedelta(hours=horas)).isoformat(timespec='seconds') if horas > 0 else ''
    with closing(db()) as conn:
        ev = [dict(r) for r in conn.execute(
            "SELECT ts,pieza,veredicto,confianza,vista,fuente,analysis_json FROM inspecciones"
            " WHERE kind='evaluacion' AND estacion='PC08' AND ts>=? ORDER BY ts", (since,))]
        manual = [dict(r) for r in conn.execute(
            "SELECT ts,pieza,veredicto FROM inspecciones WHERE fuente='instrumento' AND estacion='PC08' AND ts>=? ORDER BY ts", (since,))]
    total = len(ev)
    count = lambda v: sum(1 for e in ev if e['veredicto'] == v)
    ms, conf = [], []
    for e in ev:
        a = json.loads(e['analysis_json'] or '{}')
        if a.get('method') == 'pc08-modeb':
            ms.append(a['predict']['inference_ms']);conf.append(e['confianza'])
    pct = lambda xs, q: round(float(np.percentile(xs, q)), 1) if xs else None
    # Validación: la última medición de Calidad sobre una pieza evaluada por el modelo.
    last_manual = {m['pieza']: m['veredicto'] for m in manual}
    model_by_piece = {e['pieza']: e['veredicto'] for e in ev if e['veredicto'] in ('OK', 'DEFECTO')}
    pairs = [(model_by_piece[p], v) for p, v in last_manual.items() if p in model_by_piece]
    corrected = sum(1 for m, q in pairs if m != q)
    # Serie temporal: por hora hasta 48 h, por día en ventanas mayores.
    hourly = 0 < horas <= 48
    key = (lambda ts: ts[:13] + ':00') if hourly else (lambda ts: ts[:10])
    series = {}
    for e in ev:
        b = series.setdefault(key(e['ts']), {'OK': 0, 'DEFECTO': 0, 'REVISAR': 0})
        b[e['veredicto']] = b.get(e['veredicto'], 0) + 1
    by_view = {}
    for e in ev:
        v = by_view.setdefault(e['vista'], {'total': 0, 'defecto': 0})
        v['total'] += 1;v['defecto'] += e['veredicto'] == 'DEFECTO'
    by_source = {}
    for e in ev:by_source[e['fuente']] = by_source.get(e['fuente'], 0) + 1
    hour_ago = (now - timedelta(hours=1)).isoformat(timespec='seconds')
    man = app.state.predictor.manifest if app.state.predictor else None
    model = None if not man else {
        'version': man['version'], 'creado': man['created'], 'dataset': man['dataset'],
        'superficie': {'detector': man['surface']['detector'], 'umbral_imagen': man['surface']['image_threshold'],
                       'umbral_caja': man['surface']['box_threshold'], 'prueba': man['surface']['test'], 'cv': man['surface']['cv']},
        'canto': {'metodo': man['canto']['method'], 'prueba': man['canto']['test']},
        'vista': man['view'], 'confianza': man['confidence']}
    return {'ventana_horas': horas, 'desde': since or None, 'generado': now.isoformat(timespec='seconds'),
            'piezas': total, 'ok': count('OK'), 'defecto': count('DEFECTO'), 'revisar': count('REVISAR'),
            'tasa_defecto': round(count('DEFECTO') / total, 4) if total else None,
            'ultima_hora': sum(1 for e in ev if e['ts'] >= hour_ago),
            'inferencia_ms': {'mediana': pct(ms, 50), 'p95': pct(ms, 95), 'n': len(ms)},
            'confianza_media': round(sum(conf) / len(conf), 4) if conf else None,
            'validacion': {'validadas': len(pairs), 'corregidas': corrected,
                           'tasa_correccion': round(corrected / len(pairs), 4) if pairs else None,
                           'falsas_alarmas': sum(1 for m, q in pairs if m == 'DEFECTO' and q == 'OK'),
                           'omisiones': sum(1 for m, q in pairs if m == 'OK' and q == 'DEFECTO'),
                           'cobertura': round(len(pairs) / total, 4) if total else None},
            'serie': {'escala': 'hora' if hourly else 'dia', 'puntos': [{'t': k, **v} for k, v in sorted(series.items())]},
            'por_vista': by_view, 'por_fuente': by_source, 'modelo': model}


@app.get("/api/image/{iid}")
def image(request: Request, iid: int, overlay: bool=False):
    api_actor(request)
    with closing(db()) as conn:
        row = conn.execute("SELECT svg,image_blob,image_mime,analysis_json FROM inspecciones WHERE id=?", (iid,)).fetchone()
    if not row or not (row["svg"] or row['image_blob']):
        raise HTTPException(404, "Sin imagen")
    if row['image_blob']:
        if overlay and row['analysis_json']:
            im=Image.open(io.BytesIO(row['image_blob'])).convert('RGB');draw=ImageDraw.Draw(im)
            lw=max(3,im.width//250)
            for r in json.loads(row['analysis_json']).get('regions',[]):
                draw.rectangle(r['bbox_xyxy'],outline='#e5482b',width=lw)
                tag=r['id']+(' '+format(r['score'],'.2f') if r.get('score') is not None else '')
                draw.text((r['bbox_xyxy'][0],max(0,r['bbox_xyxy'][1]-6*lw)),tag,fill='#e5482b',font_size=5*lw)
            buf=io.BytesIO();im.save(buf,format='JPEG',quality=93)
            return Response(buf.getvalue(),media_type='image/jpeg',headers={'Cache-Control':'private, no-store'})
        return Response(row['image_blob'],media_type=row['image_mime'],headers={'Cache-Control':'private, no-store'})
    return Response(row["svg"], media_type="image/svg+xml", headers={"Cache-Control": "private, max-age=86400"})


@app.post("/api/manual")
async def manual(request: Request):
    """Resultado medido con instrumento (galga, calibrador, lupa) para lo que la camara no resuelve
    o para confirmar un REVISAR. Solo calidad/admin."""
    user = current_user(request)
    if user["rol"] not in ("calidad", "admin"):
        raise HTTPException(403, "Solo calidad puede registrar mediciones de instrumento")
    body = await request.json()
    estacion, defecto, veredicto = body.get("estacion"), body.get("defecto") or None, body.get("veredicto")
    if estacion not in STATIONS or veredicto not in ("OK", "DEFECTO"):
        raise HTTPException(422, "Estacion o veredicto invalido")
    if defecto and defecto not in STATION_DEFECTS[estacion]:
        raise HTTPException(422, "Ese defecto no pertenece a la estacion")
    ev = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "estacion": estacion,
          "pieza": str(body.get("pieza") or "manual")[:40], "veredicto": veredicto, "defecto": defecto,
          "confianza": 1.0, "vista": "instrumento", "medida_mm": body.get("medida_mm"),
          "fuente": "instrumento", "usuario": user["usuario"], "svg": None}
    with closing(db()) as conn:
        ev["id"] = insert(conn, ev)
    await broadcast(public(ev))
    return JSONResponse(public(ev), status_code=201)
