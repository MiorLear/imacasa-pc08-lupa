# Entrega 2 · Plan de ejecución (equipo Lupa, PC08)

Documento de trabajo interno. Cruza lo que pide la entrega final con lo que ya
existe en los repos y lista lo que falta. Marcas: ✅ hecho · 🟡 parcial · ❌ falta.

Hay **tres** productos, para dos lectores distintos:

| Producto | Lector | Qué evalúa |
|---|---|---|
| Repositorio (README + código + CI) | Docente (evalúa directo en git) | Rúbrica de 100 pts; lo no implementado se documenta como plan en el README |
| Reporte detallado PDF (≤ 25 págs. + anexos) | Docente | Plan de desarrollo: pipeline, MLOps, datos, plan a 6 meses |
| Reporte ejecutivo (2–3 págs., impreso ×2) | IMACASA | Vender la idea: problema, prueba, instalación, plan, inversión, valor |
| Presentación (Canva) + interfaz en vivo | IMACASA y docente | Demo funcionando y prueba en vivo con `curl` |

Borradores en esta carpeta: [`reporte_ejecutivo.md`](reporte_ejecutivo.md) y
[`reporte_detallado.md`](reporte_detallado.md).

## 1. Rúbrica contra estado actual

| Componente (pts) | Qué pide | Estado | Hueco concreto |
|---|---|---|---|
| Servicio en Docker (20) | `/health`, `/info` con auth, `POST /predict` con contrato exacto, túnel | 🟡 | **No existe `/predict`**: hoy es `/api/evaluate` con otro JSON. **Auth**: la prueba usa `curl -u <cred>` (HTTP Basic); hoy solo aceptamos Bearer. El servicio con modelo (`ui/`) no está detrás del túnel: el túnel apunta al mock. `/api/evaluate` nunca emite OK (siempre REVISAR) y el contrato exige `verdict` OK/DEFECTO + `confidence`. |
| Demo del modelo (15) | Pipeline explicado, modo a/b/c declarado, ejemplos OK / defecto / **falla** con JSON y cajas | 🟡 | Hay clasificación ML (baseline v1) + cajas por filtros. Falta: decidir modo, exportar 3 ejemplos con JSON e imagen con cajas, y probar con **foto real** (hoy solo funciona con el encuadre sintético de referencia). |
| MLOps (20) | CI real (lint + tests + build Docker), versionado datos/modelo, política de reentrenamiento con compuerta y monitoreo | 🟡/❌ | **No hay `.github/workflows`**. Hay `registry.json` + hashes + `splits.json` (base de versionado) pero sin DVC/MLflow. Reentrenamiento: no escrito. Monitoreo: no escrito. |
| Plan 6 meses (15) | Fases mes a mes, hardware con rango de costo, qué aporta IMACASA, riesgos | 🟡 | Tabla de CP1 existe (sin costos). Falta: precios, fases piloto → 1 estación → línea, qué aporta IMACASA en concreto. |
| Esquema en planta (10) | Bosquejo propio: quién opera, dónde, dispositivo, captura, veredicto, conexión | ✅/🟡 | Cuna por puesto ya diseñada (CP1 Fig. 3 + animación). Falta redibujarla con el flujo hacia `/predict` y el monitor. |
| Datos para producción (10) | Tabla por defecto, OK/defecto/split, convertido a machetes físicos | ✅ | Tabla de CP1 §1.2 (≈ 1 315 piezas). Ajustar formato a la plantilla (OK, con defecto, split 70/15/15, argumento). |
| 3 estaciones (5) | Flujo completo con PC08/PC10/PC12 | 🟡 | Mismo contrato por estación (CP1 §3). Falta un diagrama y la explicación de cómo PC10/PC12 se conectan al mismo backend. |
| Calidad repo/reporte (5) | Claridad, reproducibilidad, referencias | 🟡 | README extenso pero orientado a CP1/experimentos; reorganizar para la entrega final. |

