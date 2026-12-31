#!/usr/bin/env python3
"""Build a Catalan-Spanish Kindle dictionary (.mobi).

Pipeline stages:
  1. morphology   - load lemma->forms map from the Softcatala dictionary
  2. base         - read the FreeDict cat-spa TEI source
  3. supplements  - contractions, weak pronouns, gap-filling lemmas
  4. apertium     - add the Apertium spa-cat words, phrases and names the base lacks,
                    and regular derivatives of what there is
  5. inflections  - attach Softcatala inflected forms as lookup variants
  6. elisions     - apostrophe clitic variants per part of speech
  7. accents      - the same forms typed without accents
  8. merge        - one entry per form, with every word it can belong to
  9. mobi         - compile with kindling, then validate the compiled file

Usage:
  python fetch.py                     # once: download and verify the sources
  python build.py                     # stages 1-8, as a text file
  python build.py --kindling PATH     # all of them
  python build.py --kindling PATH --only anar,estar   # try the compiler on a few words
"""

from __future__ import annotations

import argparse
import collections
import html
import pathlib
import re
import sys
import tarfile
import unicodedata
import xml.etree.ElementTree as ElementTree
from dataclasses import dataclass

import book
import derive
import enclitics
import merge
import supplement
import validate
from fetch import DEFAULT_WORK, source_path
from merge import Block, Sense, Word
from mobi import Entry

VERSION = "1.1.0-dev"
DICT_TITLE = f"Catala-Espanyol Kindle Dictionary v{VERSION}"

SUPPLEMENT = pathlib.Path(__file__).resolve().parent / "data" / "supplement.tsv"
VOWELS = set("aeiouàáèéíìòóúüïAEIOUÀÁÈÉÍÌÒÓÚÜÏhH")
VERB_ELISIONS = ("l'", "d'", "n'", "s'", "m'", "t'")
SINGULAR_ELISIONS = ("l'", "d'")
# n'Antoni (personal article) and, in old prose, n'el, n'aquell (en el, en aquell)
NAME_ELISIONS = ("l'", "d'", "n'")
PLURAL_ELISIONS = ("d'",)
# Label shown in an entry -> first letter of the Softcatalà tag it corresponds to.
# Affixes, acronyms and phrases have none: they never inflect and go last in an entry.
KIND_OF_LABEL = {
    "v.": "V",
    "n.": "N",
    "m.": "N",
    "f.": "N",
    "m. y f.": "N",
    "n. pr.": "N",
    "adj.": "A",
    "adv.": "R",
    "loc. adv.": "R",
    "pron.": "P",
    "pron. rel.": "P",
    "det.": "D",
    "art.": "D",
    "num.": "D",
    "prep.": "S",
    "contr.": "S",
    "conj.": "C",
    "interj.": "I",
    "suf.": "",
    "pref.": "",
    "abr.": "",
    "sigla": "",
    "loc.": "",
    "prov.": "",
}
APERTIUM_LABEL = {
    "n": "n.",
    "adj": "adj.",
    "vblex": "v.",
    "vbmod": "v.",
    "vbser": "v.",
    "vbhaver": "v.",
    "adv": "adv.",
    "preadv": "adv.",
    "prn": "pron.",
    "rel": "pron. rel.",
    "det": "det.",
    "num": "num.",
    "pr": "prep.",
    "cnjadv": "conj.",
    "cnjcoo": "conj.",
    "cnjsub": "conj.",
    "ij": "interj.",
}
FREEDICT_LABEL = {
    "n": "n.",
    "pn": "n. pr.",
    "v": "v.",
    "adj": "adj.",
    "adv": "adv.",
    "pronoun": "pron.",
    "number": "num.",
    "article": "art.",
    "preposition": "prep.",
    "conjunction": "conj.",
    "contraction": "contr.",
    "Interjection": "interj.",
    "suffix": "suf.",
    "prefix": "pref.",
    "abbreviation": "abr.",
    "acronym": "sigla",
    "idiom": "loc.",
    "proverb": "prov.",
    "": "n.",  # one entry, which only declares its gender
}
GENDER_LABEL = {"masc": "m.", "fem": "f.", "neut": "m. y f."}  # "neut" marks the nouns for both


def simple_block(label: str, glosses: list[str]) -> Block:
    return Block(KIND_OF_LABEL[label], label, [Sense(glosses)])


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
def load_base(path: pathlib.Path) -> list[Word]:
    print("[base] loading", path.name)
    with tarfile.open(path) as tar:
        member = next(m for m in tar.getmembers() if m.name.endswith("/cat-spa.tei"))
        root = ElementTree.parse(tar.extractfile(member)).getroot()
    tei = "{http://www.tei-c.org/ns/1.0}"
    words = []
    for entry in root.iter(f"{tei}entry"):
        pos, gender = entry.findtext(f".//{tei}pos", ""), entry.findtext(f".//{tei}gen", "")
        label = FREEDICT_LABEL[pos]
        if label == "n.":
            label = GENDER_LABEL.get(gender, label)
        headword = entry.findtext(f".//{tei}orth")
        senses = [
            Sense(
                list(dict.fromkeys(escape(quote.text) for quote in sense.iterfind(f"{tei}cit/{tei}quote"))),
                [clean_definition(headword, definition.text) for definition in sense.iter(f"{tei}def")],
            )
            for sense in entry.iterfind(f"{tei}sense")
        ]
        words.append(Word(headword, [], [Block(KIND_OF_LABEL[label], label, join_repeated(senses))]))
    print(f"[base] {len(words)} entries")
    return words


