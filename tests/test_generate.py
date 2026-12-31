"""One test per defect found in the v1.0.0 pipeline, all through the real text stage."""

import enclitics
import mobi
from conftest import pair


def forms(entries, headword):
    return {form for entry in entries if entry.headword == headword for form in entry.forms}


def text(entries, headword):
    return " | ".join(mobi.plain_text(entry.body) for entry in entries if entry.headword == headword)


def test_words_from_apertium_get_apostrophe_forms(make_dictionary):
    entries = make_dictionary(
        softcatala=["autor autor NCMS000", "autors autor NCMP000"], apertium=[pair("autor", "autor", "n")]
    )
    assert {"l'autor", "d'autor", "d'autors"} <= forms(entries, "autor")


def test_numbered_lemmas_are_the_same_word(make_dictionary):
    entries = make_dictionary(freedict=[("cas", "n", "caso")], softcatala=["cas cas_1 NCMS000", "casos cas_1 NCMP000"])
    assert "casos" in forms(entries, "cas")


def test_supplement_adds_its_forms_to_an_existing_entry(make_dictionary):
    entries = make_dictionary(freedict=[("ho", "pronoun", "lo")])
    assert {"m'ho", "t'ho", "s'ho"} <= forms(entries, "ho")
    assert "lo" in text(entries, "ho")


def test_apertium_keeps_the_spaces_of_a_translation(make_dictionary):
    entries = make_dictionary(
        softcatala=["arítjol arítjol NCMS000"],
        apertium=[pair("zarzaparrilla<b/>de<b/>España", "arítjol", "n")],
    )
    assert "zarzaparrilla de España" in text(entries, "arítjol")


def test_translations_valid_only_from_spanish_give_way_to_a_correct_one(make_dictionary):
    entries = make_dictionary(
        softcatala=["barana barana NCFS000", "ganyota ganyota NCFS000"],
        apertium=[
            pair("baranda", "barana", "n", ' r="LR"'),
            pair("barandilla", "barana", "n"),
            pair("mueca", "ganyota", "n", ' r="LR"'),
        ],
    )
    assert "barandilla" in text(entries, "barana")
    assert "baranda" not in text(entries, "barana").split()
    assert "mueca" in text(entries, "ganyota")  # nothing better to show


def test_every_apertium_translation_is_kept(make_dictionary):
    entries = make_dictionary(
        softcatala=["esquerp esquerp AQ0MS0"],
        apertium=[pair("arisco", "esquerp", "adj"), pair("huraño", "esquerp", "adj"), pair("huraño", "esquerp", "n")],
    )
    assert "arisco" in text(entries, "esquerp") and "huraño" in text(entries, "esquerp")
    assert text(entries, "esquerp").count("huraño") == 2  # once as an adjective, once as a noun


def test_apertium_pronouns_prepositions_and_interjections_are_used(make_dictionary):
    entries = make_dictionary(
        softcatala=["quelcom quelcom PI0CS000", "envers envers SPS00", "oh oh I"],
        apertium=[pair("algo", "quelcom", "prn"), pair("hacia", "envers", "pr"), pair("oh", "oh", "ij")],
    )
    assert "algo" in text(entries, "quelcom")
    assert "hacia" in text(entries, "envers")
    assert "oh" in text(entries, "oh")


def test_accent_variants_never_take_the_word_of_another_lemma(make_dictionary):
    entries = make_dictionary(
        freedict=[
            ("vendre", "v", "vender"),
            ("mà", "n", "mano"),
            ("cafè", "n", "café"),
            ("cubà", "n", "cubano"),
        ],
        softcatala=[
            "venguin vendre VMSP3P00",
            "vénguin venir VMSI3P00",
            "mà mà NCFS000",
            "ma el DP1FSS",
            "cubà cubà NCMS000",
            "Cuba Cuba NPFSG00",
            "cafè cafè NCMS000",
            "cafès cafè NCMP000",
        ],
    )
    assert "vénguin" not in forms(entries, "vendre")
    assert "ma" not in forms(entries, "mà")
    assert "cuba" not in forms(entries, "cubà")
    assert {"cafe", "cafes"} <= forms(entries, "cafè")


def test_common_nouns_do_not_take_n(make_dictionary):
    entries = make_dictionary(
        freedict=[("amic", "n", "amigo"), ("obrir", "v", "abrir"), ("Antoni", "n", "Antonio")],
        softcatala=[
            "amic amic NCMS000",
            "amics amic NCMP000",
            "obre obrir VMIP3S00",
            "Antoni Antoni NPMSSP00",
        ],
    )
    assert {"l'amic", "d'amic", "d'amics"} <= forms(entries, "amic")
    assert not {"n'amic", "n'amics", "l'amics"} & forms(entries, "amic")
    assert "n'Antoni" in forms(entries, "Antoni")  # personal article
    assert {"n'obre", "s'obre", "m'obre"} <= forms(entries, "obrir")


def test_sobte_is_not_a_fright(make_dictionary):
    entries = make_dictionary()
    assert "de repente" in text(entries, "sobte")
    assert "susto" not in text(entries, "sobte")


def test_long_paradigms_are_not_cut(make_dictionary):
    endings = [a + b for a in "abcdefghijklmnopqrst" for b in "abcdefghijklmnopqrstuvwxy"]
    paradigm = [f"obr{e} obrir VMIP3S00" for e in endings] + ["obrírem-incommensurable obrir VMIF1P00"]
    entries = make_dictionary(freedict=[("obrir", "v", "abrir")], softcatala=paradigm)
    assert {f"s'obr{e}" for e in endings} <= forms(entries, "obrir")
    assert "obrírem-incommensurable" in forms(entries, "obrir")


def test_enclitics_follow_the_ending_of_the_verb():
    def attached(form, tag, level="simple", lemma="parlar"):
        return set(enclitics.with_enclitics(lemma, form, {tag}, level))

    assert {"dir-li", "dir-ho", "dir-me"} <= attached("dir", "VMN00000")
    assert {"mira'l", "mira'm", "mira-la"} <= attached("mira", "VMM02S00")
    assert {"mireu-lo", "mireu-vos"} <= attached("mireu", "VMM02P00")
    assert "mira-lo" not in attached("mira", "VMM02S00")
    assert "d'obrir-la" in attached("obrir", "VMN00000")
    assert {"anar-se'n", "d'anar-hi"} <= attached("anar", "VMN00000", "double")
    assert {"dona-me'l", "dona'ns-en"} <= attached("dona", "VMM02S00", "double", "donar")
    assert "parla-me'l" not in attached("parla", "VMM02S00", "double")
    assert not attached("parla", "VMIP3S00", "double")


def test_anar_se_n_has_its_own_meaning(make_dictionary):
    entries = make_dictionary(freedict=[("anar", "v", "ir")], softcatala=["anar anar VMN00000", "vés anar VMM02S00"])
    assert "irse" in text(entries, "anar-se'n")
    assert "vés-te'n" in forms(entries, "anar-se'n")
