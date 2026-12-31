# Diccionario catalán-español gratis para Kindle

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/img/lookup-dark.svg">
    <img alt="Pantalla esquemática de un Kindle: al mantener pulsada «vaig» en un texto catalán aparece que forma el pasado (vaig dir: dije) y que es forma de anar: ir, andar" src="docs/img/lookup-light.svg" width="760">
  </picture>
</p>

<p align="center">
  <a href="../../releases/latest"><img src="https://img.shields.io/github/v/release/iggykimi/catalan-spanish-kindle-dictionary?label=descargar&sort=semver"></a>
  &nbsp;
  <a href="LICENSE"><img src="https://img.shields.io/badge/licencia-GPL--3.0-blue.svg"></a>
  &nbsp;
  <img src="https://img.shields.io/badge/formato-diccionario%20Kindle%20(.mobi)-orange">
  &nbsp;
  <img src="https://img.shields.io/badge/catal%C3%A0%E2%86%92espa%C3%B1ol-65.608_entradas-green">
</p>

Mantén pulsada una palabra en un libro en catalán para ver su traducción al español sin salir de la lectura. Si pulsas *vaig*, por ejemplo, ves que forma el pasado (*vaig dir*: «dije») y que es una forma de *anar*: «ir, andar». El diccionario incluye 65.608 entradas y 1,4 millones de formas: reconoce conjugaciones, plurales y formas con apóstrofo como *l’amic*.

**En català.** Diccionari català-castellà gratuït per a Kindle. Descarrega el fitxer MOBI i instal·la’l per USB.

> **In English.** A free Catalan → Spanish dictionary for Kindle e-readers: 65,608 entries and about 1.4 million inflected forms, so a long-press on any conjugated verb, plural or apostrophe contraction (`l'amic`, `s'ha`) lands on the right entry. A Python pipeline merges three open sources (FreeDict, Softcatalà, Apertium), generates the inflections and checks the Kindle dictionary format after every build. Coverage is measured token by token on real books ([method](docs/validacion.md)).

## Descarga e instalación en 4 pasos

1. Descarga el archivo: [catalan-spanish-dictionary-v1.1.0.mobi](../../releases/latest/download/catalan-spanish-dictionary-v1.1.0.mobi)
2. Conecta el Kindle al ordenador con el cable USB.
3. Copia el `.mobi` dentro de la carpeta `documents\dictionaries\` del Kindle (si no existe, créala).
4. Expulsa con seguridad y actívalo en el Kindle: *Configuración → Opciones de dispositivo → Idioma y diccionarios → Diccionarios → Catalán*.

Pensado para lectores Kindle (Paperwhite, Oasis, Scribe, Basic…). La v1.1.0 todavía no se ha probado en un Kindle real. KOReader usa otro formato de diccionario, StarDict, que está pendiente.

<p align="center">
  <img src="docs/img/kindle-paperwhite.jpg" alt="Kindle Paperwhite de 11.ª generación" width="420"><br>
  <sub>Kindle Paperwhite 5. Foto: WrS.tm.pl, <a href="https://commons.wikimedia.org/wiki/File:Amazon_Kindle_Paperwhite_5_Eleventh_Generation_(C2V2L3)_6-inch_e-reader.jpg">Wikimedia Commons</a>, dominio público.</sub>
</p>

### Comprobación rápida

Abre un libro en catalán, mantén pulsada una palabra:

| Si pulsas... | Verás... |
|---|---|
| `vaig` | forma el pasado; forma de *anar*: ir, andar |
| `tinc`, `tingut` | *tenir*: tener |
| `parlaven` | *parlar*: hablar |
| `l'amic` | *amic*: amigo |
| `sota` | bajo, debajo de |

---|---|
| `vaig`, `vam`, `anem` | anar (ir) |
| `sóc`, `eren` | ser |
| `tinc`, `tingut` | tenir |
| `parlaven`, `dient` | parlar, dir |
| `l'amic`, `s'ha` | amic, haver |

---

## Qué incluye

- Conjugaciones completas: cualquier forma verbal (`tindria`, `havent`, `parlessin`) salta al infinitivo traducido.
- Plurales y femeninos: `nen → nens/nena`, `casa → cases`.
- Apóstrofes por categoría gramatical: los nombres reciben el artículo (`l'amic`), los verbos todos los clíticos (`s'ha`, `m'anava`).
- Acentos en ambas direcciones: da igual pulsar `bestia` que `bèstia`.
- Palabras ambiguas: una sola entrada explica todas las lecturas (`empreses`: *empresa* y *emprendre*).
- Locuciones (`a l'inrevés`), nombres propios que cambian (`Hongria`: «Hungría») y diminutivos, superlativos y adverbios regulares (`estoneta`: «dim. de *estona*»).
- Contracciones y pronombres débiles: `del`, `pels`, `hi`, `ho`, `en`, `ne`, `cal`.

## Fuentes de datos

El diccionario combina tres proyectos libres; cada uno aporta lo que el otro no tiene:

