#!/usr/bin/env python3
"""Compare a compiled dictionary with the text it was built from.

A compiler can drop data and still exit successfully, so the only reliable check
is to read the .mobi back. This fails if an entry, a gloss or a lookup form was
lost, or if a control word does not open the entry of its lemma.

Usage:
  python validate.py dictionary.mobi expected.txt
"""

from __future__ import annotations

import argparse
import collections
import pathlib
import re
import sys
from dataclasses import dataclass, field

import mobi

HERE = pathlib.Path(__file__).resolve().parent
CONTROL_WORDS = HERE / "data" / "control_words.tsv"
# 110, the BISAC code of the category in shops, is not checked: kindling 0.46.4 does not write it
EXTH_SUBJECT, EXTH_LANGUAGE_IN, EXTH_LANGUAGE_OUT = 105, 531, 532


@dataclass
class Report:
    entries: int = 0
    forms_expected: int = 0
    forms_lost: int = 0
    missing_entries: list[str] = field(default_factory=list)
    without_forms: list[str] = field(default_factory=list)  # every form lost
    with_fewer_forms: list[str] = field(default_factory=list)  # some forms lost
    unresolved: list[tuple[str, str]] = field(default_factory=list)
    metadata: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not (self.missing_entries or self.forms_lost or self.unresolved or self.metadata)


def read_tabfile(path: pathlib.Path) -> list[mobi.Entry]:
    unescape = {"\\n": "\n", "\\t": "\t", "\\\\": "\\"}
    entries = []
    with open(path, encoding="utf-8", newline="\n") as fh:
        for line in fh:
            terms, text = line.rstrip("\n").split("\t", 1)
            head, *forms = terms.split("|")
            entries.append(mobi.Entry(head, forms, re.sub(r"\\[nt\\]", lambda m: unescape[m[0]], text)))
    return entries


def read_control_words(path: pathlib.Path = CONTROL_WORDS) -> list[tuple[str, str]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [tuple(line.split("\t")[:2]) for line in lines if line and not line.startswith("#")]


def _squeeze(text: str) -> str:
    return re.sub(r"\s+", "", text)


def compare(dictionary: mobi.Dictionary, expected: list[mobi.Entry]) -> Report:
    report = Report(entries=len(dictionary.entries))
    # Homographs share a headword, so the text decides which compiled entry is which
    compiled = collections.defaultdict(list)
    for entry in dictionary.entries:
        compiled[entry.headword, _squeeze(mobi.plain_text(entry.body))].append(set(entry.forms))
    for entry in expected:
        wanted = set(entry.forms) - {entry.headword}
        report.forms_expected += len(wanted)
        found = compiled.get((entry.headword, _squeeze(entry.headword + mobi.plain_text(entry.body))))
        if not found:
            report.missing_entries.append(entry.headword)
            report.forms_lost += len(wanted)
            continue
        kept = found.pop(0)
        lost = wanted - kept
        report.forms_lost += len(lost)
        if lost and not kept:
            report.without_forms.append(entry.headword)
        elif lost:
            report.with_fewer_forms.append(entry.headword)
    return report


def check_control_words(dictionary: mobi.Dictionary, words: list[tuple[str, str]]) -> list[tuple[str, str]]:
    opens = collections.defaultdict(list)
    for entry in dictionary.entries:
        for label in {entry.headword.lower(), *(form.lower() for form in entry.forms)}:
            opens[label].append(entry)
    return [(word, lemma) for word, lemma in words if not any(lemma in e.lemmas() for e in opens[word])]


def check_metadata(dictionary: mobi.Dictionary) -> list[str]:
    wanted = {
        EXTH_SUBJECT: b"Dictionaries",
        EXTH_LANGUAGE_IN: b"ca",
        EXTH_LANGUAGE_OUT: b"es",
    }
    return [
        f"EXTH {code} is {dictionary.exth.get(code)}, expected {value.decode()}"
        for code, value in wanted.items()
        if value not in dictionary.exth.get(code, [])
    ]


def _sample(words: list) -> str:
    return ", ".join(str(w) for w in words[:12]) + (" ..." if len(words) > 12 else "")


def check(mobi_path: pathlib.Path, tabfile: pathlib.Path, control_words: bool = True) -> bool:
    dictionary = mobi.read_dictionary(mobi_path)
    report = compare(dictionary, read_tabfile(tabfile))
    if control_words:
        report.unresolved = check_control_words(dictionary, read_control_words())
    report.metadata = check_metadata(dictionary)
    print(
        f"[validate] {mobi_path.name}: {report.entries:,} entries, "
        f"{report.forms_lost:,} of {report.forms_expected:,} forms lost"
    )
    for label, items in (
        ("entries missing", report.missing_entries),
        ("entries that lost every form", report.without_forms),
        ("entries that lost some forms", report.with_fewer_forms),
        ("control words that do not open their lemma", [w for w, _ in report.unresolved]),
        ("wrong metadata", report.metadata),
    ):
        if items:
            print(f"[validate]   {len(items):,} {label}: {_sample(items)}")
    print("[validate]", "OK" if report.ok else "FAILED")
    return report.ok


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mobi", type=pathlib.Path)
    ap.add_argument("expected", type=pathlib.Path, help="tabfile written by build.py")
    args = ap.parse_args()
    sys.exit(0 if check(args.mobi, args.expected) else 1)


if __name__ == "__main__":
    main()
