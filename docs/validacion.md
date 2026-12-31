# Metodología de validación

La calidad del diccionario no se afirma, se mide. Este documento describe cómo se valida cada versión y los resultados obtenidos.

## Método

1. **Corpus**: se procesa el texto completo de obras en catalán (epub o txt), eliminando etiquetas HTML y material paratextual.
2. **Tokenización idéntica a Kindle**: minúsculas; el apóstrofe (tanto `'` ASCII como `’` U+2019) queda pegado a la palabra (`l'amic` es un token); se separan signos de puntuación.
3. **Lookup simulado**: cada token se busca contra el índice completo de formas del diccionario (lemas + todas las variantes `idx:iform`). Un token "resuelve" si existe alguna entrada que lo contenga.
4. **Cobertura** = tokens resueltos / tokens totales.

Este método es conservador: cuenta como fallo cualquier token sin entrada, incluidos nombres propios y palabras de otros idiomas dentro del texto.

## Resultados v1.1.0

`python fetch.py --evaluation` descarga los corpus y `python coverage.py` repite la medición. La v1.0.0 se mide sobre el `.mobi` publicado y la v1.1.0, sobre el texto generado, antes de compilar.

| Texto | Tokens | v1.0.0 | v1.1.0 |
|---|---|---|---|
| *Les aventures de Tom Sawyer* — Mark Twain | 73.643 | 91,4 % | 95,9 % (inflado) |
| *La creació d'Eva i altres contes* — Josep Carner | 24.917 | 92,0 % | 95,6 % |
| *Tres anglesos s'esbargeixen* — Jerome K. Jerome | 64.787 | 91,9 % | 95,8 % |
| *El tresor del vell cavaller* — Erckmann-Chatrian | 46.760 | 89,5 % | 94,6 % |
| *L'auca del senyor Esteve* — Santiago Rusiñol | 52.457 | 89,7 % | 92,9 % |
| UD Catalan-AnCora (prensa) | 444.781 | 92,7 % | 95,6 % |
| Las 1.000 palabras más frecuentes de OpenSubtitles | 1.000 | 91,9 % | 97,2 % |
| Las 5.000 más frecuentes | 5.000 | 83,7 % | 90,5 % |

El dato de *Tom Sawyer* está inflado, porque parte del vocabulario propio se eligió leyendo ese texto; los otros libros también se usaron, en menor medida, para medir frecuencias.

En AnCora se comprueba además si la entrada explica el lema anotado de cada palabra con significado: pasa del 81,0 % al 96,4 %.

## Resultados v1.0.0

| Obra | Época | Tokens | Cobertura |
|---|---|---|---|
| *Et vaig donar ulls i vas mirar les tenebres* — Irene Solà (epub) | 2023 | 51.547 | **92,5 %** |
| *L'auca del senyor Esteve* — Santiago Rusiñol (Project Gutenberg) | 1907 | 53.261 | 89,3 % |
| *Arrels mortes* (Project Gutenberg) | 1909 | 14.920 | 76,8 % |

## Análisis de los fallos

- **Prosa moderna (Solà)**: del 7,5 % restante, la mayoría son nombres propios de personajes y topónimos (*Bernadeta*, *Pernales*, *Vic*), fragmentos de diálogo en español (`y`, `los`, `yo`) y vocabulario dialectal muy local.
- **Clásicos**: los fallos dominantes son ortografía pre-normativa anterior a les Normes de Fabra de 1913/1917: `ab` (=amb), `y` (=i), `vehina` (=veïna), `aixís` (=així), enclíticos antiguos (`que'l`, `no's`, `se'n` con grafía antigua). Son formas que ningún diccionario moderno indexa y que solo justificarían una capa histórica específica.

## Verificación estructural

Además de cobertura, cada build verifica programáticamente:

1. Cabecera Palm `BOOK/MOBI`.
2. Registro EXTH presente con:
   - `105 = Dictionaries`
   - `531 = ca`, `532 = es` (idiomas in/out del diccionario)
   - `110 = REF008000` (categoría en tiendas) solo estaba en la v1.0.0: kindling 0.46.4 no lo escribe y no se exige
3. Presencia de `<idx:iform>` en el contenido compilado (muestreo de variantes conocidas: `vaig → anar`, `l'amic → amic`).
4. SHA-256 del artefacto final registrado en el release.

## Limitaciones conocidas

- Los verbos con pronombres detrás (*dir-li*, *mira'l*) se generan con `--enclitics`, pero la opción está desactivada hasta probarla en un Kindle. Sin ella se encuentra el 14,8 % de esas palabras en los libros; con `double`, el 95,6 %.
- La v1.1.0 no se ha probado en un Kindle real.
- Libros con apóstrofe tipográfico U+2019: el Kindle normaliza ambos caracteres en la búsqueda; si apareciera algún fallo atribuible a esto, se puede regenerar el índice duplicando variantes con U+2019.
