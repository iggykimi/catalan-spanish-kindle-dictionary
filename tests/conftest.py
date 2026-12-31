import io
import tarfile

import build
import pytest
import supplement
import validate
from fetch import source_path

METADIX = '<dictionary><section id="main" type="standard">{}</section></dictionary>'


def freedict_archive(entries: list[tuple[str, str, str | list]]) -> bytes:
    """A TEI source archive with the layout FreeDict publishes. A word comes with its
    translation, or with a list of senses: (translations, definitions)."""
    body = ""
    for head, pos, meaning in entries:
        body += f"<entry><form><orth>{head}</orth></form><gramGrp><pos>{pos}</pos></gramGrp>"
        for translations, definitions in [([meaning], [])] if isinstance(meaning, str) else meaning:
            quotes = "".join(f"<quote>{word}</quote>" for word in translations)
            nested = "".join(f"<sense><def>{sentence}</def></sense>" for sentence in definitions)
            body += f'<sense><cit type="trans">{quotes}</cit>{nested}</sense>'
        body += "</entry>"
    tei = f'<TEI xmlns="http://www.tei-c.org/ns/1.0"><text><body>{body}</body></text></TEI>'.encode()
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:xz") as tar:
        info = tarfile.TarInfo("cat-spa/cat-spa.tei")
        info.size = len(tei)
        tar.addfile(info, io.BytesIO(tei))
    return out.getvalue()


def pair(spanish: str, catalan: str, pos: str, attributes: str = "") -> str:
    tag = f'<s n="{pos}"/>'
    return f"<e{attributes}><p><l>{spanish}{tag}</l><r>{catalan}{tag}</r></p></e>"


@pytest.fixture
def make_dictionary(tmp_path, monkeypatch):
    """Run the whole text stage on a handful of source lines and read its output."""

    def make(*, freedict=(), softcatala=(), apertium=(), vocabulary=()) -> list[validate.mobi.Entry]:
        files = {
            "freedict": freedict_archive(freedict),
            "softcatala": "\n".join(softcatala).encode("utf-8"),
            "apertium": METADIX.format("".join(apertium)).encode("utf-8"),
        }
        for name, data in files.items():
            path = source_path(tmp_path, name)
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(data)
        table = tmp_path / "vocabulary.tsv"
        table.write_text("\n".join(["\t".join(supplement.COLUMNS), *vocabulary]) + "\n", encoding="utf-8")
        monkeypatch.setattr(build, "VOCABULARY", table)
        build.write_tabfile(build.generate(tmp_path), tmp_path / "out.txt")
        return validate.read_tabfile(tmp_path / "out.txt")

    return make
