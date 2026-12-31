#!/usr/bin/env python3
"""Build a Catalan-Spanish Kindle dictionary (.mobi).

Pipeline stages:
  1. morphology   - load lemma->forms map from the Softcatala dictionary
  2. base         - read the FreeDict cat-spa StarDict
  3. supplements  - contractions, weak pronouns, gap-filling lemmas
  4. apertium     - add the Apertium spa-cat pairs the base lacks
  5. inflections  - attach Softcatala inflected forms as lookup variants
  6. elisions     - apostrophe clitic variants per part of speech
  7. accents      - the same forms typed without accents
  8. mobi         - compile with kindlegen, then validate the compiled file

Usage:
  python fetch.py                     # once: download and verify the sources
  python build.py --stage text        # stages 1-7, no compiler needed
  python build.py --kindlegen PATH    # full pipeline
  python build.py --stage mobi --kindlegen PATH
"""

from __future__ import annotations

import argparse
import collections
import gzip
import pathlib
import re
import shutil
import struct
import subprocess
import sys
import tarfile
import unicodedata
from dataclasses import dataclass

import validate
from fetch import DEFAULT_WORK, source_path
from mobi import Entry

VERSION = "1.1.0-dev"
DICT_TITLE = f"Catala-Espanyol Kindle Dictionary v{VERSION}"
BOOK_ID = "catalan-spanish-kindle-dictionary"
SOURCE_LANG, TARGET_LANG = "ca", "es"

VOWELS = set("aeiouàáèéíìòóúüïAEIOUÀÁÈÉÍÌÒÓÚÜÏhH")
VERB_ELISIONS = ("l'", "d'", "n'", "s'", "m'", "t'")
SINGULAR_ELISIONS = ("l'", "d'")
# n'Antoni (personal article) and, in old prose, n'el, n'aquell (en el, en aquell)
NAME_ELISIONS = ("l'", "d'", "n'")
PLURAL_ELISIONS = ("d'",)
# Apertium parts of speech that are used, and how they are shown
POS_LABEL = {
    "n": "nom",
    "adj": "adjectiu",
    "vblex": "verb",
    "vbmod": "verb",
    "vbser": "verb",
    "vbhaver": "verb",
    "adv": "adverbi",
    "preadv": "adverbi",
    "prn": "pronom",
    "rel": "pronom relatiu",
    "det": "determinant",
    "num": "numeral",
    "pr": "preposició",
    "cnjadv": "conjunció",
    "cnjcoo": "conjunció",
    "cnjsub": "conjunció",
    "ij": "interjecció",
}


def grammar(tag: str, text: str) -> str:
    return f'<div><font class="grammar" color="green">{tag}</font></div>{text}'


# --- Stage 1: morphology -----------------------------------------------------
@dataclass
class Morphology:
    by_lemma: dict[str, dict[str, set[str]]]  # lemma -> form -> part-of-speech tags
    words: set[str]

    def forms(self, headword: str) -> dict[str, set[str]]:
        lemma = headword.lower()
        return self.by_lemma.get(lemma.removesuffix("-se")) or self.by_lemma.get(lemma) or {}


def load_morphology(path: pathlib.Path) -> Morphology:
    print("[morphology] loading", path.name)
    by_lemma: dict[str, dict[str, set[str]]] = collections.defaultdict(lambda: collections.defaultdict(set))
    words = set()
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            form, lemma, tag = line.split()
            if "'" in form or len(form) < 2:
                continue
            # Homographs are numbered in the source: cas_1, nit_2
            by_lemma[re.sub(r"_\d+$", "", lemma).lower()][form].add(tag)
            words.add(form)
    print(f"[morphology] {len(by_lemma)} lemmas, {len(words)} word forms")
    return Morphology(by_lemma, words)


