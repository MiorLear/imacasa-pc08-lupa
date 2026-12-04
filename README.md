# Equipo Lupa · IMACASA PC08 Enderezado · Entrega 2

Inspección visual asistida por IA para la estación de Enderezado (PC08) de IMACASA. Ingeniería de la IA, Key Instituto Kriete.

- **Sitio del proyecto (destino del QR del reporte ejecutivo):** https://miorlear.github.io/imacasa-pc08-lupa/
  Animación, demo, plan a 6 meses, ruta crítica, actores, riesgos, presupuesto con fuentes y retorno.
- **Reporte detallado, Entrega 2 (versión pública):** [`docs/entrega2/Reporte_Detallado_Lupa_PC08.pdf`](docs/entrega2/Reporte_Detallado_Lupa_PC08.pdf)
- **Reporte ejecutivo, Entrega 2 (para imprimir):** [`docs/entrega2/Reporte_Ejecutivo_Lupa_PC08.pdf`](docs/entrega2/Reporte_Ejecutivo_Lupa_PC08.pdf), 2 páginas tamaño carta con QR al sitio. La versión pública cambia la foto de la visita por una captura de la demo; la original está en el repositorio privado.
- **Prueba de concepto animada:** https://miorlear.github.io/imacasa-pc08-lupa/animacion/
- **Checkpoint 1 (versión pública):** [`docs/reporte/CP1_EquipoLupa_PC08_publico.pdf`](docs/reporte/CP1_EquipoLupa_PC08_publico.pdf)

Integrantes: Adriana María Castillo Ramírez, Juan Pablo Ramírez Cierra, Miguel Orlando Ledezma Arévalo, Marco Vinicio Rosales Mayora.

## Qué hay aquí

| Carpeta | Contenido |
|---|---|
| `ui/` | **Servicio evaluado** (FastAPI + Dockerfile): `GET /health`, `GET /info`, `POST /predict` y el panel web (login, estación en vivo, historial, registro de instrumento) |
| `ui/modeb/` | Código de inferencia del modo (b): segmentación, descriptores por parche, medición del canto, reconocimiento de vista |
| `ui/models/pc08-modeb/` | Paquete de modelos versionado: artefactos, `manifest.json` con sha256, huella del dataset y métricas |
| `samples/` | Imágenes para probar `/predict` (OK, defecto y dos fallas conocidas) |
| `tests/` | Pruebas del contrato de la API (las corre la CI) |
| `.github/workflows/ci.yml` | CI: lint, pruebas y build + prueba de humo de la imagen Docker |
| `tools/pc08_modeb/` | Entrenamiento y evaluación del modo (b) y exportación del paquete de modelos |
| `mock-service/` | Servicio mock del Checkpoint 1 (histórico; ya no se levanta) |
| `docs/index.html` | Sitio del proyecto (GitHub Pages, desde `main:/docs`): todo lo que no cabe en el reporte ejecutivo |
| `docs/entrega2/` | Reporte detallado de la Entrega 2: `reporte_detallado.html` (fuente), el PDF público y sus figuras (`img/`), incluido el QR del sitio |
| `tools/build_entrega2.py`, `tools/entrega2_figs.py` | Generan las figuras (ruta crítica, riesgos, actores, retorno) y el PDF del reporte detallado |
| `docs/animacion/` | Prueba de concepto animada de la cuna de inspección (figura isométrica SVG). Se publica con GitHub Pages |
| `docs/reporte/` | Checkpoint 1: `reporte.html` (fuente del informe) y el PDF público |
| `docs/capturas/` | Capturas de la UI usadas en el reporte |
| `docs/evidencias/` | Salida de `curl` por el túnel (con el token enmascarado) y estado de Docker |
| `tools/build_pdf.py` | Genera el PDF público o el de entrega desde `reporte.html` |