def escape(text: str) -> str:
    return html.escape(text, quote=False)


def clean_definition(headword: str, text: str) -> str:
    """Without Wiktionary leftovers: `Canadà [1] (estat)` only says `estat`."""
    text = " ".join(re.sub(r"\[[\d,-]+\]|\[\[|\]\]", " ", text).split())
    if text.startswith(f"{headword} (") and text.endswith(")"):
        text = text[len(headword) + 2 : -1]
    return escape(text)


def join_repeated(senses: list[Sense]) -> list[Sense]:
    """Senses with the same translations become one, with all their definitions."""
    joined: dict[tuple[str, ...], Sense] = {}
    for sense in senses:
        same = joined.setdefault(tuple(sense.glosses), Sense(sense.glosses))
        same.definitions += [text for text in sense.definitions if text not in same.definitions]
    return list(joined.values())


# --- Stage 3: manual supplement ----------------------------------------------
def apply_supplement(entries: list[Word]) -> None:
    by_head = {entry.headword.lower(): entry for entry in reversed(entries)}
    for word in supplement.read_supplement(SUPPLEMENT, KIND_OF_LABEL):
        existing = by_head.get(word.headword.lower())
        translation = word.blocks[0].senses[0].glosses[0]
        if existing and any(translation in sense.glosses for block in existing.blocks for sense in block.senses):
            existing.forms += word.forms
        else:
            entries.append(word)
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


def apply_apertium(entries: list[Word], path: pathlib.Path, words: set[str]) -> None:
    print("[apertium] parsing", path.name)
    kinds: dict[str, set[str]] = collections.defaultdict(set)
    names = set()
    for entry in entries:
        kinds[entry.headword.lower()] |= {block.kind for block in entry.blocks}
        names |= {entry.headword for block in entry.blocks if block.label == "n. pr."}
    # word -> label -> translations, each marked as valid from Catalan or not
    found: dict[str, dict[str, dict[str, bool]]] = {}
    for catalan, tags, spanish, from_catalan in parse_apertium(path.read_text(encoding="utf-8")):
        if "_" in spanish:  # a mark of the Apertium grammar: alguno_negativo
            continue
        if "np" in tags or "top" in tags:
            article = re.compile(r"^(?:[Ll]'|(?:el|la|els|les|los|las) )")
            word, spanish = article.sub("", catalan), article.sub("", spanish)
            # Most names are the same in both languages and would only add noise
            if word == spanish or not from_catalan or word in names or not word[0].isupper():
                continue
            label = "n. pr."
        else:
            word = catalan.lower()
            label = next((APERTIUM_LABEL[tag] for tag in tags if tag in APERTIUM_LABEL), None)
            if not label or len(word) < 2:
                continue
            if word in kinds:  # only a part of speech that the entry lacks: sota, "bajo"
                if not from_catalan or catalan != word or KIND_OF_LABEL[label] in kinds[word]:
                    continue
            elif word not in words:
                # Phrases, and words Softcatalà does not list. Its 1,200 adverbs are made by
                # rule (verdosencament), and what is not lowercase is an acronym.
                if not from_catalan or catalan != word or re.search(r"[/\d]", word):
                    continue
                if label == "adv." and " " not in word:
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
                entries.append(Word(word, [], [simple_block(label, shown)]))
    print(f"[apertium] {len(found)} words added or completed")
    print(f"[apertium] {len(only_from_spanish)} only have a Spanish->Catalan pair: {', '.join(only_from_spanish)}")


def label_genders(entries: list[Word], morphology: Morphology) -> None:
    """Nouns whose source gives no gender take it from Softcatalà."""
    for entry in entries:
        tags = morphology.forms(entry.headword).get(entry.headword, set())
        genders = {tag[2] for tag in tags if tag.startswith("NC")}
        label = {"M": "m.", "F": "f."}.get("".join(genders), "m. y f." if genders else "n.")
        for block in entry.blocks:
            if block.label == "n.":
                block.label = label


# --- Stage 5: inflection variants -------------------------------------------
def apply_inflections(entries: list[Word], morphology: Morphology) -> None:
    for entry in entries:
        entry.forms.extend(sorted(morphology.forms(entry.headword)))
    print("[inflections] done")


def apply_enclitics(entries: list[Word], morphology: Morphology, level: str) -> None:
    for entry in entries:
        if any(block.kind == "V" for block in entry.blocks):
            for form, tags in morphology.forms(entry.headword).items():
                entry.forms.extend(enclitics.with_enclitics(entry.headword, form, tags, level))
    print(f"[enclitics] {level}")