| Fuente | Aporta | Licencia |
|---|---|---|
| [FreeDict / WikDict](https://freedict.org/) | Base bilingüe ca-es (27.000 lemas) | CC BY-SA 4.0 / GPL |
| [Softcatalà · catalan-dict-tools](https://github.com/Softcatala/catalan-dict-tools) | Morfología catalana (~900.000 formas) | LGPL 2.1 / GPL 2 |
| [Apertium spa-cat](https://github.com/apertium/apertium-spa-cat) | Vocabulario técnico y culto, locuciones y nombres propios | GPL 2 |

Además incluye un vocabulario propio de 369 filas ([`vocabulary.tsv`](pipeline/data/vocabulary.tsv)), que ningún catalanohablante ha revisado todavía; conviene tomar con cautela sobre todo las marcas regionales (*val.*, *bal.*).

Detalles completos en [NOTICE.md](NOTICE.md).

## Validación

Porcentaje de palabras del texto que encuentran una entrada, simulando la búsqueda del Kindle ([metodología](docs/validacion.md)). La v1.0.0 se mide sobre el `.mobi` publicado y la v1.1.0, sobre el texto a partir del que se compila.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/cobertura-dark.svg">
  <img alt="Cobertura de la v1.1.0 sobre obras reales: entre el 92,9 % y el 95,8 %" src="docs/img/cobertura-light.svg">
</picture>

| Texto | v1.0.0 | v1.1.0 |
|---|---|---|
| Cuatro libros de Project Gutenberg | 89,5-92,0 % | 92,9-95,8 % |
| Prensa (UD Catalan-AnCora, 444.781 palabras) | 92,7 % | 95,6 % |
| De ellas, la entrada explica la palabra correcta | 81,0 % | 96,4 % |

Los fallos son sobre todo nombres propios, verbos con pronombres detrás (`dir-li`), que todavía no están activados, y ortografía anterior a Fabra (`ab`, `y`, `vehina`).

## Para desarrolladores

Todo el proceso está automatizado en [`pipeline/build.py`](pipeline/build.py): cruza las fuentes, genera las variantes morfológicas, compila el `.mobi` y lo vuelve a leer para comprobar que no se ha perdido nada. Las fuentes están fijadas por versión y SHA-256 en [`pipeline/sources.lock.json`](pipeline/sources.lock.json).

```bash
cd pipeline
python fetch.py                                      # descarga y verifica las fuentes
python build.py                                      # genera el diccionario sin compilar
python build.py --kindling RUTA/kindling-cli.exe     # genera, compila y valida
python build.py --enclitics double                   # añade dir-li, mira'l, anar-se'n (sin probar en Kindle)
python validate.py diccionario.mobi work/out/*.txt   # compara un .mobi con su texto de origen
python fetch.py --evaluation                         # corpus públicos para medir
python coverage.py diccionario.mobi                  # cobertura sobre esos corpus
```

Los tests se ejecutan con `pip install -r pipeline/requirements-dev.txt` y `python -m pytest`. Todo lo generado queda en `pipeline/work/`, fuera de git.

Requisitos: Python 3.10+, sin más dependencias, y un compilador. El pipeline está preparado para [kindling 0.46.4](https://github.com/open-greek/kindling/releases/tag/v0.46.4) (MIT), cuyo SHA-256 comprueba antes de ejecutarlo. Se compiló por primera vez el 31-12-2026, en el commit `8453f41`: 56.590 entradas, 1.380.819 formas y ninguna perdida al volver a leer el `.mobi` (32,5 MB). **Todavía no se ha probado en un Kindle real.** La v1.0.0 se compiló con KindleGen, que descarta sin fallar las formas de las palabras que tienen más de unas 255. El método es agnóstico al contenido: sirve para construir diccionarios para otros pares de idiomas combinando un StarDict bilingüe libre + un diccionario morfológico del idioma origen.

## Preguntas frecuentes

- **¿Funciona en la app de Kindle para móvil u ordenador?** No: las apps de Kindle no permiten diccionarios propios. Solo en lectores Kindle físicos.
- **¿Existe la dirección inversa (español → catalán)?** De momento no. El pipeline es agnóstico al par de idiomas: si alguien aporta la base morfológica inversa, se puede construir.
- **¿Por qué hay palabras que no se resuelven?** Son sobre todo nombres propios, verbos con pronombres detrás (`dir-li`) y, en clásicos, ortografía anterior a Fabra (`ab`, `y`, `vehina`). Detalle y cifras en [validación](docs/validacion.md).
- **¿Consume batería o espacio?** Es un archivo estático de unas decenas de MB: el Kindle solo lo consulta al mantener pulsada una palabra.

## Contribuir

- ¿Una palabra no resuelve? Abre una issue con la palabra y la frase; los huecos reales entran en el suplemento.
- Correcciones de traducciones (provienen de Wiktionary/Apertium) o nuevas fuentes bilingües libres.
- Otros idiomas: si haces fork para otro par, compártelo.

## Licencia

Código y obra resultante bajo [GPL-3.0](LICENSE). Los datos incorporados conservan sus licencias originales ([NOTICE.md](NOTICE.md)). Proyecto independiente, sin afiliación con Amazon.
