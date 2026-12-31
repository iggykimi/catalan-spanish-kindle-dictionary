"""Give every lookup form exactly one entry, holding all the words it can belong to.

A Kindle may open only one of the entries that match a word, and the spelling
that matches exactly wins: `ha` opened the laugh "ha" and never `haver`. Here a
form that belongs to several words gets a single entry with one line for each,
so the result is right whether the device shows one entry or all of them.
"""

from __future__ import annotations

import collections
import pathlib
import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field

from mobi import Entry

PRIORITY = pathlib.Path(__file__).resolve().parent / "data" / "priority.tsv"
MAX_REFERENCE_GLOSSES = 5
LAST = 6  # after every rank that `_rank` gives


@dataclass
class Sense:
    glosses: list[str]  # Spanish
    definitions: list[str] = field(default_factory=list)  # Catalan


@dataclass
class Block:
    """One part of speech of one word."""

    kind: str  # first letter of the Softcatalà tag: V, N, A...
    label: str  # the same as the reader sees it: v., m., adj...
    senses: list[Sense]
    title: str = ""  # set when the word is not spelled like the headword of its entry
    place: str = ""  # "first" or "last" in the entry, when the general order is not enough


@dataclass
class Word:
    headword: str
    forms: list[str]
    blocks: list[Block]
    yields: bool = False  # it goes last in the entries of its forms that other words have too


@dataclass
class _Open:
    """An entry under construction."""

    entry: Entry
    lemmas: set[str] = field(default_factory=set)


TagsOf = Callable[[str], dict[str, set[str]]]


def read_priority(path: pathlib.Path = PRIORITY) -> dict[str, tuple[str, str]]:
    """form -> (lemma, kind) that goes first; kind is empty when any will do."""
    chosen = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            form, first, _evidence = line.split("\t")
            lemma, _, kind = first.partition(":")
            chosen[form] = (lemma, kind)
    return chosen


def merge(words: list[Word], tags_of: TagsOf, priority: dict[str, tuple[str, str]]) -> list[Entry]:
    lemmas = _join_same_word(words)
    late = _yielding_forms(words)
    owners: dict[str, list[str]] = collections.defaultdict(list)  # label -> lemmas
    spelling: dict[str, str] = {}
    for key, word in lemmas.items():
        for label in dict.fromkeys([key, *(form.lower() for form in word.forms)]):
            owners[label].append(key)
        for form in (word.headword, *word.forms):
            spelling.setdefault(form.lower(), form)

    entries: dict[str, _Open] = {}
    by_letters: dict[str, list[_Open]] = collections.defaultdict(list)

    def open_entry(label: str, headword: str) -> _Open:
        own = lemmas[label].blocks if label in lemmas else []
        others = [lemma for lemma in owners[label] if lemma != label]
        if own and others and headword != label:  # the acronym DIU and `diu`, from `dir`
            for block in own:
                block.title = block.title or headword
            headword = label
        parts = [(label, block) for block in own]
        parts += [(lemma, _reference(lemmas[lemma], label, tags_of)) for lemma in others]
        first = priority.get(label)
        parts.sort(key=lambda part: _rank(*part, is_own=part[0] == label, yields=label in late[part[0]], first=first))
        opened = _Open(Entry(headword, [], _render([block for _, block in parts])), set(owners[label]))
        by_letters[_letters(label)].append(opened)
        return opened

    for key, word in lemmas.items():
        entries[key] = open_entry(key, word.headword)
    # Shared forms: plain words first, so that s'ha and unaccented spellings can join them
    shared = [label for label, found in owners.items() if len(found) > 1 and label not in lemmas]
    for label in sorted(shared, key=lambda s: ("'" in s, s.isascii(), s)):
        home = next((e for e in by_letters[_letters(label)] if e.lemmas >= set(owners[label])), None)
        if home:
            home.entry.forms.append(spelling[label])
        else:
            entries[label] = open_entry(label, spelling[label])
    for label, found in owners.items():
        if len(found) == 1 and label not in lemmas:
            entries[found[0]].entry.forms.append(spelling[label])
    return [opened.entry for opened in entries.values()]


