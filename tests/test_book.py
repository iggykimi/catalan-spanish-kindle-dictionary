import hashlib
import html
import json
import os
import pathlib
import re
import sys
import xml.etree.ElementTree as ElementTree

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


def test_the_book_declares_its_cover_contents_and_index(tmp_path):
    opf = ElementTree.parse(book.write_book([Entry("anar", [], "<div>ir</div>")], tmp_path, "R&D"))
    files = {item.get("id"): tmp_path / item.get("href") for item in opf.iter("item")}
    assert all(path.exists() for path in files.values())
    assert files[opf.find(".//meta[@name='cover']").get("content")].read_bytes()[:2] == b"\xff\xd8"  # JPEG
    contents = ElementTree.parse(files[opf.find("spine").get("toc")])
    ncx = "{http://www.daisy.org/z3986/2005/ncx/}"
    identifier = next(e for e in opf.iter() if e.get("id") == opf.getroot().get("unique-identifier"))
    assert contents.find(f".//{ncx}meta[@name='dtb:uid']").get("content") == identifier.text
    index = opf.find("guide/reference[@type='index']").get("href")
    assert contents.find(f".//{ncx}content").get("src") == index == "entries.html"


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
