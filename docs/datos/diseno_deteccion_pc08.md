# Diseño experimental de detección PC08

Propuesta de trabajo; aún no hay clasificador ML entrenado ni validación industrial.
Definiciones operativas para la demo, revisables tras la presentación.

## Flujo

RGB original → calidad de captura → hoja/vista/cara → ramas de superficie, color
y geometría → fusión de hallazgos por pieza, conservando qué rutas no se evaluaron.

La propuesta contempla detección/segmentación de hoja para fotos nuevas. El
prototipo actual utiliza vista declarada y polígono fijo: no acepta cualquier pose.
La geometría conserva la silueta; no se endereza una forma defectuosa mediante warp.

Cada salida incluye clase, método/versión, estado, puntuación con unidades,
probabilidad calibrada o null, regiones en coordenadas originales y motivo de
abstención. Una pieza puede tener varios defectos: salidas independientes por clase,
no softmax excluyente. Ampollada y quemada son subtipos separados al procesar.
No sumar probabilidades para calcular OK. OK global exige cobertura suficiente y
captura válida; no_evaluable no equivale a ausencia de defecto.

## Rutas e inputs

| Falla | Método / necesidad de ML | Entrada | Localización |
|---|---|---|---|
| Golpes | Contraste/gradiente propone candidatos; ML separa abolladura, marca y reflejo. La foto no confirma concavidad. | Parches RGB, black-hat, paso alto y gradiente; más adelante luz direccional conocida. | Máscara/caja local. |
| Huellas | ML para separar contacto de acabado normal o mal pulido. | RGB/gris, black-hat, gradiente y orientación local, máscara/cara. | Región de contacto, no huella dactilar. |
| Poros | Candidatos oscuros; ML separa cavidades de grano/manchas. | RGB con resolución suficiente, black-hat 7/15/31, escala, forma y densidad. | Máscara/grupo; conteo individual limitado por resolución. |
| Ondulado del lomo | Perfil y tolerancia; ML opcional para segmentación difícil. | Contorno x/y, SKU, referencia nominal y calibración. | Intervalos del lomo y desviación. |
| Enconchados | Probar regla geométrica antes de ML. | Canto contrastado o z(x), plano de apoyo, SKU, tolerancia e incertidumbre. | Tramo amplio o geometría global. |
| Torcido | Medir orientación transversal a lo largo de la hoja. ML no recupera información ausente. | Pares de alturas izquierda/derecha, posiciones x, separación conocida y referencia; o perfil 3D. | Ángulo relativo por sección y tramo afectado. |
| Mal pulido | ML para reconocer grano anormal frente a variación normal. | Parches RGB/gris, paso alto, gradientes y orientación, SKU y escala. | Zona de acabado alterado. |
| Ampollada/quemada | Ampollada: relieve; quemada: cromaticidad. ML cuando reglas se confundan con cambios válidos. | Ampollada: canto/altura o capturas direccionales; quemada: RGB/Lab a/b y máscara. | Relieve/mancha y subtipo, sin inferir daño metalúrgico. |

## Primer modelo a comparar

Cuatro rutas lógicas de textura pueden compartir un extractor y tener salidas por
clase y máscara; no hacen falta cuatro redes aisladas. Baseline RGB contra RGB más
cinco auxiliares: BH7/BH15/BH31, paso alto sigma 4, magnitud Sobel. Máscara válida
separada. Parches iniciales 256×256 solapados, conservando escala y vuelta al original.
La resolución definitiva depende del defecto mínimo visible. Barrer toda la región
válida, no solo candidatos, para no descartar antes de ML defectos poco contrastados.

Alternativa ligera: clasificador de descriptores por parche. Su caja es la ventana,
no una segmentación precisa. Comparar con segmentación transferida cuando existan
máscaras revisadas y grupos suficientes. Las anotaciones de regiones deben revisarse
independientemente; las cajas por reglas no son ground truth.