# --- Stage 6: apostrophe elisions --------------------------------------------
def elisions(tag: str) -> tuple[str, ...]:
    if tag.startswith("V"):
        return VERB_ELISIONS
    if tag.startswith(("NP", "D", "P")):
        return NAME_ELISIONS
    number = tag[3:4] if tag.startswith("N") else tag[4:5]
    return PLURAL_ELISIONS if number == "P" else SINGULAR_ELISIONS


def apply_elisions(entries: list[Word], morphology: Morphology) -> None:
    for entry in entries:
        tags_of = morphology.forms(entry.headword)
        default = {entry.blocks[0].kind or "N"}
        for form in [entry.headword, *entry.forms]:
            if "'" in form or form[0] not in VOWELS:
                continue
            prefixes = {prefix for tag in tags_of.get(form, default) for prefix in elisions(tag)}
            entry.forms.extend(prefix + form for prefix in VERB_ELISIONS if prefix in prefixes)
    print("[elisions] done")


# --- Stage 7: accents ---------------------------------------------------------
def strip_accents(word: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", word) if unicodedata.category(c) != "Mn")


def apply_accents(entries: list[Word], words: set[str]) -> None:
    """Old spellings and accents left out. Skipped when the result is another word: mà, ma."""
    known = {word.lower() for word in words}
    for entry in entries:
        for form in [entry.headword, *entry.forms]:
            bare = strip_accents(form.lower())
            if "'" not in form and len(form) > 2 and bare != form.lower() and bare not in known:
                entry.forms.append(bare)
    print("[accents] done")


def drop_repeated_forms(entries: list[Word]) -> None:
    for entry in entries:
        seen = {entry.headword.lower()}
        entry.forms = [f for f in entry.forms if not (f.lower() in seen or seen.add(f.lower()))]
    print(f"[forms] {len(entries)} entries, {sum(len(e.forms) for e in entries)} forms")


# --- Output ----------------------------------------------------------
def write_tabfile(entries: list[Entry], path: pathlib.Path) -> None:
    """One line per entry, `headword|form|form<TAB>html`; the reference the .mobi is checked against."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        for entry in entries:
            text = entry.body.replace("\\", "\\\\").replace("\n", "\\n").replace("\t", "\\t")
            fh.write("|".join([entry.headword, *entry.forms]) + "\t" + text + "\n")
    print(f"[tabfile] wrote {path.name} ({path.stat().st_size:,} bytes)")


# --- Main -----------------------------------------------------------------------
def load_words(work: pathlib.Path, enclitic_level: str = "none") -> tuple[list[Word], Morphology]:
    """Stages 1-7: every word with its translations and lookup forms."""
    morphology = load_morphology(source_path(work, "softcatala"))
    entries = load_base(source_path(work, "freedict"))
    apply_supplement(entries)
    apply_apertium(entries, source_path(work, "apertium"), morphology.words)
    entries += derive.derived_words(entries, morphology.by_lemma)
    label_genders(entries, morphology)
    apply_inflections(entries, morphology)
    apply_elisions(entries, morphology)
    apply_enclitics(entries, morphology, enclitic_level)
    apply_accents(entries, morphology.words)
    drop_repeated_forms(entries)
    return entries, morphology


def generate(work: pathlib.Path, enclitic_level: str = "none") -> list[Entry]:
    entries, morphology = load_words(work, enclitic_level)
    merged = merge.merge(entries, morphology.forms, merge.read_priority())
    print(f"[merge] {len(merged)} entries, {sum(len(e.forms) for e in merged)} forms")
    return merged


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--work", type=pathlib.Path, default=DEFAULT_WORK)
    ap.add_argument(
        "--kindling", type=pathlib.Path, help="path of the kindling-cli executable; omit it to skip stage 9"
    )
    ap.add_argument("--only", metavar="WORDS", help="comma-separated headwords: a small sample to try the compiler")
    ap.add_argument(
        "--enclitics",
        choices=enclitics.LEVELS,
        default="none",
        help="also index verbs with one pronoun (fer-ho) or up to two (anar-se'n); off until tried on a Kindle",
    )
    args = ap.parse_args()

    out_dir = args.work / "out"
    name = f"v{VERSION}" + ("" if args.enclitics == "none" else f"-{args.enclitics}") + ("-sample" if args.only else "")
    text = out_dir / f"catalan-spanish-{name}.txt"
    entries = generate(args.work, args.enclitics)
    if args.only:
        entries = [entry for entry in entries if entry.headword in args.only.split(",")]
    write_tabfile(entries, text)
    if args.kindling:
        out = out_dir / f"catalan-spanish-dictionary-{name}.mobi"
        opf = book.write_book(entries, out_dir / "book", DICT_TITLE)
        book.compile_book(args.kindling, opf, out)
        if not validate.check(out, text, control_words=not args.only):
            sys.exit(f"{out} is not fit to publish")


if __name__ == "__main__":
    main()
