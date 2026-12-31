#!/usr/bin/env python3
"""Measure how much Catalan text the dictionary resolves, token by token.

Reads either a compiled .mobi or the tabfile written by build.py.
The corpora are only measured, never copied into the dictionary; download them
with `python fetch.py --evaluation`.

Three numbers are reported:
  coverage   tokens that open some entry, over every token (names included)
  enclitics  the same, over verbs with pronouns attached (dir-li, mira'l) in the novels
  lemma      content words of UD AnCora whose entry is the one of their annotated
             lemma, and is not hidden behind another entry spelled like the word

Usage:
  python coverage.py dictionary.mobi
  python coverage.py work/out/catalan-spanish-vX.txt --extra another-text.txt
"""

from __future__ import annotations

import argparse
import collections
import pathlib
import re
import unicodedata
from collections.abc import Iterator

import mobi
import validate
from fetch import DEFAULT_WORK, source_path

BOOKS = ("tom-sawyer", "creacio-eva", "tres-anglesos", "vell-cavaller", "auca")
ANCORA = ("ancora-train", "ancora-dev", "ancora-test")
CONTENT_WORDS = {"NOUN", "VERB", "AUX", "ADJ", "ADV"}
LETTER = "A-Za-zÀ-ÖØ-öø-ÿĿŀ"
TOKEN = re.compile(rf"[{LETTER}](?:[{LETTER}]|·(?=[lL])|(?<=[lL])\.(?=[lL])|['’](?=[{LETTER}])|-(?=[{LETTER}]))*['’]?")

ENCLITIC = "[-'](?:[mts]|ns|ls?|n|me|te|se|nos|vos|us|lo|la|los|les|li|ho|hi|ne|en|els?)(?=[-']|$)"


def normalise(word: str) -> str:
    return word.lower().replace("’", "'").replace("ŀ", "l·")


def fold(word: str) -> str:
    """What a Kindle compares: letters without case, accents or punctuation."""
    decomposed = unicodedata.normalize("NFD", normalise(word).replace("æ", "ae").replace("œ", "oe"))
    return "".join(c for c in decomposed if c.isalnum() or c == " ")


def tokenise(text: str) -> list[str]:
    text = re.sub(r"--+", " — ", text)
    return [normalise(token.rstrip("'’")) for token in TOKEN.findall(text)]


class Lookup:
    """Which entries a tapped word reaches."""

    def __init__(self, entries: list[mobi.Entry]) -> None:
        self.exact: dict[str, list[mobi.Entry]] = collections.defaultdict(list)
        self.folded: dict[str, list[mobi.Entry]] = collections.defaultdict(list)
        for entry in entries:
            for label in dict.fromkeys(normalise(w) for w in (entry.headword, *entry.forms)):
                self.exact[label].append(entry)
            for label in dict.fromkeys(fold(w) for w in (entry.headword, *entry.forms)):
                self.folded[label].append(entry)

    def reached(self, word: str) -> list[mobi.Entry]:
        return self.exact.get(word) or self.folded.get(fold(word)) or []

    def opened(self, word: str) -> list[mobi.Entry]:
        """Entries spelled exactly like the word win over entries that list it as a form."""
        found = self.reached(word)
        return [e for e in found if normalise(e.headword) == word] or found


def has_lemma(entry: mobi.Entry, lemma: str) -> bool:
    bare = lemma.removesuffix("-se")
    return not {bare, bare + "-se"}.isdisjoint(normalise(word) for word in entry.lemmas())


def split_enclitics(token: str) -> str | None:
    """`dir` for `dir-li`; None for a token without pronouns attached."""
    match = re.fullmatch(rf"(?:[dl]')?([{LETTER}]+?)({ENCLITIC})+", token)
    return match and match[1]


# --- Corpora ------------------------------------------------------------------
def read_book(path: pathlib.Path) -> str:
    text = path.read_text(encoding="utf-8")
    body = text[text.index("\n", text.index("*** START")) : text.index("*** END")]
    return body.replace("_", " ")


def read_ancora_words(path: pathlib.Path) -> Iterator[tuple[str, str, str]]:
    """(word as printed, lemma, part of speech) for words made of one content word plus function words."""
    for sentence in path.read_text(encoding="utf-8").split("\n\n"):
        printed, analyses = "", []
        for form, unit_analyses, space_after in _printed_units(sentence):
            if printed and not (printed.endswith(("'", "’")) or form.startswith(("'", "’", "-"))):
                yield from _content_word(printed, analyses)
                printed, analyses = "", []
            printed += form
            analyses += unit_analyses
            if space_after:
                yield from _content_word(printed, analyses)
                printed, analyses = "", []
        yield from _content_word(printed, analyses)


def read_ancora(work: pathlib.Path) -> list[tuple[str, str, str]]:
    return [word for name in ANCORA for word in read_ancora_words(source_path(work, name))]


