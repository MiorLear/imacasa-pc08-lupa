<!--
ESQUELETO v0 · reporte detallado (plan de desarrollo) para el docente
Máx. 25 páginas sin anexos · referencias IEEE (continuar la numeración de CP1).
Cada sección indica: rúbrica que cubre · de dónde se reutiliza · qué falta.
Fuente de CP1: docs/reporte/reporte.html (§ = sección de CP1).
-->

# Inspección visual asistida por IA en PC08 Enderezado · Entrega final

Encabezado: equipo, integrantes, estación, **URL del túnel**, **credenciales de prueba** (solo en la versión privada), enlace al repo, comandos `curl` de la prueba en vivo.

---

## 0. Resumen (½ pág.)
Qué entregamos (servicio + demo + plan), modo elegido, qué está implementado y qué queda como plan. Reutilizar el estilo del resumen de CP1.

## 1. Contexto y alcance del detector — *Demo (15)* (1½ págs.)
- 1.1 La estación y los 8 puntos a evaluar → resumir CP1 §1 y la tabla de viabilidad §1.1 (no copiar entera; remitir a CP1 como anexo).
- 1.2 **Modo declarado: (b) detección y localización** [[confirmar decisión del equipo]]. Argumento:
  - Los datos que existen son sintéticos con etiquetas tentativas y cajas propuestas no revisadas → un detector supervisado por clase (c) no tiene base para validarse.
  - El demo sí produce veredicto + regiones (filtros de textura, color y perfil), y una hipótesis de clase a nivel de imagen.
  - Por qué no (a): IMACASA necesita saber *dónde* está el defecto para corregirlo con placa y mazo; la caja guía la corrección y la revisión.
  - Por qué no (c) todavía: las cajas de textura no se pueden nombrar con honestidad (golpe vs. huella vs. poro vs. mal pulido); se planifica para la fase 4 del plan cuando haya etiquetas de planta.

## 2. Arquitectura e integración de las 3 estaciones — *3 estaciones (5)* (1½ págs.)
- Diagrama: cuna/cámara → edge (`/predict`) → API de planta → PostgreSQL + almacenamiento de imágenes → tablero (SSE) → PC08/PC10/PC12. Reutilizar CP1 Fig. 2 y §3.
- Contrato único por estación: mismo `/predict`, campo `estacion`, catálogo de defectos con estación de origen (ejemplo de "Desface de cacha" en PC10/PC12, CP1 Fig. 4e).
- Qué corre en edge y qué en el servidor; qué pasa si cae la red (cola local).

## 3. Servicio de inferencia — *Servicio (20)* (2 págs.)
- 3.1 Endpoints y contrato (`/health`, `/info`, `/predict`) con ejemplos reales de respuesta. [[falta implementar `/predict` y HTTP Basic]]
- 3.2 Autenticación: Basic para la prueba del curso + Bearer por estación para máquinas (argumento de CP1 §5). Comparación en tiempo constante, 401 con `WWW-Authenticate`.
- 3.3 Docker y túnel: Dockerfile, usuario no root, healthcheck, puertos solo en 127.0.0.1, ngrok con dominio estático.
- 3.4 Interfaz: la PWA (estación, biblioteca, evaluación, historial, roles). Capturas.

## 4. Pipeline de inferencia y demo — *Demo (15)* (3 págs.)
- 4.1 Preproceso: EXIF, normalización, segmentación de la hoja [[falta para fotos reales]], ventana interior.
- 4.2 Modelo: filtros (black-hat 7/15/31, paso alto, gradiente, Lab a/b, perfil) → descriptores por cuadrícula → clasificador multietiqueta (baseline v1/v2). Tabla de resultados v1 y [[v2]] con todas sus advertencias (README §Primer entrenamiento).
- 4.3 Postproceso: agrupar regiones, umbral → `verdict`, `confidence` (no calibrada, decirlo), `detections` en `[x,y,w,h]`.
- 4.4 **Ejemplos reales del servicio** (JSON + imagen con cajas):
  - [[Caso OK]]
  - [[Caso con defecto]]
  - [[Caso donde falla + por qué]] (candidatos: reflejo lateral marcado como quemada —el modelo v1 tuvo 5 FP de quemada—; foto real fuera del encuadre de referencia; enconchado invisible en vista superior).
- 4.5 Del demo a producción: ruta elegida en CP1 §2 (detección de anomalías entrenada con piezas buenas + clasificador de recortes + medición geométrica calibrada). Explicar por qué el demo usa otro modelo: no hay fotos reales de piezas buenas para entrenar anomalías.

## 5. Esquema de implementación en planta — *Esquema (10)* (2 págs.)
- Bosquejo propio (redibujar CP1 Fig. 3 + animación) con: quién opera, dónde, dispositivo, captura, veredicto en monitor, conexión con `/predict`.
- Ergonomía e integración: tiempo por pieza (CP1 §3.1, tabla 8,6–19,2 s), meta < 1,5 s añadidos, disparo por sensor, volteo por muestreo, qué pasa si el edge falla.
- Cámaras e iluminación (CP1 §3.2) — aquí sí van modelos y especificaciones.

## 6. Prácticas de MLOps — *MLOps (20)* (4 págs.)