## 2. Decisiones que tiene que tomar el equipo (bloquean los reportes)

1. **Modo del detector.** Recomendación: **(b) detección y localización.**
   - Lo que el demo realmente hace hoy: veredicto + regiones candidatas (cajas por filtros de textura, color y perfil). La clase existe como puntuación a nivel de imagen, no por caja.
   - (c) exigiría una clase por caja: solo podemos nombrar con honestidad las cajas de color (quemada) y de perfil (ondulado); las de textura no.
   - (b) con justificación sólida vale más que prometer (c). La clase por imagen se puede devolver como campo extra (`hipotesis_clase`) sin romper el contrato.
2. **Qué significa `confidence`.** Nuestro score no está calibrado. Propuesta: devolver la puntuación máxima normalizada 0–1 y decir en `/info` y en el reporte que no es una probabilidad calibrada.
3. **Regla OK/DEFECTO.** El contrato no tiene REVISAR. Propuesta: `DEFECTO` si alguna caja o clase supera el umbral; si no, `OK`. REVISAR queda en la interfaz (campo extra `revision_recomendada: true` cuando el score está en una banda de duda).
4. **Foto real para la demo.** Opciones: (i) foto de la visita (solo impresa para IMACASA, nunca en el repo público), (ii) la foto CC BY-SA de Wikimedia ya incluida en `ui/static/samples/`, (iii) que alguien del equipo tome fotos de un machete propio con fondo gris (lo mejor: son nuestras y se pueden publicar). La rúbrica pide imágenes del repo para el `curl`: deben ser publicables → (ii) o (iii).
5. **Interfaz para IMACASA.** La PWA actual (`ui/`) es la interfaz. Hay que ponerla detrás del túnel junto con `/predict`, o exponer `/predict` en el mismo servicio. Propuesta: un solo servicio (el de `ui/`) en el puerto del túnel; el mock de CP1 se retira.
6. **Fecha.** Asumimos presentación el viernes 11 de diciembre de 2026 (reporte ejecutivo al correo del docente antes de las 8:00).

## 3. Trabajo pendiente, en orden

### Código (repo público)
- [ ] `POST /predict` con el contrato exacto + HTTP Basic además de Bearer en `/info` y `/predict`.
- [ ] `/info` con equipo, estación, versión, modo, modelo, timestamp.
- [ ] Segmentación de la hoja para aceptar fotos reales (no solo el encuadre de referencia).
- [ ] Pruebas del contrato (`pytest`) + `ruff`.
- [ ] `.github/workflows/ci.yml`: lint → tests → `docker build` (y push a GHCR opcional).
- [ ] `docker-compose.yml`: un solo servicio con modelo detrás del túnel.
- [ ] Imágenes de prueba publicables en `samples/` (OK, defecto, falla).
- [ ] README: sección de entrega final + lo que no se implementó como plan (DVC, MLflow, despliegue sin caída, reentrenamiento).

### Datos y modelo
- [ ] Lote 4 (Gemini, en curso) → importar → `pc08-baseline-v2` con familias de prueba fijas.
- [ ] Ejemplos de la demo: 1 OK, 1 defecto con cajas, 1 falla explicada.

### Reportes
- [ ] Reporte ejecutivo: completar cifras marcadas `[[...]]`, figuras, revisión de tono (sin nombres de modelos).
- [ ] Reporte detallado: adaptar CP1 + secciones nuevas (MLOps, reentrenamiento, 3 estaciones, costos).
- [ ] Cotizar hardware (rangos con fuente y fecha).
- [ ] Presentación Canva alineada con el ejecutivo.

## 4. Datos que faltan de IMACASA (se presentan como supuestos)

Vienen de CP1 y siguen abiertos: confirmación escrita de 15 000 machetes/día y ≈ 5 % con problema; número de puestos (6–8); tolerancias de forma; tamaño mínimo de poro; familias de machete en PC08; costo de una pieza defectuosa que llega al cliente (necesario para el ROI); horas efectivas por turno.