# --- Stage 2: base bilingual -------------------------------------------------
def load_base(path: pathlib.Path) -> list[Entry]:
    print("[base] loading", path.name)
    with tarfile.open(path) as tar:
        members = {pathlib.PurePosixPath(m.name).name: m for m in tar.getmembers() if m.isfile()}
        index = gzip.decompress(tar.extractfile(members["cat-spa.idx.gz"]).read())
        text = tar.extractfile(members["cat-spa.dict"]).read()
    entries = []
    at = 0
    while at < len(index):
        end = index.index(b"\0", at)
        offset, size = struct.unpack_from(">2I", index, end + 1)
        entries.append(Entry(index[at:end].decode("utf-8"), [], text[offset : offset + size].decode("utf-8")))
        at = end + 9
    print(f"[base] {len(entries)} entries")
    return entries


# --- Stage 3: manual supplement ----------------------------------------------
SUPPLEMENT = [
    ("hi", ["n'hi", "l'hi", "m'hi", "t'hi", "s'hi"], ("pronom", "(locatiu) allí, ahí; hi ha: hay")),
    ("ho", ["l'ho", "m'ho", "t'ho", "s'ho", "n'ho"], ("pronom", "(neutre) lo; ho sé: lo sé")),
    ("en", ["n'en", "l'en", "m'en", "t'en", "s'en"], ("prep/pronom", "de, en; (pron.) de ello")),
    ("se", ["se'n", "s'en"], ("pronom", "se (reflexivo); se'n va: se va")),
    ("es", [], ("pronom", "se (reflexivo)")),
    ("ben", [], ("adverbi", "bien, muy")),
    ("prop", [], ("adverbi", "cerca; de prop: de cerca")),
    ("sobte", [], ("locució adverbial", "de sobte: de repente")),
    ("dintre", ["endintre"], ("adverbi", "dentro")),
    ("enmig", [], ("adverbi", "en medio (de)")),
    ("mas", ["masos", "masia", "masies"], ("nom masculí", "masía, casa de campo catalana")),
    ("del", [], ("contracció", "de + el")),
    ("dels", [], ("contracció", "de + els")),
    ("al", [], ("contracció", "a + el")),
    ("als", [], ("contracció", "a + els")),
    ("pel", [], ("contracció", "per + el")),
    ("pels", [], ("contracció", "per + els")),
    ("cal", [], ("verb", "hay que (cal fer: hay que hacer); ca l'Joan: casa de Joan")),
    ("lo", ["los"], ("article/pronom", "artículo masculino arcaico/regional; neutro: lo més")),
]

GAP_LEMMAS = {
    "buscar": ("verb", "buscar"),
    "exclamar": ("verb", "exclamar, decir con exclamación"),
    "toro": ("nom masculí", "toro"),
    "mirallet": ("nom masculí", "espejito (diminutivo de mirall)"),
}


def apply_supplement(entries: list[Entry]) -> None:
    by_head = {entry.headword.lower(): entry for entry in reversed(entries)}
    for head, variants, (tag, gloss) in SUPPLEMENT:
        if head in by_head:
            by_head[head].forms.extend(variants)
        else:
            entries.append(Entry(head, list(variants), grammar(tag, gloss)))
    for lemma, (tag, gloss) in GAP_LEMMAS.items():
        if lemma not in by_head:
            entries.append(Entry(lemma, [], grammar(tag, gloss)))
    print(f"[supplement] total entries now {len(entries)}")


# --- Stage 4: Apertium merge --------------------------------------------------
def parse_apertium(metadix_text: str) -> list[tuple[str, list[str], str, bool]]:
    """(Catalan, Catalan tags, Spanish, valid when translating from Catalan) per pair."""
    main = re.sub(r"<!--.*?-->", "", metadix_text[metadix_text.find('<section id="main"') :], flags=re.S)
    pair_re = re.compile(r"<p>\s*<l>(.*?)</l>\s*<r>(.*?)</r>\s*</p>", re.S)

    def words(markup: str) -> str:
        return " ".join(re.sub(r"<[^>]+>", "", re.sub(r"<b\s*/>", " ", markup)).split())

    pairs = []
    for attributes, body in re.findall(r"<e\b([^>]*)>(.*?)</e>", main, re.S):
        if match := pair_re.search(body):
            spanish, catalan = words(match[1]), words(match[2])
            if spanish and catalan:
                tags = re.findall(r'<s n="([^"]+)"', match[2])
                pairs.append((catalan, tags, spanish, 'r="LR"' not in attributes))
    return pairs


