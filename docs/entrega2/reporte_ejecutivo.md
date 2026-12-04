<!--
BORRADOR v0 · reporte ejecutivo para IMACASA (2–3 páginas impresas)
Reglas de redacción (indicaciones del docente):
- Mini caso de negocio, no reporte técnico. Cada sección es un resultado.
- Nada que un ingeniero pueda cambiar después: sin nombres de modelos, librerías ni marcas de cámara.
- Encabezado con nombres (no página de portada).
Marcas: [[...]] = dato o figura pendiente · (nota: ...) = comentario interno, se borra antes de imprimir.
-->

# Inspección visual asistida por IA en la estación de Enderezado (PC08)

**Equipo Lupa** · Adriana María Castillo Ramírez · Juan Pablo Ramírez Cierra · Miguel Orlando Ledezma Arévalo · Marco Vinicio Rosales Mayora
Ingeniería de la Inteligencia Artificial · Key Instituto Kriete · [[fecha de la presentación]] · Demo en vivo: [[URL del túnel]]

---

## 1. El problema

En Enderezado la hoja llega sin cacha y el operario la corrige a mano con tornillo de banco y mazo. Al terminar, la calidad se decide a la vista: se apoya la hoja sobre la mesa de granito, se observa la luz que pasa por debajo, se mira a lo largo de la hoja y, si hay duda, se mide con galga o calibrador. Es el punto de la línea donde se aprueba o se rechaza la forma del machete, y también donde aparecen defectos que nacen en la propia estación, como los golpes de mordaza.

Ese control depende de que una persona note el defecto en pocos segundos, pieza tras pieza. Según lo compartido durante la visita a planta, IMACASA procesa alrededor de **15 000 machetes al día** (picos de 20 000) y cerca del **5 %** presenta algún problema en toda la planta[[¹]]. A ese volumen, cualquier mejora en la consistencia de la inspección tiene un efecto directo en lo que llega al cliente.

## 2. Cómo se controla hoy y qué cuesta

- **Manual y por criterio personal.** El veredicto depende de quién inspecciona y en qué turno. Dos inspectores pueden juzgar distinto la misma huella o el mismo ondulado.
- **Sin registro.** No queda evidencia de qué pieza se revisó, qué se encontró ni quién la aprobó. No se puede saber en qué puesto, turno o lote se concentran los defectos, ni medir si una corrección funcionó.
- **Reactivo.** Los problemas se descubren cuando ya ocurrieron —en la siguiente estación o en un reclamo— en lugar de detectarse en el puesto que los genera.

**Qué cuesta:** cada pieza defectuosa que pasa genera [[reproceso / devolución / costo por reclamo — dato a pedir a IMACASA]]; cada pieza buena rechazada por error es tiempo de reproceso innecesario. (nota: si IMACASA no da el dato, usar un ejemplo ilustrativo claramente marcado: "si el 1 % de las piezas con problema llegara al cliente…")

## 3. La propuesta: qué hace el sistema

El operario apoya la hoja terminada en una **cuna de inspección** junto a su puesto; en **menos de dos segundos** una pantalla le muestra **OK** o **DEFECTO**, con la zona sospechosa marcada sobre la foto. Cada inspección queda **registrada** —imagen, veredicto, puesto, hora— en una base de datos y se consulta desde un **tablero web** en computadora o celular: tasa de defectos por puesto y turno, historial filtrable y exportación. El sistema empieza en **PC08 Enderezado** y está diseñado para que **PC10 y PC12** se conecten al mismo tablero con el mismo mecanismo.

**El modelo, en una frase:** un modelo de visión por computadora que aprende cómo se ve una pieza buena de IMACASA y marca lo que se aparta de ella, complementado con medición óptica de la forma de la hoja.

## 4. Prueba de que ya funciona

(nota: media página. Dos imágenes lado a lado. Mostrar el MECANISMO, no la precisión.)

[[Figura A: foto de un machete → misma foto con la caja del defecto y el veredicto DEFECTO, tal como la devuelve el servicio.]]
[[Figura B: captura de la pantalla del tablero con el historial / el modo estación en semáforo.]]

Hoy el sistema ya corre de extremo a extremo: recibe una fotografía, la analiza, devuelve el veredicto con la zona marcada en [[X]] segundos, guarda el caso y lo muestra en el tablero. Lo presentamos en vivo durante esta sesión.

Lo construimos con [[N]] imágenes de referencia, la mayoría generadas para la demo, porque todavía no contamos con fotografías de piezas de IMACASA tomadas con luz controlada. Por eso **esta demo prueba cómo funciona el flujo, no qué tan bien detecta**: la precisión real se mide con piezas de la planta durante el piloto (sección 6).

## 5. Cómo se instala en la línea

[[Figura C: bosquejo de la cuna junto al puesto — reutilizar la animación / Fig. 3 de CP1, simplificada.]]

