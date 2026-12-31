import html
import re

import book
import pytest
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