def apply_apertium(entries: list[Entry], path: pathlib.Path, words: set[str]) -> None:
    print("[apertium] parsing", path.name)
    heads = {entry.headword.lower() for entry in entries}
    # word -> label -> translations, each marked as valid from Catalan or not
    found: dict[str, dict[str, dict[str, bool]]] = {}
    for catalan, tags, spanish, from_catalan in parse_apertium(path.read_text(encoding="utf-8")):
        word = catalan.lower()
        label = next((POS_LABEL[tag] for tag in tags if tag in POS_LABEL), None)
        if not label or "np" in tags or "top" in tags or word in heads:
            continue
        if " " in word or len(word) < 2 or word not in words:
            continue
        translations = found.setdefault(word, {}).setdefault(label, {})
        translations[spanish] = translations.get(spanish, False) or from_catalan
    only_from_spanish = []
    for word, by_label in found.items():
        # A pair marked LR only translates from Spanish: used when there is nothing else
        has_valid = any(valid for translations in by_label.values() for valid in translations.values())
        if not has_valid:
            only_from_spanish.append(word)
        for label, translations in by_label.items():
            shown = [spanish for spanish, valid in translations.items() if valid or not has_valid]
            if shown:
                entries.append(Entry(word, [], grammar(label, ", ".join(shown))))
    print(f"[apertium] {len(found)} new words")
    print(f"[apertium] {len(only_from_spanish)} only have a Spanish->Catalan pair: {', '.join(only_from_spanish)}")


# --- Stage 5: inflection variants -------------------------------------------
def apply_inflections(entries: list[Entry], morphology: Morphology) -> None:
    for entry in entries:
        entry.forms.extend(sorted(morphology.forms(entry.headword)))
    print("[inflections] done")


# --- Stage 6: apostrophe elisions --------------------------------------------
def elisions(tag: str) -> tuple[str, ...]:
    if tag.startswith("V"):
        return VERB_ELISIONS
    if tag.startswith(("NP", "D", "P")):
        return NAME_ELISIONS
    number = tag[3:4] if tag.startswith("N") else tag[4:5]
    return PLURAL_ELISIONS if number == "P" else SINGULAR_ELISIONS


def apply_elisions(entries: list[Entry], morphology: Morphology) -> None:
    for entry in entries:
        tags_of = morphology.forms(entry.headword)
        default = {"V" if ">verb<" in entry.body else "N"}
        for form in [entry.headword, *entry.forms]:
            if "'" in form or form[0] not in VOWELS:
                continue
            prefixes = {prefix for tag in tags_of.get(form, default) for prefix in elisions(tag)}
            entry.forms.extend(prefix + form for prefix in VERB_ELISIONS if prefix in prefixes)
    print("[elisions] done")