**Qué no está aquí:** el token de la API, las contraseñas de la UI y las fotos de la visita a la planta. Están en el repositorio privado del equipo, `imacasa-pc08-lupa-privado`, junto con el PDF de entrega completo. No hay autorización para publicar las fotos.

## Entrega 2: servicio de inferencia

**Alcance declarado: modo (b), detección y localización.** `/predict` devuelve el
veredicto y las cajas de las regiones defectuosas, sin clase. La clase existe de
forma exploratoria (ver *Hacia el modo (c)*), pero no se expone porque todavía no
la sustentan los datos.

### Probarlo

```bash
cp .env.example .env          # completar API_TOKEN, UI_USERS y SESSION_SECRET
docker compose up -d --build
ngrok http 8000 --url=https://hippo-neat-yearly.ngrok-free.app
```

```bash
curl -i https://hippo-neat-yearly.ngrok-free.app/health                                         # 200
curl -i https://hippo-neat-yearly.ngrok-free.app/info                                           # 401
curl -i -u lupa:<API_TOKEN> https://hippo-neat-yearly.ngrok-free.app/info                       # 200 + JSON
curl -i -u lupa:<API_TOKEN> -F "file=@samples/superficie_golpe.jpg" https://hippo-neat-yearly.ngrok-free.app/predict
```

La autenticación acepta HTTP Basic (`API_USER:API_TOKEN`, usuario por defecto
`lupa`) y también `Authorization: Bearer <API_TOKEN>`. El token está en el PDF de
entrega, no en este repositorio. El mismo servicio sirve el panel en `/login`.

Respuesta de `/predict` (contrato de la Entrega 2):

```json
{"verdict": "DEFECTO", "confidence": 0.75, "mode": "b",
 "detections": [{"bbox": [608, 288, 160, 128], "score": 0.9703},
                {"bbox": [960, 288, 128, 96], "score": 0.9568}],
 "image_size": [1376, 768], "inference_ms": 320.4}
```

- `bbox` es `[x, y, w, h]` en píxeles de la imagen recibida (con la orientación EXIF aplicada).
- `confidence` es el margen respecto al umbral de decisión, reescalado de 0.5 (en el umbral) a 1.0. **No es una probabilidad calibrada.**
- Campo opcional `view=S|C` para forzar la vista. Sin él, el servicio la reconoce solo.

### Pipeline

1. **Preproceso:** valida el archivo (JPG, PNG o WebP, ≤ 15 MB), aplica EXIF, lleva el ancho a 1376 px.
2. **Vista:** un clasificador global (histogramas de orientación del gradiente + regresión logística) decide si la foto es de superficie (S) o de canto (C). Validado por familia: 0 errores en 114 imágenes.
3. **Superficie (S):**
   - Segmenta la hoja sin la espiga.
   - La divide en parches de 64×64 px.
   - Calcula 49 descriptores de filtro por parche (color Lab, black-hat, high-pass, gradiente, coherencia y orientación de la textura). Cada uno va relativo a la mediana de la propia hoja, para no depender del tono del acero.
   - Un gradient boosting puntúa cada parche y una regresión logística sobre la distribución de puntuaciones da el veredicto.
4. **Canto (C):**
   - Mide el borde superior de la hoja.
   - La **flecha** de una parábola ajustada al cuerpo detecta el enconchado (arco).
   - El **relieve local** detecta la ampolla.
   - Los umbrales se fijaron con las familias de entrenamiento.
5. **Postproceso:**
   - Superficie: las regiones conexas de parches calientes (≥ 0.8) se convierten en cajas.
   - Canto: la caja cubre el tramo del arco o del bulto.
   - Las cajas se reescalan a la imagen original.

### Resultados en la prueba bloqueada

La prueba usa familias completas que nunca se vieron en entrenamiento: S = `sg_s12`, `sg_s13`; C = `sg_c10`, `sg_c11`.

