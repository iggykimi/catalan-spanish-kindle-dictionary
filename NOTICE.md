# Avisos de licencias y fuentes (NOTICE)

Este proyecto combina datos de terceros. Cada fuente conserva su licencia original; el resultado compilado se distribuye bajo GPL-3.0 en cumplimiento de las licencias share-alike de los datos incorporados.

## 1. FreeDict cat-spa / WikDict

- **Qué aporta**: base bilingüe catalán→español (~27.000 lemas con definición).
- **Origen**: https://freedict.org/ — paquete `cat-spa` (generado por WikDict, https://www.wikdict.com/, a partir de Wiktionary vía DBnary).
- **Edición**: 2026.12.07. La v1.0.0 publicada usó la 2025.11.23, que se distribuía bajo CC BY-SA 3.0.
- **Licencia**: Creative Commons Attribution-ShareAlike 4.0 International (declarada en el propio fichero `.ifo`) y GPL (packaging FreeDict). Ver `COPYING` del paquete original.
- **Autoría**: © 2002-2026 Wiktionary contributors; © 2014-2026 Karl Bartel (WikDict).

## 2. Softcatalà · catalan-dict-tools

- **Qué aporta**: morfología completa del catalán (`diccionari.txt`, ~900.000 formas inflexivas): conjugación verbal, plurales, femeninos.
- **Origen**: https://github.com/Softcatala/catalan-dict-tools — fichero `resultats/lt/diccionari.txt`.
- **Licencia**: dual LGPL 2.1 / GPL 2 (según README del proyecto). Este derivado se distribuye bajo GPL-3.0.

## 3. Apertium spa-cat

- **Qué aporta**: pares bilingües adicionales español↔catalán (vocabulario técnico y culto, ~27.000 entradas tras filtrado).
- **Origen**: https://github.com/apertium/apertium-spa-cat — fichero `apertium-spa-cat.spa-cat.metadix`.
- **Licencia**: GPL 2 (fichero `COPYING` del repositorio).

## 4. Corpus de evaluación (no incluidos en el diccionario)

- **UD Catalan-AnCora** — https://github.com/UniversalDependencies/UD_Catalan-AnCora — CC BY 4.0. Sirve para medir; `pipeline/data/priority.tsv` cita recuentos de frecuencia obtenidos de él.
- **FrequencyWords (OpenSubtitles 2018)** — https://github.com/hermitdave/FrequencyWords — CC BY-SA 4.0. Solo para medir.
- **Project Gutenberg** — textos catalanes en dominio público en EE. UU. Solo para medir.

## 5. Herramientas de compilación (no redistribuidas)

- **kindling 0.46.4** — https://github.com/open-greek/kindling — MIT. Compilador del `.mobi`, verificado el 31-12-2026; no se incluye en este repo.
- **Amazon KindleGen v2.9** y **pyglossary** (GPL-3.0) — se usaron para compilar la v1.0.0 publicada. Este proyecto no está afiliado a Amazon.

## 6. Imágenes

- `docs/img/kindle-paperwhite.jpg`: recorte de «Amazon Kindle Paperwhite 5 Eleventh Generation (C2V2L3) 6-inch e-reader», de WrS.tm.pl, publicada en dominio público en Wikimedia Commons: https://commons.wikimedia.org/wiki/File:Amazon_Kindle_Paperwhite_5_Eleventh_Generation_(C2V2L3)_6-inch_e-reader.jpg
- `pipeline/data/cover.jpg`: portada, obra propia, GPL-3.0. Se genera con `docs/img/make_cover.py`.
- `docs/img/lookup-light.svg`, `docs/img/lookup-dark.svg`, `docs/img/cobertura-light.svg` y `docs/img/cobertura-dark.svg`: obra propia, GPL-3.0 como el resto del proyecto. Se generan con `docs/img/make_figures.py`. El texto catalán de la pantalla de ejemplo es original, escrito para la figura.

## Suplemento manual

`pipeline/data/supplement.tsv` (contracciones, pronombres débiles y lemas puntuales) y `pipeline/data/vocabulary.tsv` (369 filas de vocabulario, sentidos y marcas regionales) son texto propio, escrito para este proyecto, y se publican bajo la misma GPL-3.0. No contienen definiciones copiadas de otros diccionarios.
