"""
Prototipo de UI del Equipo Lupa (IMACASA, inspeccion visual de machetes).

- Login con usuario y contrasena (hash PBKDF2, sesion firmada en cookie HttpOnly).
- Vista en tiempo real por Server-Sent Events: imagen entrante, estacion, veredicto,
  tipo de defecto y confianza. Tres estaciones (PC08 implementada; PC10 y PC12 simuladas).
- Historial filtrable por estacion, fecha, defecto y veredicto, con exportacion CSV.
- Registro manual de resultados de instrumento (lo que la camara no resuelve).

Los datos son simulados: todavia no hay fotos etiquetadas ni modelo entrenado.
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
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import (FileResponse, HTMLResponse, JSONResponse, RedirectResponse,
                               Response, StreamingResponse)
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from catalog import DEFECTS, STATION_DEFECTS, STATIONS, stations_of
from render import render

BASE = Path(__file__).parent
DB_PATH = os.environ.get("DB_PATH", str(BASE / "data" / "inspecciones.db"))
SESSION_SECRET = os.environ.get("SESSION_SECRET") or secrets.token_hex(32)
SIM_SPEED = float(os.environ.get("SIM_SPEED", "1.0"))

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
    d = {k: v for k, v in row.items() if k != "svg"}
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
    conn.executescript(SCHEMA)
    seed_history(conn)
    task = asyncio.create_task(simulator(conn))
    _app.state.conn = conn
    yield
    task.cancel()
    conn.close()


app = FastAPI(title="Lupa - Inspeccion IMACASA", lifespan=lifespan, docs_url=None, redoc_url=None)
app.add_middleware(SessionMiddleware, secret_key=SESSION_SECRET, session_cookie="lupa_sesion",
                   max_age=8 * 3600, same_site="strict", https_only=os.environ.get("COOKIE_SECURE") == "1")
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")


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
    where, args = [], []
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


COLS = "id,ts,estacion,pieza,veredicto,defecto,confianza,vista,medida_mm,fuente,usuario"


@app.get("/api/history")
def history(request: Request, estacion: str = "", defecto: str = "", veredicto: str = "",
            desde: str = "", hasta: str = "", limit: int = 50, offset: int = 0):
    current_user(request)
    w, a = _filters(estacion, defecto, veredicto, desde, hasta)
    conn = request.app.state.conn
    total = conn.execute(f"SELECT COUNT(*) FROM inspecciones{w}", a).fetchone()[0]
    rows = conn.execute(f"SELECT {COLS}, svg IS NOT NULL AS tiene_img FROM inspecciones{w} ORDER BY ts DESC LIMIT ? OFFSET ?",
                        a + [min(limit, 500), offset]).fetchall()
    return {"total": total, "items": [public(dict(r)) for r in rows]}


@app.get("/api/history.csv")
def history_csv(request: Request, estacion: str = "", defecto: str = "", veredicto: str = "",
                desde: str = "", hasta: str = ""):
    current_user(request)
    w, a = _filters(estacion, defecto, veredicto, desde, hasta)
    rows = request.app.state.conn.execute(f"SELECT {COLS} FROM inspecciones{w} ORDER BY ts DESC", a).fetchall()
    buf = io.StringIO()
    wr = csv.writer(buf)
    wr.writerow(COLS.split(","))
    wr.writerows([tuple(r) for r in rows])
    return Response(buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=historial_inspecciones.csv"})


@app.get("/api/stats")
def stats(request: Request, horas: int = 24):
    current_user(request)
    since = (datetime.now(timezone.utc) - timedelta(hours=horas)).isoformat(timespec="seconds")
    conn = request.app.state.conn
    out = {}
    for s in STATIONS:
        rows = conn.execute("SELECT veredicto, COUNT(*) n FROM inspecciones WHERE estacion=? AND ts>=? GROUP BY veredicto",
                            (s, since)).fetchall()
        counts = {r["veredicto"]: r["n"] for r in rows}
        top = conn.execute("SELECT defecto, COUNT(*) n FROM inspecciones WHERE estacion=? AND ts>=? AND veredicto='DEFECTO'"
                           " GROUP BY defecto ORDER BY n DESC LIMIT 3", (s, since)).fetchall()
        out[s] = {"conteo": counts, "top": [{"defecto": r["defecto"], "nombre": DEFECTS[r["defecto"]][0], "n": r["n"]} for r in top]}
    return out


@app.get("/api/image/{iid}")
def image(request: Request, iid: int):
    current_user(request)
    row = request.app.state.conn.execute("SELECT svg FROM inspecciones WHERE id=?", (iid,)).fetchone()
    if not row or not row["svg"]:
        raise HTTPException(404, "Sin imagen")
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
    ev["id"] = insert(request.app.state.conn, ev)
    await broadcast(public(ev))
    return JSONResponse(public(ev), status_code=201)