def _rank(lemma: str, block: Block, is_own: bool, yields: bool, first: tuple[str, str] | None) -> int:
    """Reading order inside an entry. Sorting is stable, so ties keep the source order."""
    if block.place == "first":
        return -1
    if first and lemma == first[0] and first[1] in ("", block.kind):
        return 0
    if yields or block.place == "last":
        return LAST
    if is_own:
        # Verbs before the noun made from them (el poder) and function words before the noun
        # spelled alike (deu, sobre); interjections, acronyms and affixes last
        return {"N": 2, "A": 2, "R": 2, "I": 5, "": 5}.get(block.kind, 1)
    # A plural noun is far more common than the same letters as a verb: empreses, centres
    return 4 if block.kind == "V" else 3


def _join_same_word(words: list[Word]) -> dict[str, Word]:
    """One word per headword, ignoring case; `rentar-se` joins `rentar`."""
    heads = {word.headword.lower() for word in words}
    grouped: dict[str, list[Word]] = {}
    for word in words:
        key = word.headword.lower()
        bare = key.removesuffix("-se")
        grouped.setdefault(bare if bare in heads else key, []).append(word)
    joined = {}
    for key, group in grouped.items():
        headword = key if any(word.headword == key for word in group) else group[0].headword
        merged = joined[key] = Word(headword, [], [])
        for word in sorted(group, key=lambda w: w.headword != headword):
            title = "" if word.headword == headword else word.headword
            merged.forms += [word.headword, *word.forms] if title else word.forms
            for block in word.blocks:
                block.title = title
                merged.blocks.append(block)
    return joined


def _yielding_forms(words: list[Word]) -> dict[str, set[str]]:
    """word -> forms it only has because of vocabulary that yields to the rest."""
    forms: dict[bool, dict[str, set[str]]] = {yields: collections.defaultdict(set) for yields in (True, False)}
    for word in words:
        forms[word.yields][word.headword.lower()] |= {form.lower() for form in (word.headword, *word.forms)}
    return collections.defaultdict(set, {key: found - forms[False][key] for key, found in forms[True].items()})


def main_glosses(blocks: list[Block]) -> list[str]:
    """The first few different translations, for the entries that point to a word."""
    shown: dict[str, str] = {}
    for block in blocks:
        for sense in block.senses:
            for gloss in sense.glosses:
                shown[gloss.lower()] = max(gloss, shown.get(gloss.lower(), ""))  # lowercase wins over Panadero
    return list(shown.values())[:MAX_REFERENCE_GLOSSES]


def _reference(word: Word, form: str, tags_of: TagsOf) -> Block:
    """`forma de anar: ir, andar`, with the meanings of the right part of speech."""
    kinds = {tag[0] for spelled, tags in tags_of(word.headword).items() if spelled.lower() == form for tag in tags}
    blocks = [block for block in word.blocks if block.kind in kinds] or word.blocks
    glosses = main_glosses(blocks)
    kind = "V" if kinds == {"V"} else ""
    return Block(kind, f"forma de <b>{word.headword}</b>:", [Sense(glosses)])


def _render(blocks: list[Block]) -> str:
    """Label and translation on the first line; the Catalan definition below, smaller."""
    html = ""
    for block in blocks:
        if block.title:
            html += f"<div><b>{block.title}</b></div>"
        for number, sense in enumerate(block.senses, 1):
            label = f"<i>{block.label}</i> " if number == 1 else ""
            count = f"{number}. " if len(block.senses) > 1 else ""
            html += f"<div>{label}{count}{', '.join(sense.glosses)}</div>"
            if sense.definitions:
                html += f"<div><small>{'; '.join(sense.definitions)}</small></div>"
    return html


def _letters(label: str) -> str:
    """The word behind a variant: s'ha -> ha, cafè -> cafe, sent-ho -> sent."""
    bare = re.sub(r"^[ldnsmt]'|(?<=\w\w)['-].*$", "", label)
    return "".join(c for c in unicodedata.normalize("NFD", bare) if unicodedata.category(c) != "Mn")
