"""Hand-written vocabulary, from tab-separated files in data/.

Columns, named in the first line:
  lemma, pos    `pos` is one of the labels shown in the entries: m., v., interj....
  translation   shown as it is
  label         region or register (val., bal., col.), or empty
  forms         lookup forms that Softcatalà does not give, separated by spaces
  group         kind of row; in `gramatica` the spelling itself is explained (vaig)
  action        nueva     a new word, or one more sense if the word is there
                acepcion  a sense of a word that is there: the usual one, or a labelled one
                etiqueta  the label, for a sense that is there
                formas    the forms, for a word that is there
"""

from __future__ import annotations

import collections
import csv
import html
import pathlib
import re

from merge import Block, Sense, Word

COLUMNS = ["lemma", "pos", "translation", "label", "forms", "group", "action"]


def add_supplement(entries: list[Word], path: pathlib.Path, kinds: dict[str, str]) -> None:
    """Stop at the first mistake: every line was written by hand and can be fixed."""
    words: dict[str, list[Word]] = collections.defaultdict(list)
    for entry in entries:
        words[entry.headword.lower()].append(entry)
    count: collections.Counter[str] = collections.Counter()
    with open(path, encoding="utf-8", newline="") as fh:
        for number, row in enumerate(csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE), 2):
            if list(row) != COLUMNS or None in row.values():
                raise ValueError(f"{path.name}:{number}: expected the columns {', '.join(COLUMNS)}")
            if problem := _add(entries, words, row, kinds):
                raise ValueError(f"{path.name}:{number}: {row['lemma']}: {problem}")
            count[row["action"]] += 1
    print(f"[supplement] {path.name}: {', '.join(f'{n} {action}' for action, n in count.items())}")


def _add(entries: list[Word], words: dict[str, list[Word]], row: dict[str, str], kinds: dict[str, str]) -> str | None:
    lemma, pos, translation, label, forms, group, action = (row[name].strip() for name in COLUMNS)
    if action not in ("nueva", "acepcion", "etiqueta", "formas"):
        return f"unknown action {action!r}"
    if not lemma or not translation:
        return "empty lemma or translation"
    if pos not in kinds:
        return f"unknown part of speech {pos!r}"
    same_word = words[lemma.lower()]
    if action != "nueva" and not same_word:
        return f"the word is not in the dictionary, needed for {action!r}"
    same_kind = [(word, block) for word in same_word for block in word.blocks if block.kind == kinds[pos]]
    if action in ("etiqueta", "formas") and not same_kind:
        return f"it has no {pos}, needed for {action!r}"
    shown = f"{pos} ({label})" if label else pos

    if action == "etiqueta":
        for _, block in same_kind:
            if block.label == pos:
                block.label = shown
        return None
    meanings = _meanings(translation)
    known = set().union(*(_meanings(gloss) for _, b in same_kind for s in b.senses for gloss in s.glosses))
    usual = action == "acepcion" and not label
    block = Block(kinds[pos], shown, [], place="last" if label else "first" if usual else "")
    if action != "formas" and (usual or not meanings <= known):
        block.senses.append(Sense([html.escape(translation, quote=False)]))
    if usual:  # it says the same and more: `en`, "de ello" -> "de ello, de eso, de él"
        for word, old in same_kind:
            old.senses = [s for s in old.senses if s.definitions or not _meanings(", ".join(s.glosses)) <= meanings]
    explains_the_form = group == "gramatica" and action != "formas"
    word = Word(lemma, forms.split(), [block], yields=not explains_the_form)
    entries.append(word)
    same_word.append(word)
    return None


def _meanings(translation: str) -> set[str]:
    return {meaning.strip().lower() for meaning in re.split(r"[,;]", translation)}
