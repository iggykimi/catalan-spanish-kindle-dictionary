import pathlib

import mobi
import pytest
import validate

ROOT = pathlib.Path(__file__).resolve().parent.parent
PUBLISHED = ROOT / "dictionaries" / "catalan-spanish-dictionary-v1.0.0.mobi"


@pytest.fixture(scope="module")
def published() -> mobi.Dictionary:
    return mobi.read_dictionary(PUBLISHED)


def forms_of(dictionary: mobi.Dictionary, headword: str) -> list[set[str]]:
    return [set(e.forms) for e in dictionary.entries if e.headword == headword]


def test_reads_a_file_compiled_by_kindlegen(published):
    assert len(published.entries) == 54_561
    assert sum(len(e.forms) for e in published.entries) == 445_353
    assert {"cases", "casa's"} & forms_of(published, "casa")[0] == {"cases"}
    assert {"tinc", "tingut", "tindria"} <= forms_of(published, "tenir")[0]


def test_published_dictionary_lost_the_forms_of_common_verbs(published):
    assert forms_of(published, "anar") == [set()]
    unresolved = {word for word, _ in validate.check_control_words(published, validate.read_control_words())}
    assert {"vaig", "està", "s'ha", "obria"} <= unresolved
    assert not {"tinc", "l'amic", "nens"} & unresolved


def dictionary_of(*entries: mobi.Entry) -> mobi.Dictionary:
    compiled = [mobi.Entry(e.headword, e.forms, f"<b>{e.headword}</b><br>{e.body}") for e in entries]
    return mobi.Dictionary("t", {}, compiled)


def test_reports_each_kind_of_loss():
    expected = [
        mobi.Entry("anar", ["vaig", "anem"], "ir"),
        mobi.Entry("obrir", ["obre", "obria"], "abrir"),
        mobi.Entry("casa", ["cases"], "casa"),
        mobi.Entry("sol", [], "sol"),
    ]
    compiled = dictionary_of(
        mobi.Entry("anar", [], "ir"),
        mobi.Entry("obrir", ["obre"], "abrir"),
        mobi.Entry("casa", ["cases"], "otra glosa"),
        mobi.Entry("sol", [], "sol"),
    )
    report = validate.compare(compiled, expected)
    assert report.without_forms == ["anar"]
    assert report.with_fewer_forms == ["obrir"]
    assert report.missing_entries == ["casa"]
    assert report.forms_lost == 4
    assert not report.ok


def test_homographs_are_told_apart_by_their_text():
    noun, verb = mobi.Entry("haver", ["havers"], "haberes"), mobi.Entry("haver", ["ha"], "haber")
    assert validate.compare(dictionary_of(verb, noun), [noun, verb]).ok
    swapped = dictionary_of(mobi.Entry("haver", ["ha"], "haberes"), mobi.Entry("haver", ["havers"], "haber"))
    assert validate.compare(swapped, [noun, verb]).forms_lost == 2


def test_the_metadata_that_make_it_a_dictionary_are_required():
    written_by_kindling = {105: [b"Dictionaries"], 531: [b"ca"], 532: [b"es"]}
    assert validate.check_metadata(mobi.Dictionary("t", written_by_kindling, [])) == []
    assert len(validate.check_metadata(mobi.Dictionary("t", {105: [b"Dictionaries"], 531: [b"es"]}, []))) == 2