def _printed_units(sentence: str) -> list[tuple[str, list[tuple[str, str]], bool]]:
    """(text, [(lemma, part of speech)], followed by a space). A contraction such as
    `del` is one unit: its range line carries the text and the next lines the analyses."""
    units, inside_until = [], 0
    for line in sentence.splitlines():
        if line.startswith("#"):
            continue
        number, form, lemma, pos, *_, misc = line.split("\t")
        space_after = "SpaceAfter=No" not in misc
        if "-" in number:
            inside_until = int(number.split("-")[1])
            units.append((form, [], space_after))
        elif number.isdigit():
            if int(number) > inside_until:
                units.append((form, [], space_after))
            units[-1][1].append((lemma, pos))
    return units


def _content_word(printed: str, analyses: list[tuple[str, str]]) -> Iterator[tuple[str, str, str]]:
    content = [(lemma, pos) for lemma, pos in analyses if pos in CONTENT_WORDS]
    if len(content) == 1 and TOKEN.fullmatch(printed) and not printed.endswith(("'", "’")):
        yield normalise(printed), content[0][0].lower(), content[0][1]


# --- Metrics --------------------------------------------------------------------
def coverage(lookup: Lookup, tokens: list[str]) -> float:
    counts = collections.Counter(tokens)
    return sum(n for word, n in counts.items() if lookup.reached(word)) / len(tokens)


def lemma_accuracy(lookup: Lookup, words: list[tuple[str, str, str]]) -> float:
    counts = collections.Counter(words)
    good = sum(
        n for (word, lemma, _), n in counts.items() if any(has_lemma(entry, lemma) for entry in lookup.opened(word))
    )
    return good / len(words)


def print_homographs(lookup: Lookup, words: list[tuple[str, str, str]], top: int) -> None:
    """The most frequent words whose entry explains several: what they mean in AnCora
    against what the entry shows first. This is the evidence behind data/priority.tsv."""
    analyses: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    for word, lemma, pos in words:
        analyses[word][f"{lemma}:{pos}"] += 1
    shown = 0
    for word, counts in sorted(analyses.items(), key=lambda item: -item[1].total()):
        for entry in lookup.opened(word)[:1]:
            if len(entry.lemmas()) > 1 or entry.body.count("<i>") > 1:
                seen = " ".join(f"{name}={n}" for name, n in counts.most_common(4))
                print(f"{word}\t{seen}\t{mobi.plain_text(entry.body)[:90]}")
                shown += 1
        if shown == top:
            return


def read_entries(path: pathlib.Path) -> list[mobi.Entry]:
    return mobi.read_dictionary(path).entries if path.suffix == ".mobi" else validate.read_tabfile(path)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dictionary", type=pathlib.Path)
    ap.add_argument("--work", type=pathlib.Path, default=DEFAULT_WORK)
    ap.add_argument("--extra", type=pathlib.Path, action="append", default=[], help="another UTF-8 text to measure")
    ap.add_argument("--homographs", type=int, metavar="N", help="list the N most frequent homographs and stop")
    args = ap.parse_args()

    lookup = Lookup(read_entries(args.dictionary))
    if args.homographs:
        print_homographs(lookup, read_ancora(args.work), args.homographs)
        return
    print(f"[coverage] {args.dictionary.name}")
    texts = {name: read_book(source_path(args.work, name)) for name in BOOKS}
    texts["ancora"] = "\n".join(
        line[9:]
        for name in ANCORA
        for line in source_path(args.work, name).read_text(encoding="utf-8").splitlines()
        if line.startswith("# text = ")
    )
    texts.update({path.name: path.read_text(encoding="utf-8") for path in args.extra})
    for name, text in texts.items():
        tokens = tokenise(text)
        print(f"  {name:<16}{len(tokens):>9,} tokens  {coverage(lookup, tokens):7.2%}")

    attached = []
    for name in BOOKS:
        for token in tokenise(texts[name]):
            verb = split_enclitics(token)
            if verb and any("<i>v.</i>" in entry.body or "forma de" in entry.body for entry in lookup.reached(verb)):
                attached.append(token)
    print(f"  enclitics       {len(attached):>9,} tokens  {coverage(lookup, attached):7.2%}")

    ranking = [line.split()[0] for line in source_path(args.work, "opensubtitles").open(encoding="utf-8")]
    for size in (1000, 5000):
        found = sum(bool(lookup.reached(normalise(word))) for word in ranking[:size])
        print(f"  opensubtitles   {size:>9,} words   {found / size:7.2%}")
    words = read_ancora(args.work)
    print(f"  ancora lemma    {len(words):>9,} words   {lemma_accuracy(lookup, words):7.2%}")


if __name__ == "__main__":
    main()