| Vista | Imágenes | Sensibilidad | Falsas alarmas | Localización (IoU ≥ 0.3) |
|---|---|---|---|---|
| Superficie | 16 | 0.75 (9/12) | 0.25 (1/4) | 0.67 |
| Canto | 6 | 1.00 (4/4) | 0.00 (0/2) | 1.00 |

Fallas conocidas, incluidas en `samples/`:
- `falla_superficie_reflejo_ok.jpg`: un reflejo dispara una falsa alarma.
- `falla_superficie_golpe_no_detectado.jpg`: un golpe tenue en una hoja oscura no se detecta.

**Límites:**
- Las imágenes son sintéticas (generadas con Gemini a partir de referencias).
- La prueba es pequeña: 22 imágenes.
- Las cajas de referencia son propuestas, no medición.
- El demo ilustra el mecanismo; no es una cifra de desempeño en planta.

### Reproducir el modelo

```bash
python tools/pc08_modeb/experiment_s_agg.py --dataset <dataset> --output <salida_S>
python tools/pc08_modeb/experiment_c.py     --dataset <dataset> --output <salida_C>
python tools/pc08_modeb/export_bundle.py    --dataset <dataset> --s-run <salida_S> --c-run <salida_C> \
       --output ui/models/pc08-modeb --version <x.y.z>
```

El dataset (`pc08_operativo_v2`, 117 imágenes) vive en el repositorio privado.
`manifest.json` del paquete guarda su sha256, así que el modelo queda atado a la
versión exacta de datos con que se entrenó.

## MLOps: qué está implementado y qué queda como plan

| Práctica | Estado | Dónde |
|---|---|---|
| CI en cada push: lint (ruff), pruebas del contrato, build de la imagen y prueba de humo con `curl` | **Implementado** | `.github/workflows/ci.yml`, `tests/` |
| Versionado de modelo: paquete con versión semántica, sha256 de cada artefacto, sha256 del manifiesto del dataset, métricas de la prueba bloqueada | **Implementado (mínimo)** | `ui/models/pc08-modeb/manifest.json`, `GET /info` |
| Trazabilidad por veredicto: cada llamada a `/predict` se guarda con imagen, sha256 y versión de modelo | **Implementado** | historial SQLite, `GET /api/history` |
| Partición por familia (pieza física), prueba bloqueada antes de entrenar | **Implementado** | `tools/pc08_modeb/` |
| Versionado de datos con DVC (remoto en almacenamiento de IMACASA) | Plan | ver abajo |
| Registro de modelos MLflow (champion/challenger, alias `production`) | Plan | ver abajo |
| Despliegue sin caída | Plan | ver abajo |
| Reentrenamiento y monitoreo | Plan (estudio) | `docs/entrega2/reporte_detallado.md` §6.3 |

**Datos con DVC (plan).**
- `datasets/` pasa a estar bajo DVC, con un remoto en un servidor o bucket de IMACASA.
- Cada lote etiquetado por QA es un commit de `dvc.lock`.
- El `manifest_sha256` que ya guarda el paquete se reemplaza por el hash de DVC.

**Modelos con MLflow (plan).**
- `export_bundle.py` registra cada paquete como versión de modelo, con sus métricas y el hash de datos.
- El servicio carga el alias `production` en lugar de una carpeta fija.

**Despliegue sin caída (plan).**
1. La CI publica la imagen con la etiqueta del commit.
2. En el nodo de la estación se levanta el contenedor nuevo junto al actual.
3. Si su `healthcheck` y la prueba de humo pasan, el proxy cambia el tráfico.
4. El contenedor anterior queda detenido para un rollback inmediato (`docker compose` con dos servicios azul/verde, o Watchtower con verificación).

**Reentrenamiento (estudio).**
- **Disparadores:** calendario mensual, o 50 piezas confirmadas por defecto, o deriva en las entradas o en la confianza.
- **Etiquetado:** QA confirma el veredicto (humano en el bucle). La partición es por pieza física, con un conjunto de prueba congelado.
- **Compuerta champion/challenger:** el nuevo modelo entra solo si no baja la sensibilidad y mantiene las falsas alarmas bajo el límite. Hay rollback.
- **Monitoreo:** tasa de defecto, confianza por pieza y piezas enviadas a revisión.

