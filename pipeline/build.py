#!/usr/bin/env python3
"""Build a Catalan-Spanish Kindle dictionary (.mobi).

Pipeline stages:
  1. morphology   - load lemma->forms map from the Softcatala dictionary
  2. base         - read the FreeDict cat-spa StarDict
  3. inflections  - attach Softcatala inflected forms as lookup variants
  4. elisions     - apostrophe clitic variants per part of speech
  5. accents      - bidirectional accented/unaccented pairs
  6. supplements  - contractions, weak pronouns, gap-filling lemmas
  7. apertium     - merge filtered Apertium spa-cat bilingual pairs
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

import validate
from fetch import DEFAULT_WORK, source_path

VERSION = "1.1.0-dev"
DICT_TITLE = f"Catala-Espanyol Kindle Dictionary v{VERSION}"
BOOK_ID = "catalan-spanish-kindle-dictionary"
SOURCE_LANG, TARGET_LANG = "ca", "es"

VOWELS = set("aeiouàáèéíìòóúüïAEIOUÀÁÈÉÍÌÒÓÚÜÏhH")
VERB_ELISIONS = ["l'", "d'", "n'", "s'", "m'", "t'"]
NOUN_ELISIONS = ["l'", "d'", "n'"]
POS_LABEL = {
    "n": "nom",
    "adj": "adjectiu",
    "vblex": "verb",
    "vbmod": "verb",
    "vbser": "verb",
    "vbhaver": "verb",
    "adv": "adverbi",
    "preadv": "adverbi",
}
CONTENT_POS = set(POS_LABEL)


def grammar(tag: str, text: str) -> str:
    return f'<div><font class="grammar" color="green">{tag}</font></div>{text}'


# --- Stage 1: morphology -----------------------------------------------------
def load_morphology(path: pathlib.Path) -> tuple[dict[str, set[str]], set[str]]:
    print("[morphology] loading", path.name)
    lemma_forms: dict[str, set[str]] = collections.defaultdict(set)
    with open(path, encoding="utf-8", errors="ignore") as fh:
        for line in fh:
            parts = line.split()
            if len(parts) >= 2 and "'" not in parts[0] and 1 < len(parts[0]) <= 25:
                lemma_forms[parts[1].lower()].add(parts[0])
    forms = set()
    for s in lemma_forms.values():
        forms |= s
    print(f"[morphology] {len(lemma_forms)} lemmas, {len(forms)} word forms")
    return lemma_forms, forms


# --- Stage 2: base bilingual -------------------------------------------------
def load_base(path: pathlib.Path) -> list[list]:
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
        entries.append([index[at:end].decode("utf-8"), [], text[offset : offset + size].decode("utf-8")])
        at = end + 9
    print(f"[base] {len(entries)} entries")
    return entries


# --- Stage 3: inflection variants -------------------------------------------
def apply_inflections(entries: list[list], lemma_forms: dict[str, set[str]]) -> None:
    added = 0
    for ent in entries:
        head, variants, _ = ent
        if " " in head or len(head) < 2:
            continue
        key = head[:-3].lower() if head.endswith("-se") else head.lower()
        forms = lemma_forms.get(key) or lemma_forms.get(head.lower())
        if not forms:
            continue
        exist = {f.lower() for f in [head] + variants}
        extra = sorted(
            f
            for f in forms
            if f.lower() != head.lower() and " " not in f and 1 < len(f) <= 25 and f.lower() not in exist
        )[:400]
        if extra:
            ent[1] = variants + extra
            added += len(extra)
    print(f"[inflections] {added} variants")


# --- Stage 4: apostrophe elisions --------------------------------------------
def apply_elisions(entries: list[list]) -> int:
    added = 0
    for ent in entries:
        head, variants, defi = ent
        prefixes = VERB_ELISIONS if ">verb<" in defi else NOUN_ELISIONS
        all_forms = [head] + variants
        existing = {f.lower() for f in all_forms}
        by_prefix: dict[str, list[str]] = collections.defaultdict(list)
        seen: set[str] = set()
        for form in all_forms:
            if not form or "'" in form or len(form) > 14 or form[0] not in VOWELS:
                continue
            for p in prefixes:
                cand = p + form
                cl = cand.lower()
                if cl not in existing and cl not in seen and len(cand) <= 25:
                    seen.add(cl)
                    by_prefix[p].append(cand)
        fair: list[str] = []
        while len(fair) < 400:
            progressed = False
            for p in VERB_ELISIONS:
                bucket = by_prefix.get(p)
                if bucket:
                    fair.append(bucket.pop(0))
                    progressed = True
                    if len(fair) >= 400:
                        break
            if not progressed:
                break
        if fair:
            ent[1] = variants + fair
            added += len(fair)
    print(f"[elisions] {added} variants")
    return added


# --- Stage 5: accents ---------------------------------------------------------
def apply_accents(entries: list[list], soft_forms: set[str]) -> None:
    import unicodedata

    def strip_accents(s: str) -> str:
        return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")

    strip_map: dict[str, set[str]] = {}
    for w in soft_forms:
        s = strip_accents(w)
        if s != w:
            strip_map.setdefault(s, set()).add(w)

    added = 0
    for head, variants, _ in entries:
        forms = [head] + variants
        exist = {f.lower() for f in forms}
        extra: set[str] = set()
        for form in forms:
            if "'" in form or len(form) > 20 or len(form) < 3:
                continue
            fl = form.lower()
            sa = strip_accents(fl)
            if sa != fl:
                if sa not in exist:
                    extra.add(sa)
            else:
                for cand in sorted(strip_map.get(fl, ())):  # sorted: set order changes per run
                    extra.add(cand)
                    if len(extra) >= 12:
                        break
        extra = {e for e in extra if e.lower() not in exist}
        if extra:
            variants.extend(sorted(extra))
            added += len(extra)
    print(f"[accents] {added} variants")


# --- Stage 6: manual supplement ----------------------------------------------
SUPPLEMENT = [
    ("hi", ["n'hi", "l'hi", "m'hi", "t'hi", "s'hi"], ("pronom", "(locatiu) allí, ahí; hi ha: hay")),
    ("ho", ["l'ho", "m'ho", "t'ho", "s'ho", "n'ho"], ("pronom", "(neutre) lo; ho sé: lo sé")),
    ("en", ["n'en", "l'en", "m'en", "t'en", "s'en"], ("prep/pronom", "de, en; (pron.) de ello")),
    ("se", ["se'n", "s'en"], ("pronom", "se (reflexivo); se'n va: se va")),
    ("es", [], ("pronom", "se (reflexivo)")),
    ("ben", [], ("adverbi", "bien, muy")),
    ("prop", [], ("adverbi", "cerca; de prop: de cerca")),
    ("sobte", ["sobtes"], ("nom masculí", "susto; de sobte: de repente")),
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


def apply_supplement(entries: list[list], lemma_forms: dict[str, set[str]]) -> None:
    heads = {e[0].lower() for e in entries}
    for head, variants, (tag, gloss) in SUPPLEMENT:
        if head in heads:
            continue
        entries.append([head, list(variants), grammar(tag, gloss)])
    for lemma, (tag, gloss) in GAP_LEMMAS.items():
        if lemma in heads:
            continue
        variants = sorted(f for f in lemma_forms.get(lemma, set()) if f.lower() != lemma)[:80]
        entries.append([lemma, variants, grammar(tag, gloss)])
    print(f"[supplement] total entries now {len(entries)}")


# --- Stage 7: Apertium merge --------------------------------------------------
def parse_apertium(metadix_text: str) -> list[tuple[str, list[str], str]]:
    main = metadix_text[metadix_text.find('<section id="main"') :]
    pair_re = re.compile(r"<p>\s*<l>(.*?)</l>\s*<r>(.*?)</r>\s*</p>", re.S)
    par_re = re.compile(r'<par n="[^"]*"\s*/?>')
    tag_re = re.compile(r'<s n="([^"]+)"')

    def side(txt: str) -> tuple[str, list[str]]:
        cleaned = par_re.sub("", txt)
        return re.sub(r"<[^>]+>", "", cleaned).strip(), tag_re.findall(cleaned)

    pairs = []
    for e in re.findall(r"<e[^>]*>(.*?)</e>", main, re.S):
        m = pair_re.search(e)
        if not m:
            continue
        spa_lem, _ = side(m.group(1))
        cat_lem, cat_tags = side(m.group(2))
        if spa_lem and cat_lem:
            pairs.append((cat_lem, cat_tags, spa_lem))
    return pairs


def apply_apertium(
    entries: list[list], path: pathlib.Path, lemma_forms: dict[str, set[str]], soft_forms: set[str]
) -> None:
    print("[apertium] parsing", path.name)
    pairs = parse_apertium(path.read_text(encoding="utf-8", errors="ignore"))
    heads = {e[0].lower() for e in entries}
    added = 0
    seen: set[str] = set()
    for cat_lem, cat_tags, spa_lem in pairs:
        rl = cat_lem.lower()
        pos = next((t for t in cat_tags if t in CONTENT_POS), None)
        if not pos or not rl or rl in heads or rl in seen:
            continue
        if {"np"} & set(cat_tags) or "top" in cat_tags:
            continue
        if " " in cat_lem or len(rl) < 2 or len(rl) > 30 or rl not in soft_forms:
            continue
        seen.add(rl)
        variants = sorted(f for f in lemma_forms.get(rl, set()) if f.lower() != rl)[:100]
        entries.append([cat_lem, variants, grammar(POS_LABEL[pos], spa_lem)])
        added += 1
    print(f"[apertium] {added} new entries")


# --- Stage 8: compile ----------------------------------------------------------
def write_tabfile(entries: list[list], path: pathlib.Path) -> None:
    """One line per entry, `headword|form|form<TAB>html`, escaped as pyglossary expects."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        for head, variants, defi in entries:
            text = defi.replace("\\", "\\\\").replace("\n", "\\n").replace("\t", "\\t")
            fh.write("|".join([head, *variants]) + "\t" + text + "\n")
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
def generate(work: pathlib.Path) -> list[list]:
    lemma_forms, soft_forms = load_morphology(source_path(work, "softcatala"))
    entries = load_base(source_path(work, "freedict"))
    apply_inflections(entries, lemma_forms)
    apply_elisions(entries)
    apply_accents(entries, soft_forms)
    apply_supplement(entries, lemma_forms)
    apply_apertium(entries, source_path(work, "apertium"), lemma_forms, soft_forms)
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
