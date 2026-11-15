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
