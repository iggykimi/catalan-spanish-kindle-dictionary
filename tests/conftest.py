import gzip
import io
import struct
import tarfile

import build
import pytest
import validate
from fetch import source_path

METADIX = '<dictionary><section id="main" type="standard">{}</section></dictionary>'


def freedict_archive(entries: list[tuple[str, str]]) -> bytes:
    """A StarDict archive with the layout FreeDict publishes."""
    index, text = b"", b""
    for headword, body in entries:
        raw = body.encode("utf-8")
        index += headword.encode("utf-8") + b"\0" + struct.pack(">2I", len(text), len(raw))
        text += raw
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:xz") as tar:
        for name, data in (("cat-spa.idx.gz", gzip.compress(index)), ("cat-spa.dict", text)):
            info = tarfile.TarInfo(f"cat-spa/{name}")
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return out.getvalue()


def pair(spanish: str, catalan: str, pos: str, attributes: str = "") -> str:
    tag = f'<s n="{pos}"/>'
    return f"<e{attributes}><p><l>{spanish}{tag}</l><r>{catalan}{tag}</r></p></e>"


@pytest.fixture
def make_dictionary(tmp_path):
    """Run the whole text stage on a handful of source lines and read its output."""

    def make(*, freedict=(), softcatala=(), apertium=()) -> list[validate.mobi.Entry]:
        base = [
            (head, f'<div><font class="grammar" color="green">{pos}</font></div><div>{es}</div>')
            for head, pos, es in freedict
        ]
        files = {
            "freedict": freedict_archive(base),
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