# --- Stage 7: accents ---------------------------------------------------------
def strip_accents(word: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", word) if unicodedata.category(c) != "Mn")


def apply_accents(entries: list[Entry], words: set[str]) -> None:
    """Old spellings and accents left out. Skipped when the result is another word: mà, ma."""
    known = {word.lower() for word in words}
    for entry in entries:
        for form in [entry.headword, *entry.forms]:
            bare = strip_accents(form.lower())
            if "'" not in form and len(form) > 2 and bare != form.lower() and bare not in known:
                entry.forms.append(bare)
    print("[accents] done")


def drop_repeated_forms(entries: list[Entry]) -> None:
    for entry in entries:
        seen = {entry.headword.lower()}
        entry.forms = [f for f in entry.forms if not (f.lower() in seen or seen.add(f.lower()))]
    print(f"[forms] {len(entries)} entries, {sum(len(e.forms) for e in entries)} forms")


# --- Stage 8: compile ----------------------------------------------------------
def write_tabfile(entries: list[Entry], path: pathlib.Path) -> None:
    """One line per entry, `headword|form|form<TAB>html`, escaped as pyglossary expects."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        for entry in entries:
            text = entry.body.replace("\\", "\\\\").replace("\n", "\\n").replace("\t", "\\t")
            fh.write("|".join([entry.headword, *entry.forms]) + "\t" + text + "\n")
    print(f"[tabfile] wrote {path.name} ({path.stat().st_size:,} bytes)")


def run_pyglossary(src: pathlib.Path, dst_dir: pathlib.Path) -> pathlib.Path:
    if dst_dir.exists():
        shutil.rmtree(dst_dir)
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pyglossary",
            str(src),
            str(dst_dir),
            "--read-format=Tabfile",
            "--write-format=Mobi",
            "--source-lang",
            SOURCE_LANG,
            "--target-lang",
            TARGET_LANG,
            "--no-interactive",
        ],
        check=True,
    )
    return dst_dir / "OEBPS"


def patch_opf(oebps: pathlib.Path) -> None:
    opf = oebps / "content.opf"
    txt = opf.read_text(encoding="utf-8")
    txt = re.sub(r"<dc:Title>.*?</dc:Title>", f"<dc:Title>{DICT_TITLE}</dc:Title>", txt, flags=re.S)
    # pyglossary writes a random identifier, which would make every build differ
    txt = re.sub(r'(<dc:Identifier id="uid">).*?(</dc:Identifier>)', rf"\g<1>{BOOK_ID}\g<2>", txt)
    with open(opf, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(txt)


def run_kindlegen(kindlegen: pathlib.Path, oebps: pathlib.Path, out: pathlib.Path) -> None:
    proc = subprocess.run(
        [str(kindlegen), str(oebps / "content.opf"), "-gen_ff_mobi7", "-dont_append_source", "-o", out.name],
        cwd=str(oebps.parent),
        capture_output=True,
        text=True,
    )
    # kindlegen writes -o next to the source .opf, and exits 1 when it compiles with
    # warnings. Some of those warnings mean lost data: validate.py decides on the result.
    produced = oebps / out.name
    if proc.returncode not in (0, 1) or not produced.exists():
        print(proc.stdout[-3000:])
        sys.exit(f"kindlegen failed with exit code {proc.returncode}")
    shutil.move(str(produced), str(out))
    print(f"[kindlegen] built {out} (exit {proc.returncode})")


# --- Main -----------------------------------------------------------------------
def generate(work: pathlib.Path) -> list[Entry]:
    morphology = load_morphology(source_path(work, "softcatala"))
    entries = load_base(source_path(work, "freedict"))
    apply_supplement(entries)
    apply_apertium(entries, source_path(work, "apertium"), morphology.words)
    apply_inflections(entries, morphology)
    apply_elisions(entries, morphology)
    apply_accents(entries, morphology.words)
    drop_repeated_forms(entries)
    return entries


def compile_mobi(kindlegen: pathlib.Path, tabfile: pathlib.Path, out: pathlib.Path) -> None:
    oebps = run_pyglossary(tabfile, out.parent / "build")
    patch_opf(oebps)
    run_kindlegen(kindlegen, oebps, out)
    if not validate.check(out, tabfile):
        sys.exit(f"{out} is not fit to publish")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stage", choices=["all", "text", "mobi"], default="all")
    ap.add_argument("--work", type=pathlib.Path, default=DEFAULT_WORK)
    ap.add_argument("--kindlegen", type=pathlib.Path, help="path of the KindleGen 2.9 executable")
    args = ap.parse_args()
    if args.stage != "text" and not args.kindlegen:
        ap.error("compiling needs --kindlegen; --stage text does not")

    out_dir = args.work / "out"
    tabfile = out_dir / f"catalan-spanish-v{VERSION}.txt"
    if args.stage != "mobi":
        write_tabfile(generate(args.work), tabfile)
    if args.stage != "text":
        compile_mobi(args.kindlegen, tabfile, out_dir / f"catalan-spanish-dictionary-v{VERSION}.mobi")


if __name__ == "__main__":
    main()
