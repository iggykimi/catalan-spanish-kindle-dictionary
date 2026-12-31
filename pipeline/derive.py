"""Regular derivatives that no source translates: estoneta, riquíssim, sibaríticament.

They are only made for words that Softcatalà lists and whose base is an entry of the
dictionary. The entry points to the base: `dim. de estona: rato`.
"""

from __future__ import annotations

import collections
import unicodedata

from merge import Block, Sense, Word, main_glosses

# Spelling before e/i -> before a: boqueta/boca, amigueta/amiga, placeta/plaça, plugeta/pluja
BEFORE_A = (("qu", "c"), ("gu", "g"), ("c", "ç"), ("g", "j"), ("", ""))
# Spelling before e -> at the end of a word: amiguet/amic, llobet/llop, nebodet/nebot
AT_THE_END = (("qu", "c"), ("gu", "g"), ("gu", "c"), ("b", "p"), ("d", "t"), ("c", "ç"), ("", ""))


def _respell(stem: str, changes: tuple[tuple[str, str], ...]) -> list[str]:
    return [stem.removesuffix(old) + new for old, new in changes if stem.endswith(old)]


def _plain(word: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", word) if unicodedata.category(c) != "Mn")


def derived_words(entries: list[Word], by_lemma: dict[str, dict[str, set[str]]]) -> list[Word]:
    bases: dict[tuple[str, str], list[Word]] = collections.defaultdict(list)  # (headword, kind)
    listed = set()
    accentless: dict[str, list[str]] = collections.defaultdict(list)
    adjective_of: dict[str, str] = {}  # feminine singular -> adjective
    for entry in entries:
        head = entry.headword.lower()
        listed |= {head, *(form.lower() for form in by_lemma.get(head, ()))}
        for block in entry.blocks:
            bases[head, block.kind].append(entry)
        if any(block.kind == "A" for block in entry.blocks):
            for form, tags in by_lemma.get(head, {}).items():
                if any(tag[:2] == "AQ" and tag[3] in "FC" and tag[4] in "SN" for tag in tags):
                    adjective_of.setdefault(form.lower(), head)
        if head[-1] in "àèéíòóú":
            accentless[_plain(head)].append(head)

    def noun(candidates: list[str], gender: str) -> str | None:
        for base in candidates:
            tags = {tag for form_tags in [by_lemma.get(base, {}).get(base, ())] for tag in form_tags}
            if (base, "N") in bases and any(tag[:2] == "NC" and tag[2] in (gender, "C") for tag in tags):
                return base
        return None

    def base_of(word: str, tags: set[str]) -> tuple[str, str, str] | None:
        """(label, base, kind of the base)"""
        if word.endswith("ment") and "RG" in tags:
            adjective = adjective_of.get(word.removesuffix("ment"))
            return adjective and ("adv. de", adjective, "A")
        if word.endswith("íssim") and any(tag.startswith("AQ") for tag in tags):
            stem = word.removesuffix("íssim")
            feminine = [form + "a" for form in _respell(stem, BEFORE_A)] + [
                stem.removesuffix("bil") + "ble",
                stem + "e",
            ]
            adjective = next((adjective_of[form] for form in feminine if form in adjective_of), None)
            return adjective and ("superl. de", adjective, "A")
        if word.endswith("eta") and any(tag.startswith("NCF") for tag in tags):
            stem = word.removesuffix("eta")
            if stem.endswith("ss") and (stem[:-1], "N") in bases:
                return None  # tosseta is a small `tos`, but it could also come from `tossa`
            base = noun([form + "a" for form in _respell(stem, BEFORE_A)], "F")
            return base and ("dim. de", base, "N")
        if word.endswith("et") and any(tag.startswith("NCM") for tag in tags):
            stem = word.removesuffix("et")
            accented = accentless[stem.removesuffix("n")] if stem.endswith("n") else []  # caminet/camí
            base = noun([*accented, *_respell(stem, AT_THE_END)], "M")
            return base and ("dim. de", base, "N")
        return None

    made = []
    for word, forms in by_lemma.items():
        if word in listed or word not in forms:
            continue
        if found := base_of(word, forms[word]):
            label, base, kind = found
            blocks = [block for entry in bases[base, kind] for block in entry.blocks if block.kind == kind]
            own_kind = {"adv. de": "R", "superl. de": "A"}.get(label, "N")
            made.append(Word(word, [], [Block(own_kind, f"{label} <b>{base}</b>:", [Sense(main_glosses(blocks))])]))
    print(f"[derivatives] {len(made)} words")
    return made