### Hacia el modo (c)

La vista de canto ya distingue la clase: el arco es enconchado y el bulto es
ampolla (clase correcta en 6 de 6). En superficie, una cabeza de clase sobre
los parches acierta 0.75 en las regiones de prueba. Para exponer `label` hacen
falta más imágenes por clase (ver la estimación de datos en el reporte).

## Levantar el servicio y la UI

### Sistema de control de calidad: web y PWA

Un solo sitio reúne estación PC08, biblioteca, evaluación puntual e historial.
La PWA usa el mismo frontend y la misma API que el panel; los cálculos corren
localmente en FastAPI. No se ha desplegado una copia en Vercel. En la propuesta
de producción, la estación envía cada captura por evento al mismo endpoint de
evaluación; gerencia consulta los casos guardados ocasionalmente, sin tener que
mantener un navegador supervisando la estación.

- Exhibición: imágenes sintéticas del catálogo, una cada ocho segundos; sin POST
  ni creación de registros. Puede pausarse o elegirse una muestra.
- Evaluación: una muestra del catálogo o un JPG/PNG/WebP de hasta 15 MB. Un archivo
  subido se conserva con el caso en SQLite, pero nunca se incorpora a la rotación.
- Historial: conserva captura, método, medidas exploratorias, ocho estados y
  regiones candidatas. Se puede reabrir el caso y exportar CSV.
- Calidad/admin puede registrar una confirmación con instrumento. Operación puede
  evaluar y consultar, pero no registrar una confirmación de calidad.
- PC10/PC12 permanecen como integración futura. La simulación de planta queda pendiente.

**Estado del análisis:** reglas exploratorias de textura/color con ventana interior
manual para la pose horizontal de referencia. Sin `MODEL_DIR` no se carga ML; el entrenamiento experimental descrito abajo añade clasificación, sin
probabilidades calibradas. No se usa la etiqueta del dataset como predicción.
Con los modelos configurados, superficie/canto añaden puntuaciones por clase;
torsión queda no evaluable. No se emite un OK automático por ausencia de señal.
Las anotaciones propuestas de los lotes se conservan como referencia sin usarlas
como ground truth ni como salidas del servicio.

Para desarrollar en PowerShell, desde la raíz:

```powershell
python -m venv .venv
./.venv/Scripts/python.exe -m pip install -r ui/requirements.txt
$env:UI_USERS = '<usuario>:<clave>:calidad'
$env:DATASET_DIR = '<carpeta-privada-del-catalogo-con-manifest.json>'
$env:DB_PATH = '<carpeta-privada>/inspecciones.db'
$env:API_TOKEN = '<token-para-clientes-del-servicio>'
./.venv/Scripts/python.exe -m uvicorn app:app --app-dir ui --host 127.0.0.1 --port 8098
```

Abre `http://127.0.0.1:8098`. Los originales de planta/dataset siguen fuera de
`ui/static/`. La migración de SQLite conserva los registros antiguos del simulador,
pero los excluye de los indicadores e historial operativo. El simulador no se inicia
por defecto. Fuentes y recursos visuales se sirven localmente.

La app incluye manifest, iconos y service worker con pantalla sin conexión. No
cachea la sesión, API, capturas privadas o archivos subidos. El historial y los
análisis necesitan conexión al servidor. Instalar depende del navegador; fuera de
localhost se necesita HTTPS. [Requisitos PWA de MDN](https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Guides/Making_PWAs_installable).

Endpoints adicionales en este mismo servidor:

| Endpoint | Acceso | Función |
|---|---|---|
| `GET /health` | Público | Estado y cantidad de muestras |
| `GET /info` | Bearer | Versión y método conectado |
| `GET /api/samples` | Sesión o Bearer | Catálogo, etiquetas de referencia y URLs |
| `GET /api/samples/{id}/image` | Sesión o Bearer | Imagen original de prueba |
| `POST /api/evaluate` | Sesión o Bearer | Multipart: `sample_id` o `file` + `view` S/C/T |
| `GET /api/cases/{id}` | Sesión o Bearer | Caso guardado y análisis |
| `GET /api/models/report` | Sesión o Bearer | Comparación y límites del entrenamiento configurado |
| `GET /api/image/{id}?overlay=1` | Sesión o Bearer | Captura del caso con regiones candidatas |
| `GET /api/history`, `/api/history.csv`, `/api/stats` | Sesión | Consulta y exportación |

`sample_id` y `file` son excluyentes. La respuesta de evaluación incluye método,
probabilidades `null`, cobertura parcial y regiones en coordenadas de la imagen
normalizada por EXIF. `ui/pc08_runtime.py:analyze_image` conserva los filtros y
`ui/pc08_ml.py:attach_prediction` añade clasificación con ocho comprobaciones.
Las cajas de los filtros no son localizaciones aprendidas por el clasificador.
El mock original de checkpoint conserva sus propios `/health` y `/info`.

### Primer entrenamiento reproducible

Se comparan regresión logística y bosque aleatorio multietiqueta con dos entradas:
estadísticas de color Lab en una cuadrícula 3×8, y las mismas estadísticas más
black-hat a tres escalas, paso alto, gradiente y Laplaciano. La ruta de canto
con filtros también ensaya descriptores del perfil aparente, sin medidas físicas.
Ventanas fijas: solo se admite el encuadre horizontal de referencia. No hay
homografía que pueda eliminar una deformación ni anotaciones usadas en inferencia.

```powershell
python -m pip install -r ui/requirements.txt
python tools/train_pc08_baseline.py --dataset '<catalogo-privado>' --output '<modelos-privados>/pc08-baseline-v1'
$env:MODEL_DIR = '<modelos-privados>/pc08-baseline-v1'
# Reiniciar uvicorn para cargar los artefactos.
```

Los pesos permanecen privados, junto con `registry.json`, hashes, versiones de
software, `splits.json`, métricas completas y `MODEL_CARD.md`/`report.html`.
El servicio carga únicamente artefactos propios del directorio configurado;
no admite subir archivos joblib desde la API. En Docker, monta `MODEL_DIR` y
define `MODEL_CONTAINER_DIR=/app/models` para activarlos.

**Resultado del primer experimento (51 imágenes sintéticas, 48 usadas):**

| Vista | Elegido por validación | Entrenamiento / test | F1 validación | F1 test* | Coincidencia exacta test |
|---|---|---:|---:|---:|---:|
| Superficie | Logística + filtros | 29 / 6 | 0,418 | 0,396 | 0/6 |
| Canto | Logística + color | 9 / 4 | 0,000 | 1,000 | 4/4 |

*F1 macro solo sobre clases con positivos; poros y ondulado carecen de positivos
en el test de superficie y no se puede estimar su recall. Sí se cuentan sus falsos
positivos. El resultado perfecto de canto se contradice con validación F1 cero:
es inestable y no demuestra generalización. Todos los candidatos de canto empataron;
se eligió el más simple por una regla fijada antes de probar el test.

La partición reserva familias declaradas completas antes del ajuste. La selección
usa leave-one-group-out dentro de entrenamiento; el escalador se ajusta en cada
fold. Todas las imágenes proceden de generaciones del mismo producto/referencias,
por lo que puede existir dependencia residual entre familias. No son mediciones de
calidad industrial. No se retoca el umbral mirando el test ni se reentrena el
artefacto final sobre él. Torcido se excluye: solo hay tres imágenes de una familia.

Las puntuaciones `ml_score` no están calibradas; `probability` sigue siendo `null`.
Cada caso indica si su muestra estaba en entrenamiento o prueba; las cargas externas
no se convierten en evidencia de generalización. Todos requieren revisión. La
localización sigue siendo exploratoria, sin IoU validada ni cajas aprendidas.

