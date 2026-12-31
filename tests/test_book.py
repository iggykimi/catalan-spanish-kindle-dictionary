import hashlib
import html
import json
import os
import pathlib
import re
import sys

import book
import mobi
import pytest
import validate
from mobi import Entry


def test_the_book_carries_every_headword_form_and_text(tmp_path):
    entries = [
        Entry("anar", ["vaig", "se'n va", "R&D"], "<div>ir</div>"),
        Entry('a "b"', [], "<div>x &amp; y</div>"),
    ]
    opf = book.write_book(entries, tmp_path, "Title")
    page = (tmp_path / "entries.html").read_text(encoding="utf-8")
    written = []
    for block in re.findall(r"<idx:entry>(.*?)</idx:entry>", page, re.S):
        headword = html.unescape(re.search(r'<idx:orth value="([^"]*)"', block)[1])
        forms = [html.unescape(form) for form in re.findall(r'<idx:iform value="([^"]*)"', block)]
        written.append(Entry(headword, forms, block.split("</idx:orth>")[1]))
    assert written == entries
    assert "<DictionaryInLanguage>ca</DictionaryInLanguage>" in opf.read_text(encoding="utf-8")


def test_an_executable_that_is_not_the_pinned_compiler_never_runs(tmp_path, monkeypatch):
    fake = tmp_path / "kindling-cli.exe"
    fake.write_bytes(b"not the compiler")
    monkeypatch.setattr(book.subprocess, "run", lambda *a, **k: pytest.fail("it was executed"))
    with pytest.raises(SystemExit, match="is not kindling 0.46.4"):
        book.compile_book(fake, tmp_path / "dictionary.opf", tmp_path / "out.mobi")


@pytest.mark.skipif("KINDLING" not in os.environ, reason="set KINDLING to the path of the pinned kindling-cli")
def test_the_real_compiler_keeps_every_form_of_a_long_paradigm(tmp_path):
    """KindleGen dropped every form of a word with more than about 255."""
    letters = "abcdefghijklmnopqrstuvwxyz"
    forms = [f"obr{a}{b}" for a in letters for b in letters]
    entries = [Entry("obrir", forms, "<div>abrir</div>"), Entry("casa", ["cases"], "<div>casa</div>")]
    opf = book.write_book(entries, tmp_path / "book", "Title")
    book.compile_book(pathlib.Path(os.environ["KINDLING"]), opf, tmp_path / "out.mobi")
    report = validate.compare(mobi.read_dictionary(tmp_path / "out.mobi"), entries)
    assert report.forms_lost == 0 and not report.missing_entries


def test_a_compiler_that_cannot_run_stops_the_build(tmp_path, monkeypatch):
    """Python stands in for the compiler: `python build x.opf` starts and fails."""
    python = pathlib.Path(sys.executable)
    lock = tmp_path / "lock.json"
    pinned = {"version": "0", "sha256": {"python": hashlib.sha256(python.read_bytes()).hexdigest()}}
    lock.write_text(json.dumps({"compiler": {"kindling": pinned}}))
    monkeypatch.setattr(book, "LOCK", lock)
    with pytest.raises(SystemExit, match="failed with exit code"):
        book.compile_book(python, tmp_path / "dictionary.opf", tmp_path / "out.mobi")
