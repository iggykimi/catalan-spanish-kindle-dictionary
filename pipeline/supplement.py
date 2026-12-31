"""Hand-written vocabulary, from tab-separated files in data/.

Columns, named in the first line: lemma, pos, translation, label, forms, rank, reason.
`pos` is one of the labels shown in the entries (m., v., interj....), `label` an optional
mark of use (val., bal., col.) and `forms` extra lookup forms separated by `|`. `rank` and
`reason` document the choice and are not used.
"""

from __future__ import annotations

import csv
import html
import pathlib

from merge import Block, Sense, Word

COLUMNS = ["lemma", "pos", "translation", "label", "forms", "rank", "reason"]


def read_supplement(path: pathlib.Path, kinds: dict[str, str]) -> list[Word]:
    """Reject the whole file on any mistake: every line was written by hand and can be fixed."""
    with open(path, encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE, strict=True))
    words, seen, mistakes = [], set(), []
    for number, row in enumerate(rows, 2):
        if list(row) != COLUMNS or None in row.values():
            raise ValueError(f"{path.name}:{number}: expected the columns {', '.join(COLUMNS)}")
        row = {name: value.strip() for name, value in row.items()}
        lemma, pos, translation = row["lemma"], row["pos"], row["translation"]
        forms = [form.strip() for form in row["forms"].split("|") if form.strip()]
        if not lemma or not translation:
            mistakes.append(f"{number}: empty lemma or translation")
        elif pos not in kinds:
            mistakes.append(f"{number}: unknown part of speech {pos!r}")
        elif (lemma, pos) in seen:
            mistakes.append(f"{number}: {lemma} ({pos}) is repeated")
        elif any(set(form) & set("()[]{}|<>") for form in (lemma, *forms)):
            mistakes.append(f"{number}: {lemma} has a form with brackets")
        else:
            seen.add((lemma, pos))
            shown = f"{pos} ({row['label']})" if row["label"] else pos
            words.append(
                Word(lemma, forms, [Block(kinds[pos], shown, [Sense([html.escape(translation, quote=False)])])])
            )
    if mistakes:
        raise ValueError(f"{path.name}:\n  " + "\n  ".join(mistakes))
    return words
