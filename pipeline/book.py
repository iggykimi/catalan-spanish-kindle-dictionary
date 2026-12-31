"""Write the dictionary as the OPF and HTML that Kindle compilers read, and compile it."""

from __future__ import annotations

import hashlib
import html
import json
import pathlib
import subprocess
import sys

from fetch import LOCK
from mobi import Entry

SOURCE_LANG, TARGET_LANG = "ca", "es"
PAGE = """<html xmlns:idx="http://www.mobipocket.com/idx" xmlns:mbp="http://www.mobipocket.com/mbp">
<head><meta http-equiv="Content-Type" content="text/html; charset=utf-8"/></head>
<body><mbp:frameset>
{}</mbp:frameset></body>
</html>
"""
OPF = """<?xml version="1.0" encoding="utf-8"?>
<package unique-identifier="uid">
<metadata>
<dc-metadata xmlns:dc="http://purl.org/metadata/dublin_core">
<dc:Title>{title}</dc:Title>
<dc:Language>{source}</dc:Language>
<dc:Identifier id="uid">catalan-spanish-kindle-dictionary</dc:Identifier>
<dc:Creator>catalan-spanish-kindle-dictionary</dc:Creator>
<dc:Rights>GPL-3.0</dc:Rights>
<dc:Subject BASICCode="REF008000">Dictionaries</dc:Subject>
</dc-metadata>
<x-metadata>
<output encoding="utf-8"></output>
<DictionaryInLanguage>{source}</DictionaryInLanguage>
<DictionaryOutLanguage>{target}</DictionaryOutLanguage>
</x-metadata>
</metadata>
<manifest><item id="entries" href="entries.html" media-type="application/xhtml+xml"/></manifest>
<spine><itemref idref="entries"/></spine>
</package>
"""


def write_book(entries: list[Entry], folder: pathlib.Path, title: str) -> pathlib.Path:
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / "entries.html", "w", encoding="utf-8", newline="\n") as fh:
        before, after = PAGE.split("{}")
        fh.write(before)
        for entry in entries:
            forms = "".join(f'<idx:iform value="{html.escape(form)}"/>' for form in entry.forms)
            fh.write(
                f'<idx:entry><idx:orth value="{html.escape(entry.headword)}">'
                f"<b>{html.escape(entry.headword, quote=False)}</b>"
                f"{f'<idx:infl>{forms}</idx:infl>' if forms else ''}</idx:orth>{entry.body}</idx:entry>\n"
            )
        fh.write(after)
    opf = folder / "dictionary.opf"
    with open(opf, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(OPF.format(title=title, source=SOURCE_LANG, target=TARGET_LANG))
    return opf


def compile_book(kindling: pathlib.Path, opf: pathlib.Path, out: pathlib.Path) -> None:
    """Run the pinned compiler, and no other: the hash must be one of those in the lock."""
    pinned = json.loads(LOCK.read_text(encoding="utf-8"))["compiler"]["kindling"]
    digest = hashlib.sha256(kindling.read_bytes()).hexdigest()
    if digest not in pinned["sha256"].values():
        sys.exit(f"[compile] {kindling} is not kindling {pinned['version']} (SHA-256 {digest})")
    out.unlink(missing_ok=True)
    result = subprocess.run(
        [str(kindling.resolve()), "build", str(opf), "-o", str(out)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    print(result.stdout[-3000:] + result.stderr[-3000:])
    if result.returncode or not out.exists():
        sys.exit(f"[compile] kindling failed with exit code {result.returncode}")