- **Dónde:** una cuna por puesto de Enderezado, en el camino que hoy recorre la pieza hacia el montón. No se agrega una estación aparte ni una banda transportadora.
- **Quién la opera:** el mismo operario. Apoya la hoja contra un tope; un sensor dispara las fotos automáticamente. No hay que pulsar nada.
- **Qué ve:** un monitor a la altura de la vista con un semáforo grande, legible a 3 m y con guantes: verde OK, rojo DEFECTO, ámbar REVISAR.
- **Qué hace con el veredicto:** OK → la pieza sigue al montón. DEFECTO → caja de reproceso (placa y mazo, como hoy) y vuelve a la cuna. REVISAR → el inspector de calidad la confirma con galga o calibrador, y esa confirmación queda en el mismo registro.
- **Sin frenar la línea:** el análisis corre mientras el operario toma la siguiente hoja. Meta: añadir menos de 1,5 s por pieza. Si el sistema falla, la línea sigue y la pieza queda marcada como "sin inspeccionar".

## 6. Plan de implementación: cómo llegamos a producción

| Fase | Meses | Qué pasa | Criterio para avanzar |
|---|---|---|---|
| **1. Preparación** | 1 | Se instala una cuna en un puesto. Se calibra y se fotografían piezas buenas. Se cronometra el puesto antes del cambio. | La colocación es repetible y las fotos son estables entre turnos. |
| **2. Piloto en sombra** | 2–3 | El sistema opina pero decide el inspector. Se fotografían las piezas rechazadas antes de reprocesarlas. | Falsas alarmas ≤ 2 % en piezas buenas; tiempo añadido < 1,5 s. |
| **3. Una estación en operación** | 4 | El sistema decide en ese puesto; las dudas van al inspector. | Detecta ≥ 90 % de los defectos de prueba por tipo. |
| **4. Toda la estación PC08** | 5 | Réplica a los [[6–8]] puestos de Enderezado. | Indicadores estables en todos los puestos. |
| **5. Línea completa** | 6 | PC10 y PC12 se conectan al mismo tablero. El modelo se actualiza cada mes con las piezas confirmadas. | Decisión de IMACASA sobre la escala. |

**Qué necesita aportar IMACASA**

| Recurso | Detalle | Inversión de referencia (USD)[[²]] |
|---|---|---|
| Cuna de inspección por puesto | Cámaras industriales, iluminación controlada, estructura con tope, computadora local y monitor | [[7 000 – 12 500]] por puesto · piloto: 1 · PC08 completa: [[6–8]] |
| Servidor de planta | Base de datos, almacenamiento de imágenes (≈ 4 TB/año) y tablero | [[3 000 – 5 500]] una vez |
| Entrenamiento del modelo | Equipo con tarjeta gráfica en planta, o servicio en la nube | [[3 000 – 5 000]] una vez, o [[100 – 300]]/mes |
| Piezas para entrenar | ≈ 375 piezas buenas (una fracción de un día) y ≈ 940 con defecto, juntadas del rechazo durante varias semanas | Tiempo de captura: ≈ 30 s por pieza |
| Personas | Un inspector de calidad [[X h/semana]] para confirmar veredictos; un responsable de mantenimiento para la cuna | — |
| Información | Tolerancias escritas por defecto, familias de machete que pasan por PC08, acceso a un puesto y a la red de planta | — |

**Inversión estimada:** piloto ≈ [[US$ X]] · PC08 completa ≈ [[US$ Y]].

## 7. Qué gana IMACASA y qué riesgos quedan

**Valor**

- **Consistencia:** el mismo criterio en todos los puestos y turnos, en lugar de depender de quién inspecciona.
- **Trazabilidad:** cada pieza con su foto y su veredicto. Se sabe en qué puesto, turno o lote nacen los defectos y se puede actuar antes de que lleguen al cliente.
- **Mejora continua:** cada pieza que el inspector confirma vuelve al sistema y lo hace más preciso, sin detener la producción.

**Riesgos abiertos**

- **Defectos raros:** algunos tipos (por ejemplo, la hoja ampollada) aparecen poco; reunir suficientes ejemplos fija el ritmo del plan. Mitigación: fotografiar todo rechazo desde el primer mes.
- **Casos en el límite:** piezas muy cerca de la tolerancia seguirán necesitando galga o calibrador. El sistema las marca como REVISAR en lugar de decidir.
- **Adopción en el puesto:** si la cuna agrega tiempo en horas pico, el operario la evitará. Mitigación: cronometrar antes y después en el piloto y ajustar antes de replicar.

---
<small>[[¹]] Cifras comunicadas verbalmente durante la visita y consolidadas entre los grupos asignados a PC08; pendientes de confirmar por escrito. [[²]] Rangos de referencia del equipo a [[mes/año]], sujetos a cotización local.</small>