ML se justifica si las reglas se solapan o fallan bajo condiciones válidas. No se
fuerza ML para medir contorno/altura si medición y tolerancias resuelven la tarea.
No convertir energía de filtro en probabilidad con una sigmoid arbitraria. Calibrar
con datos separados de entrenamiento y evaluar por clase con fiabilidad/Brier.
Variantes de una sola base no permiten validar generalización. probability=null
hasta disponer de una calibración defendible; se muestran hipótesis y medidas.

## Experimento 03 implementado

`python tools/localize_pc08_candidates.py --panel <panel-privado>`

Requiere los scripts de dataset y tres ramas. Exporta `localizacion/index.html`
y `localizacion/resultados.json`, con ocho comprobaciones por imagen.

- Textura: ventanas 64×32, paso 32×16, cobertura válida >=90%. Black-hat >18 en
  esta ejecución; fracción umbral = máximo de 8% y p99 de ventanas OK. Agrupar
  ventanas activas. Localiza textura, sin elegir entre sus cuatro posibles clases.
- Color: distancia a/b; componentes con >=80 píxeles activos y agrupación próxima
  de 21 px. Hipótesis cromática compatible con quemada.
- Perfil: RMS > máximo de 2 px y doble RMS OK. Intervalos del lomo con residuo
  absoluto > máximo de 2 px y doble p95 OK; cerrar huecos de 9 posiciones y
  conservar intervalos >=15. Abstenerse cuando hay interferencia cromática.
- Canto: extensión de media cresta >=25% sugiere arco global; <=20% relieve local;
  en medio, ambiguo. Son hipótesis exploratorias, no tolerancias industriales.
- Ocho imágenes de textura reciben candidatos; dos cromáticas, dos onduladas,
  dos arcos y dos relieves reciben hipótesis por regla. Algunas cajas cubren solo
  parte del defecto. No declarar accuracy/IoU sin anotaciones independientes.
- Verificación: 21 hashes, ocho estados por imagen, coordenadas dentro del original,
  probabilidades null y ningún OK global emitido.

## Pruebas siguientes

1. Revisar cajas/máscaras por clase sobre las imágenes finales.
2. Más familias y controles OK difíciles; particiones por base, nunca por aumento.
3. Comparar RGB, RGB+filtros y descriptores con la misma partición por grupo.
4. Medir precisión/recall por defecto, falsos rechazos OK y localización mediante
   IoU/Dice o error de intervalo según tarea; no mezclar rutas no observables.
5. Agregar defectos combinados, pruebas de abstención, latencia y calidad de captura.
6. Evaluación con piezas reales independientes como parte del piloto propuesto;
   no se requiere confirmación previa de IMACASA para continuar la demo sintética.

## Distancia y torsión: propuesta teórica

Un solo punto de distancia no separa inclinación rígida, arco y torsión. Proponer
dos lecturas transversales por sección y varias posiciones x, o perfilómetro
transversal con barrido longitudinal. Con separación conocida b(x):

`theta(x) = atan2(z_derecha(x) - z_izquierda(x), b(x))`

Comparar orientación relativa a la espiga/referencia; un ángulo constante de apoyo
no es variación de torsión. El apoyo no debe forzar la pieza a quedar plana.
Antes de escoger sensor se necesitan tolerancia, incertidumbre, resolución,
distancia de trabajo, alineación, acabado metálico, temperatura y protección/limpieza
frente al polvo. No generar lecturas ficticias a partir de fotografías sintéticas.

## Fuentes

- Probabilidades y calibración: https://scikit-learn.org/stable/modules/calibration.html
- Ambigüedad entre iluminación, reflectancia y forma: https://cave.cs.columbia.edu/Statics/monographs/Photometric%20Stereo%20FPCV-3-2.pdf
- Aplicaciones de medida de perfiles: https://www.micro-epsilon.com/applications/search-by-measurement/profile/
