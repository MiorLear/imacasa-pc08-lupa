# Equipo Lupa · IMACASA PC08 Enderezado · Checkpoint 1

Inspección visual asistida por IA para la estación de Enderezado (PC08) de IMACASA. Ingeniería de la IA, Key Instituto Kriete.

- **Prueba de concepto animada:** https://miorlear.github.io/imacasa-pc08-lupa/animacion/
- **Reporte (versión pública):** [`docs/reporte/CP1_EquipoLupa_PC08_publico.pdf`](docs/reporte/CP1_EquipoLupa_PC08_publico.pdf)

Integrantes: Adriana María Castillo Ramírez, Juan Pablo Ramírez Cierra, Miguel Orlando Ledezma Arévalo, Marco Vinicio Rosales Mayora.

## Qué hay aquí

| Carpeta | Contenido |
|---|---|
| `mock-service/` | Servicio evaluado: `GET /health` (público) y `GET /info` (token Bearer). FastAPI + Dockerfile |
| `ui/` | Prototipo de UI: login, vista en vivo (SSE), tablero de 3 estaciones, historial filtrable, registro de instrumento |
| `docs/animacion/` | Prueba de concepto animada de la cuna de inspección (figura isométrica SVG). Se publica con GitHub Pages |
| `docs/reporte/` | `reporte.html` (fuente del informe) y el PDF público |
| `docs/capturas/` | Capturas de la UI usadas en el reporte |
| `docs/evidencias/` | Salida de `curl` por el túnel (con el token enmascarado) y estado de Docker |
| `tools/build_pdf.py` | Genera el PDF público o el de entrega desde `reporte.html` |

**Qué no está aquí:** el token de `/info`, las contraseñas de la UI y las fotos de la visita a la planta. Están en el repositorio privado del equipo, `imacasa-pc08-lupa-privado`, junto con el PDF de entrega completo. No hay autorización para publicar las fotos.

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
curl -i -H "Authorization: Bearer <API_TOKEN de .env>" https://hippo-neat-yearly.ngrok-free.app/info
```

El dominio estático es de la cuenta de ngrok configurada en la laptop que sirve el túnel. Si otra persona lo sirve, tiene que poner su propio dominio en `NGROK_DOMAIN` y actualizar la portada del PDF.

La UI queda en http://127.0.0.1:8080. Los usuarios son los de `UI_USERS`:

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

## Generar el PDF

Necesitas Python con Playwright (`pip install playwright` y `playwright install chromium`).

```bash
python tools/build_pdf.py publico
```

La versión de entrega lee el token de `.env` y las fotos de `docs/reporte/img/`; copia esas fotos desde el repositorio privado.

```bash
python tools/build_pdf.py privado
```