Para continuar: ampliar familias y controles OK con la misma iluminación por clase;
reservar una nueva prueba con positivos de todas las clases; revisar las cajas
tentativas y entrenar un detector/segmentador por separado. Comparar transferencia
de aprendizaje con estos baselines cuando haya más diversidad, y calibrar las
puntuaciones usando datos separados. Las fotos reales del piloto serán necesarias
para medir desempeño de planta. Esto no bloquea la demo sintética actual.

Validación local con una base temporal:

```powershell
python -m pip install -r ui/requirements-test.txt
$env:PC08_TEST_DATASET = '<catalogo-privado>'
$env:PC08_TEST_MODELS = '<modelos-privados>/pc08-baseline-v1'
python tools/test_pc08_ml.py
# Para probar además el modo sin modelos, dejar MODEL_DIR vacío.
python tools/test_pc08_service.py
```

Importar los lotes sin ejecutar contenido de los ZIP:

```powershell
python tools/import_pc08_batches.py --base <inventario-original> --archives <lote1.zip> <lote2.zip> <lote3.zip> --output <catalogo-privado>
```

Se verifican rutas, hashes, dimensiones y límites de cajas propuestas. Los rechazos
quedan fuera del catálogo. Resultado de estos lotes: 51 imágenes únicas, 30 nuevas,
1 intento rechazado y 20 conjuntos de anotaciones propuestas.

Validación de servicio con una base temporal:

```powershell
python -m pip install -r ui/requirements-test.txt
$env:PC08_TEST_DATASET = '<catalogo-privado>'
python tools/test_pc08_service.py
```

Comprueba autenticación, imágenes de muestra, evaluación, separación de archivos y
catálogo, independencia de las etiquetas, persistencia al reiniciar y recursos PWA.
`tools/check_dashboard.py` corresponde al simulador anterior y no al flujo actual.

### Exploración de muestras reales

Para explorar el preprocesamiento de una muestra real de forma independiente,
usa `tools/analyze_pc08_sample.py` con `tools/requirements-analysis.txt`.
Recibe una fotografía y un JSON de selección manual de superficie, calcula
contraste/textura y genera un comparador HTML local, máscaras, parches y un
registro de parámetros. Los filtros se calculan antes de rotar las vistas.
No realiza inferencia ni asigna un defecto. Guarda las salidas de fotografías
de planta en una ubicación privada; no dentro de `ui/static/` ni de `docs/`.

### Experimentos con el inventario sintético PC08

Instala `tools/requirements-analysis.txt` y genera primero el comparador:

```bash
python tools/analyze_pc08_dataset.py --dataset <inventario-privado> --output <panel-privado>
python tools/experiment_pc08_branches.py --panel <panel-privado>
```

El segundo comando añade tres ramas al mismo HTML: textura en una ventana
interior común, distancia cromática Lab a/b y trazado del perfil aparente.
Usa controles OK para fijar umbrales, conserva los originales y exporta
`experimentos/resultados.json`, CSV, imágenes y curvas interactivas locales.
Incluye barridos de kernel, margen, umbral cromático y contraste de canto.
Las etiquetas del inventario no intervienen en los cálculos.

Las cifras describen una sola familia sintética: no son precisión, probabilidad
de defecto ni tolerancias industriales. La ventana interior excluye partes de
la hoja; el color puede desviar el trazado y se muestra una advertencia. La
torsión 3D se deja sin estimar en las vistas oblicuas. El README generado junto
a los resultados explica los hallazgos, parámetros y límites de esta prueba.

Para localizar indicios y obtener ocho estados por imagen:

```bash
python tools/localize_pc08_candidates.py --panel <panel-privado>
```

