import mobi
import pytest
from conftest import pair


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


@pytest.fixture
def with_vocabulary(make_dictionary):
    def make(*rows):
        return make_dictionary(
            freedict=[
                ("sota", "n", "sota"),
                ("corder", "n", "cordelero"),
                ("anar", "v", "ir"),
                ("bufar", "v", "soplar"),
                ("prostituta", "n", "prostituta"),
            ],
            softcatala=[
                "sota sota NCFS000",
                "corder corder NCMS000",
                "anar anar VMN00000",
                "vaig anar VMIP1S00",
                "bufar bufar VMN00000",
                "bufa bufar VMIP3S00",
                "bufa bufa NCFS000",
                "prostituta prostituta NCFS000",
            ],
            apertium=[pair("ese", "eixe", "det")],
            vocabulary=rows,
        )

    return make


def test_the_action_of_each_row_decides_what_it_does(with_vocabulary):
    entries = with_vocabulary(
        "ostres\tinterj.\tostras, caramba\t\tòstia\tinterj\tnueva",
        "sota\tprep.\tbajo, debajo de\t\t\tacepcion\tacepcion",
        "corder\tm.\tcordero\tval.\t\tacepcion\tacepcion",
        "eixe\tdet.\tese\tval.\t\tetiqueta\tetiqueta",
        "prostituta\tf.\tprostituta\t\tprostitutes\tlexico\tformas",
    )
    assert text(entries, "ostres") == "interj. ostras, caramba"
    assert "òstia" in next(e.forms for e in entries if e.headword == "ostres")
    assert text(entries, "sota") == "prep. bajo, debajo de f. sota"  # the usual meaning goes first
    assert text(entries, "corder") == "m. cordelero m. (val.) cordero"  # a labelled one, last
    assert text(entries, "eixe") == "det. (val.) ese"
    assert text(entries, "prostituta") == "f. prostituta"
    assert "prostitutes" in next(e.forms for e in entries if e.headword == "prostituta")


def test_a_new_word_that_is_already_there_is_one_more_sense(with_vocabulary):
    entries = with_vocabulary(
        "corder\tm.\tCordelero\t\t\tlexico\tnueva",
        "sota\tadv.\tdebajo\t\t\tlexico\tnueva",
    )
    assert text(entries, "corder") == "m. cordelero"
    assert "f. sota" in text(entries, "sota") and "adv. debajo" in text(entries, "sota")


def test_only_the_grammar_rows_take_a_form_from_the_word_that_had_it(with_vocabulary):
    entries = with_vocabulary(
        "bufa\tf.\tvejiga\t\t\tlexico\tnueva",
        "vaig\tv.\tforma el pasado\t\t\tgramatica\tnueva",
    )
    assert text(entries, "bufa").startswith("forma de bufar")
    assert "vejiga" in text(entries, "bufa")
    assert text(entries, "vaig") == "v. forma el pasado forma de anar : ir"


@pytest.mark.parametrize(
    ("row", "complaint"),
    [
        ("mot\tm.\tpalabra\t\t\tlexico\tborrar", "unknown action"),
        ("mot\tm.\tpalabra\t\t\tacepcion\tacepcion", "not in the dictionary"),
        ("mot\tm.\tpalabra\tval.\t\tetiqueta\tetiqueta", "not in the dictionary"),
        ("mot\tm.\tpalabra\t\tmots\tlexico\tformas", "not in the dictionary"),
        ("sota\tv.\tpalabra\t\tsotes\tlexico\tformas", "has no v."),
        ("mot\tsubst.\tpalabra\t\t\tlexico\tnueva", "unknown part of speech"),
        ("mot\tm.\t\t\t\tlexico\tnueva", "empty lemma or translation"),
        ("mot\tm.\tpalabra", "expected the columns"),
    ],
)
def test_a_mistake_in_the_table_stops_the_build(with_vocabulary, row, complaint):
    with pytest.raises(ValueError, match=complaint):
        with_vocabulary(row)
