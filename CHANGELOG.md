# Changelog

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/), versionado con [SemVer](https://semver.org/lang/es/).

## [1.1.0] - 2026-12-31

### Añadido
- Fuentes fijadas por versión y SHA-256 (`pipeline/sources.lock.json`) y descarga verificada (`pipeline/fetch.py`).
- `pipeline/validate.py`: lee el `.mobi` compilado y falla si falta alguna entrada, definición o forma. Con la v1.0.0 publicada detecta 1.697 entradas que perdieron todas sus formas al compilar (*anar*, *estar*, *obrir*…).
- `pipeline/coverage.py`: mide la cobertura sobre corpus públicos, del texto generado o del `.mobi`.
- Opción `--enclitics simple|double` para que se encuentren los verbos con pronombres detrás (*dir-li*, *mira'l*, *anar-se'n*). Está desactivada hasta probarla en un Kindle: añade entre 0,9 y 1,8 millones de formas y no se conoce el tamaño del fichero compilado.
- *anar-se'n* tiene traducción propia: «irse».
- Unas 9.500 entradas o categorías más: locuciones (*a l'inrevés*), palabras y nombres propios de Apertium que cambian en español (*Hongria*: «Hungría»), y 2.164 derivados regulares que remiten a su base (*estoneta*: «dim. de *estona*: rato»).
- Vocabulario propio (`pipeline/data/vocabulary.tsv`): 322 palabras o sentidos nuevos, 41 sentidos que faltaban (*sota*: «bajo, debajo de»; *corder*, valenciano: «cordero»), el pasado perifrástico (*vaig dir*: «dije») y marcas regionales. Pendiente de que lo revise una persona catalanohablante.
- Portada, índice de contenidos y referencia al índice del diccionario, que usan los Kindle antiguos.

### Corregido
- Cada forma abre una sola entrada, que explica todas las palabras a las que puede pertenecer: *ha* muestra primero *haver* y después la risa; *empreses*, *empresa* y *emprendre*. Los verbos y las formas más frecuentes van delante; las excepciones revisadas a mano están en `pipeline/data/priority.tsv`.
- Las palabras de Apertium también tienen formas con apóstrofe (*l'autor*, *l'inici*).
- Plurales de lemas que Softcatalà numera (*casos*, *nits*, *claus*, *ordres*).
- *m'ho*, *t'ho*, *s'ho* y otras formas del suplemento que se perdían si la palabra ya existía.
- Glosas de Apertium con las palabras pegadas («zarzaparrilladeEspaña»).
- Traducciones válidas solo de español a catalán: se sustituyen si hay una correcta (*barana*: «barandilla», no «baranda»).
- Se muestran todas las traducciones de Apertium, no solo la primera, y se usan también sus pronombres, preposiciones, conjunciones e interjecciones (*quelcom*, *envers*, *oh*).
- Las variantes sin acento ya no abren palabras distintas (*vénguin* no es de *vendre*).
- Los nombres comunes y adjetivos ya no reciben `n'`, ni los plurales `l'`.
- *sobte* ya no se traduce como «susto».
- Los verbos con muchas formas ya no se cortan a 400.

### Cambiado
- La entrada empieza por la categoría y el género, abreviados en español (*v.*, *m.*, *adj.*, *n. pr.*), y la traducción; la definición en catalán va debajo, en pequeño. Se quitan la transcripción fonética y los restos de marcas de Wikcionario.
- El pipeline funciona desde un clon limpio, sin rutas fijas, y da siempre el mismo resultado.
- El pipeline escribe él mismo el libro, sin pyglossary, y está preparado para compilarlo con kindling en lugar de KindleGen, que descartaba las formas de los verbos más conjugados. La compilación se verificó el 31-12-2026 en el commit `8453f41`, sin formas perdidas; falta probarla en un Kindle real.
- FreeDict cat-spa pasa de la edición 2025.11.23 a la 2026.12.07, ahora bajo CC BY-SA 4.0, y la morfología de Softcatalà a la versión de diciembre de 2026.

## [1.0.0] - 2026-08-25

Primera versión pública.

### Añadido
- Diccionario catalán→español compilado para Kindle (`.mobi`, 6,3 MB): 54.578 lemas, ~1.100.000 formas indexadas.
- Conjugación verbal completa para ~6.300 verbos (presente, imperfecto, futuro, condicional, subjuntivo, participio, gerundio) vía morfología de Softcatalà.
- Elisión con apóstrofe por categoría gramatical: verbos reciben clíticos `l' d' n' s' m' t'`; nombres solo artículo `l'`.
- Tolerancia a acentos bidireccional validada contra las formas reales del diccionario Softcatalà.
- Contracciones (`del`, `dels`, `al`, `als`, `pel`, `pels`, `cal`) y pronombres débiles (`hi`, `ho`, `en`, `ne`) con sus combinaciones clíticas.
- Fusión filtrada del diccionario bilingüe Apertium spa-cat (+27.368 lemas técnicos/cultos).
- Pipeline reproducible (`pipeline/build.py`) con verificación programática del formato diccionario (EXTH: REF008000, ca→es).
- Validación sobre tres obras reales (moderna y clásicas) documentada en `docs/validacion.md`.

[1.1.0]: https://github.com/iggykimi/catalan-spanish-kindle-dictionary/releases/tag/v1.1.0
[1.0.0]: https://github.com/iggykimi/catalan-spanish-kindle-dictionary/releases/tag/v1.0.0
