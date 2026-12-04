# Imágenes y datasets para el demo de PC08

Revisión: 3 de diciembre de 2026. Esta búsqueda identifica candidatos; no certifica la exactitud de sus etiquetas ni su adecuación a producción.

## Hallazgo principal

Se encontraron conjuntos que incluyen machetes para **detección de objetos**. En las fuentes revisadas no se verificó un dataset de machetes etiquetado con los defectos de fabricación de PC08. Localizar una hoja en una imagen no equivale a decidir si cumple calidad. El cambio de producto, iluminación y punto de vista también impide trasladar métricas de otros datasets directamente a IMACASA.

| Fuente | Contenido verificado | Utilidad para el proyecto | Licencia y limitaciones |
|---|---|---|---|
| [Dangerous Items, Zbigniew Omiotek / Zenodo](https://zenodo.org/records/16422779) | La ficha reporta 8,478 imágenes para cinco clases, incluida `machete`, anotaciones de cajas YOLO y fondos. Archivo ZIP de aproximadamente 1.4 GB. | Localización de la herramienta; revisar el subconjunto de machetes antes de seleccionar muestras. | La API consultada no declara una licencia en `metadata.license`. Confirmar condiciones con el autor antes de reutilizar o redistribuir. No contiene etiquetas OK/Defecto de fabricación verificadas. |
| [machete, Sabbir / Roboflow](https://universe.roboflow.com/sabbir-lpyav/machete) | 158 imágenes, detección de objetos, una clase denominada `14`, sin descripción publicada. | Candidato pequeño para revisión visual, recortes y localización de la hoja. | La ficha declara CC BY 4.0. Revisar anotaciones, procedencia y duplicados; el nombre de la clase es ambiguo. No es un dataset de calidad. |
| [KolektorSDD2 / ViCoS Lab](https://www.vicos.si/resources/kolektorsdd2/) | 356 imágenes con defectos y 2,979 sin defecto, de piezas industriales bajo captura controlada. Incluye rayas, manchas e imperfecciones. | Referencia para desarrollar y explicar un pipeline de defectos superficiales. | CC BY-NC-SA 4.0; el sitio indica contactar al autor para uso comercial. Son otras piezas, por lo que no prueba desempeño en machetes. |
| [Machete de acero / Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Machete_de_acero.jpg) | Fotografía de 1,944 × 991 px de un machete con mango rojo; fondo e iluminación sin controlar. | Muestra real externa para previsualización y para explicar límites de captura. Copia incluida en `ui/static/samples/`. | CC BY-SA 4.0. Jose Jr romero 2004; edición publicada por Alonso de Mendoza. No tiene etiqueta de calidad. No representa una pieza inspeccionada por IMACASA. |
| [Catálogos oficiales de IMACASA](https://imacasa.com/catalogos) | Catálogos de herramientas de la empresa. | Referencia de familias, formas y presentación del producto. | Consultar autorización de uso de imágenes; no tratar un catálogo como dataset libre ni como verdad de referencia de defectos. |

## Uso recomendado

1. Mantener las fotografías internas de la visita en su ubicación privada. Su acceso no implica autorización para publicarlas.
2. Elegir el alcance del demo a partir de lo que realmente se pueda etiquetar en esas fotografías. Mostrar si una imagen fue usada para entrenar y conservar un ejemplo de fallo.
3. Usar imágenes externas para ilustrar o ensayar carga y localización. Una caja alrededor del machete no demuestra detección de defectos.
4. Si se usa KolektorSDD2 para explicar o probar componentes del modelo, identificarlo como un experimento con otro producto. Conservar ejemplos de machetes para el flujo exigido por la entrega.
5. Separar entrenamiento y evaluación por pieza física cuando esa identidad esté disponible; revisar duplicados y fotografías relacionadas.

## Muestra incluida

`ui/static/samples/machete-de-acero.jpg` conserva los bytes del archivo servido por Wikimedia. El dashboard muestra autoría, fuente y licencia. No se añadieron cajas ni un veredicto. La ficha de atribución y el hash SHA-256 están en `ui/static/samples/attribution.json`.

No se descargó el ZIP de Zenodo ni se exportó el conjunto completo de Roboflow durante esta revisión.
