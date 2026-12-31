import build
import mobi
import pytest
import supplement
from conftest import pair

HEADER = "lemma\tpos\ttranslation\tlabel\tforms\trank\treason\n"


def text(entries, headword):
    return " | ".join(mobi.plain_text(entry.body) for entry in entries if entry.headword == headword)


def test_apertium_completes_the_entries_and_adds_phrases_and_names(make_dictionary):
    entries = make_dictionary(
        freedict=[("sota", "n", "sota"), ("gat", "n", "gato")],
        softcatala=["sota sota NCFS000", "gat gat NCMS000"],
        apertium=[
            pair("bajo", "sota", "pr"),
            pair("minino", "gat", "n"),
            pair("poner<b/>fin", "posar<b/>fi", "vblex"),
            pair("Hungría", "Hongria", "np"),
            pair("Uruguay", "l'Uruguai", "np"),
            pair("Sabadell", "Sabadell", "np"),
            pair("verdosamente", "verdosencament", "adv"),
            pair("alguno_negativo", "gens<b/>ni<b/>mica", "det"),
            pair("cascarrabias", "rondinaire", "n", ' r="LR"'),
        ],
    )
    assert "bajo" in text(entries, "sota") and "f. sota" in text(entries, "sota")
    assert "minino" not in text(entries, "gat")
    assert text(entries, "posar fi") == "v. poner fin"
    assert text(entries, "Hongria") == "n. pr. Hungría"
    assert text(entries, "Uruguai") == "n. pr. Uruguay"
    assert not any(text(entries, w) for w in ("Sabadell", "verdosencament", "gens ni mica", "rondinaire"))


def test_regular_derivatives_point_to_their_base(make_dictionary):
    entries = make_dictionary(
        freedict=[
            ("estona", "n", "rato"),
            ("camí", "n", "camino"),
            ("ric", "adj", "rico"),
            ("amable", "adj", "amable"),
            ("gala", "n", "gala"),
            ("mul", "n", "mulo"),
        ],
        softcatala=[
            "estona estona NCFS000",
            "estoneta estoneta NCFS000",
            "estonetes estoneta NCFP000",
            "camí camí NCMS000",
            "caminet caminet NCMS000",
            "ric ric AQ0MS0",
            "rica ric AQ0FS0",
            "riquíssim riquíssim AQAMS0",
            "ricament ricament RG",
            "amable amable AQ0CS0",
            "amabilíssim amabilíssim AQAMS0",
            "mul mul NCMS000",
            "muleta muleta NCFS000",
            "gala gala NCFS000",
        ],
    )
    assert text(entries, "estoneta") == "dim. de estona : rato"
    assert text(entries, "caminet") == "dim. de camí : camino"
    assert text(entries, "riquíssim") == "superl. de ric : rico"
    assert text(entries, "amabilíssim") == "superl. de amable : amable"
    assert text(entries, "ricament") == "adv. de ric : rico"
    assert not text(entries, "muleta")  # not a small mule
    assert "estonetes" in next(e.forms for e in entries if e.headword == "estoneta")


def test_the_supplement_table_is_imported(tmp_path, make_dictionary, monkeypatch):
    table = tmp_path / "supplement.tsv"
    table.write_text(
        HEADER
        + "eixe\tdet.\tese\tval.\teixa|eixos|eixes\t120\tfrequent in Valencian novels\n"
        + "gat\tm.\tgato\t\tgatot\t\talready there\n"
        + "ostres\tinterj.\tostras, caramba\t\t\t800\tdialogue\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(build, "SUPPLEMENT", table)
    entries = make_dictionary(freedict=[("gat", "n", "gato")], softcatala=["gat gat NCMS000"])
    assert text(entries, "eixe") == "det. (val.) ese"
    assert "eixos" in next(e.forms for e in entries if e.headword == "eixe")
    assert text(entries, "ostres") == "interj. ostras, caramba"
    assert text(entries, "gat") == "m. gato"
    assert "gatot" in next(e.forms for e in entries if e.headword == "gat")


@pytest.mark.parametrize(
    ("line", "complaint"),
    [
        ("mot\tsubst.\tpalabra\t\t\t\t", "unknown part of speech"),
        ("mot\tm.\t\t\t\t\t", "empty lemma or translation"),
        ("mot\tm.\tpalabra\t\t\t\t\nmot\tm.\tvoz\t\t\t\t", "is repeated"),
        ("mot\tm.\tpalabra", "expected the columns"),
    ],
)
def test_a_mistake_in_the_supplement_stops_the_build(tmp_path, line, complaint):
    table = tmp_path / "supplement.tsv"
    table.write_text(HEADER + line + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match=complaint):
        supplement.read_supplement(table, build.KIND_OF_LABEL)
