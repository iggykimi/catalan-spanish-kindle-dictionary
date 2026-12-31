import io
import tarfile

import build
import pytest
import validate
from fetch import source_path

METADIX = '<dictionary><section id="main" type="standard">{}</section></dictionary>'


def freedict_archive(entries: list[tuple[str, str, str]]) -> bytes:
    """A TEI source archive with the layout FreeDict publishes."""
    body = "".join(
        f"<entry><form><orth>{head}</orth></form><gramGrp><pos>{pos}</pos></gramGrp>"
        f'<sense><cit type="trans"><quote>{spanish}</quote></cit></sense></entry>'
        for head, pos, spanish in entries
    )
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
def make_dictionary(tmp_path):
    """Run the whole text stage on a handful of source lines and read its output."""

    def make(*, freedict=(), softcatala=(), apertium=()) -> list[validate.mobi.Entry]:
        files = {
            "freedict": freedict_archive(freedict),
            "softcatala": "\n".join(softcatala).encode("utf-8"),
            "apertium": METADIX.format("".join(apertium)).encode("utf-8"),
        }
        for name, data in files.items():
            path = source_path(tmp_path, name)
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(data)
        build.write_tabfile(build.generate(tmp_path), tmp_path / "out.txt")
        return validate.read_tabfile(tmp_path / "out.txt")

    return make