Genera `localizacion/index.html` y `localizacion/resultados.json`. Las cajas son
candidatos y las clases geométricas/cromáticas son hipótesis por reglas. Textura
queda pendiente de clasificar; no hay probabilidades calibradas. El diseño de
entradas/modelos y próximos experimentos está en
[docs/datos/diseno_deteccion_pc08.md](docs/datos/diseno_deteccion_pc08.md).
El [prompt de ampliación](docs/datos/PROMPT_AMPLIAR_DATASET_PC08.txt) incluye vistas,
definiciones de defecto, controles OK y trazabilidad por familia.

### Servicio y panel con Docker

Necesitas Docker Desktop y ngrok.

1. Copia `.env.example` a `.env` y completa estas variables:
   - `API_TOKEN`
   - `UI_USERS` (formato `usuario:clave:rol;...`)
   - `SESSION_SECRET`
   - `NGROK_DOMAIN`
2. Levanta los contenedores:

```bash
docker compose up -d --build
```

3. Abre el túnel y déjalo corriendo en su propia terminal:

```bash
ngrok http 8000 --url=https://hippo-neat-yearly.ngrok-free.app
```

4. Revisa las tres respuestas esperadas:

```bash
curl -i https://hippo-neat-yearly.ngrok-free.app/health
```

```bash
curl -i https://hippo-neat-yearly.ngrok-free.app/info
```

```bash
curl -i -u lupa:<API_TOKEN de .env> https://hippo-neat-yearly.ngrok-free.app/info
```

El dominio estático es de la cuenta de ngrok configurada en la laptop que sirve el túnel. Si otra persona lo sirve, tiene que poner su propio dominio en `NGROK_DOMAIN` y actualizar la portada del PDF.

El túnel apunta al puerto 8000, que es el mismo servicio que el panel. La UI queda en http://127.0.0.1:8080 y también en el dominio del túnel. Los usuarios son los de `UI_USERS`:

- `operador08`: solo consulta.
- `calidad`: además registra mediciones de instrumento.

## Animación

`docs/animacion/index.html` (tema claro) y `docs/animacion/oscuro.html` son páginas autónomas: también se abren con doble clic, sin servidor. Están hechas con el kit [Anatomy](https://github.com/wheresryan22/anatomy) (MIT, copiado en `docs/animacion/vendor/anatomy`).

Funciona como una presentación que corre sola, con zoom automático y narración:

1. Una portada.
2. Cinco escenas:
   - **Recorrido completo:** una pieza OK, paso a paso.
   - **Golpe**
   - **Muestreo de cara B**
   - **Torcido**
   - **Revisar**

Controles:

- **← →:** paso a paso.
- **Espacio** o **clic** en la figura: pausa.
- **1 a 5:** saltan a una escena.
- **F:** pantalla completa.
- **Z:** activa o desactiva el zoom automático.
- **Explorar:** acerca cada parte a mano.

Para regenerarla, con Node 20 o superior:

```bash
node docs/animacion/build.mjs
```

```bash
node docs/animacion/build.mjs --dark
```

## Generar los PDF

### Entrega 2: reporte detallado

Necesitas Google Chrome (lo usa sin interfaz para imprimir). El script regenera las figuras y escribe el PDF público, con el token reemplazado por un aviso y sin fotos de la visita:

```bash
python tools/build_entrega2.py
```

Con `--privado` también escribe la versión de entrega, con el token de `.env` y las fotos, en `../imacasa-pc08-lupa-privado/entregables/entrega2/`:

```bash
python tools/build_entrega2.py --privado
```

El reporte ejecutivo (`entregables/entrega2/reporte_ejecutivo.html` en el repositorio privado) se imprime a PDF con Chrome de la misma forma.

### Checkpoint 1

Necesitas Python con Playwright (`pip install playwright` y `playwright install chromium`).

```bash
python tools/build_pdf.py publico
```

La versión de entrega lee el token de `.env` y las fotos de `docs/reporte/img/`; copia esas fotos desde el repositorio privado.

```bash
python tools/build_pdf.py privado
```