### 6.1 CI/CD
- Implementado: [[`.github/workflows/ci.yml`]] — en cada push: `ruff` → `pytest` (contrato de `/health`, `/info` 401/200, `/predict` con imagen de prueba) → `docker build`. [[falta]]
- Despliegue sin caída (plan): imagen etiquetada con versión de código + versión de modelo; en el edge, arrancar el contenedor nuevo, verificar `/health` y una predicción de humo, cambiar el proxy y apagar el viejo (blue/green). Rollback = volver a la etiqueta anterior.

### 6.2 Versionado y reproducibilidad
- Implementado: `registry.json` por modelo con hash SHA-256 del catálogo, de cada artefacto y versiones de software; `splits.json` con la partición por familia; `manifest.json` del dataset con hash por imagen; cada caso guardado tiene `input_sha256` y el `run_id` del modelo.
- Plan: DVC para datos (remoto en el almacenamiento de imágenes de planta) y registro de modelos tipo MLflow con etapas *staging/production*. Regla: **dado un veredicto, se recupera `run_id` → registro → hash del dataset → commit del código.** [[agregar `model_version` y `data_version` a la respuesta de `/predict` y a la BD]]

### 6.3 Política de reentrenamiento (obligatoria)
- **Disparadores** (el primero que ocurra):
  1. Calendario: revisión mensual (mes 5 en adelante).
  2. Datos: llegan ≥ [[50]] piezas nuevas confirmadas por QA de un mismo defecto, o ≥ [[150]] piezas OK nuevas de una familia de machete nueva.
  3. Deriva: la distribución de scores de piezas OK guardadas (1 % muestreado) se desplaza (PSI > 0,2 o prueba KS p < 0,01 frente a la semana de referencia), o la tasa de REVISAR sube más de [[50 %]] durante 3 días.
  4. Cambio físico: nueva familia de machete, cambio de lámparas o cámara → recalibrar y validar antes de reentrenar.
- **Datos y etiquetado (humano en el bucle):** toda pieza DEFECTO/REVISAR y el 1 % de OK se guardan; el inspector confirma o corrige en la interfaz (ya existe el registro de instrumento por rol de calidad). Una pieza entra al conjunto con su `split_group` = ID físico de pieza: **la partición es por pieza, nunca por foto**, y el conjunto de prueba está congelado y no recibe piezas nuevas (se renueva solo por decisión explícita con versión nueva).
- **Compuerta champion/challenger:** el modelo nuevo (challenger) se evalúa en el conjunto de prueba fijo y en las últimas 2 semanas en sombra. Reemplaza al de producción solo si: sensibilidad por defecto ≥ champion y ≥ 90 %; falsas alarmas en OK ≤ 2 %; latencia p95 ≤ objetivo. Si no, se archiva con su reporte. **Rollback:** el champion anterior queda etiquetado y se restaura con un cambio de etiqueta.
- **Monitoreo:** por pieza se registra score, veredicto, versión, latencia y estación. Tablero de: tasa de defecto por puesto/turno, % REVISAR, % de veredictos corregidos por QA (la señal más directa de degradación), distribución de scores OK, latencia p50/p95, fallas de captura. Alertas cuando un indicador sale de su banda.
- **Estado actual:** el demo no tiene flujo real de datos de planta, así que esto queda como estudio; lo implementado es la base (registro de casos, confirmación por QA, hashes, partición por familia).

## 7. Datos para producción — *Datos (10)* (1½ págs.)
- Tabla con la plantilla de la rúbrica (OK, con defecto, split 70/15/15, argumento) derivada de CP1 §1.2 (≈ 1 315 piezas físicas, ≈ 10 500 capturas). [[re-formatear]]
- Argumentos: regla de tres para el test (30 piezas por defecto → sensibilidad ≥ 90 %; 150 OK → falsas alarmas ≤ 2 %), órdenes de magnitud de MVTec AD / NEU / KolektorSDD2, desbalance, defectos raros.
- Lo aprendido del dataset sintético: por qué faltaban positivos en el test (familias incompletas) → justifica capturar defectos por pieza física y congelar el test.

## 8. Plan de desarrollo a 6 meses — *Plan (15)* (3 págs.)
- Tabla mes a mes (fases del reporte ejecutivo + entregables técnicos de CP1 §6).
- Hardware recomendado con rango de costo y fuente [[cotizar]]: cámaras, ópticas, iluminación, controlador, edge, monitor, servidor, almacenamiento, equipo de entrenamiento.
- Infraestructura: edge en cada cuna; servidor de planta (PostgreSQL, almacenamiento S3-compatible, tablero); entrenamiento en estación con GPU o nube; herramientas MLOps (DVC, registro de modelos, GitHub Actions, contenedores).
- Qué necesitamos de IMACASA (lista del ejecutivo, con más detalle).
- Riesgos y mitigaciones (tabla).
- Siguientes pasos del modelo de visión: anomalías con piezas buenas → clasificador de recortes → segmentación supervisada cuando haya etiquetas.

## 9. Conclusiones (½ pág.)

## Referencias (IEEE)
Continuar las de CP1 + agregar: MLOps / champion-challenger, PSI/KS para deriva, DVC, MLflow, GitHub Actions.

## Anexos
- A. Tabla completa de viabilidad (CP1 §1.1).
- B. Resultados del entrenamiento experimental (MODEL_CARD v1/v2).
- C. Protocolo de captura (CP1 §1.3).
- D. Salida completa de la prueba con `curl`.
