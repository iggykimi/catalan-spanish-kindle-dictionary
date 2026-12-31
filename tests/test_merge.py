import collections
import re

import build
import merge
import mobi
import pytest
from conftest import pair
from fetch import DEFAULT_WORK, source_path


def opened_by(entries, form):
    return [entry for entry in entries if form in (entry.headword, *entry.forms)]


def text(entry):
    return mobi.plain_text(entry.body)


HAVER = dict(
    freedict=[("ha", "Interjection", "ja"), ("haver", "n", "haberes"), ("haver", "v", "haber")],
    softcatala=["ha ha I", "ha haver VAIP3S00", "havia haver VAII3S00", "havers haver NCMP000", "haver haver VAN00000"],
)


def test_a_headword_that_is_also_a_verb_form_explains_both(make_dictionary):
    entries = make_dictionary(**HAVER)
    (entry,) = opened_by(entries, "ha")
    assert text(entry).startswith("forma de haver : haber")  # the verb, and not the noun `haver`
    assert "haberes" not in text(entry)
    assert "ja" in text(entry)


def test_a_word_with_two_parts_of_speech_is_one_entry_with_the_verb_first(make_dictionary):
    (entry,) = opened_by(make_dictionary(**HAVER), "havia")
    assert entry.headword == "haver"
    assert text(entry).index("haber") < text(entry).index("haberes")


def test_a_form_shared_by_two_words_gets_its_own_entry(make_dictionary):
    entries = make_dictionary(
        freedict=[("emprendre", "v", "emprender"), ("empresa", "n", "empresa"), ("vendre", "v", "vender")],
        softcatala=["empreses emprendre VMP00PF0", "empreses empresa NCFP000", "venen vendre VMIP3P00"],
    )
    (entry,) = opened_by(entries, "empreses")
    assert text(entry) == "forma de empresa : empresa forma de emprendre : emprender"
    assert opened_by(entries, "d'empreses") == [entry]
    assert opened_by(entries, "venen")[0].headword == "vendre"


def test_the_reviewed_list_overrides_the_general_order():
    words = [
        merge.Word("fa", [], [merge.Block("N", "m.", [merge.Sense(["fa"])])]),
        merge.Word("fer", ["fa"], [merge.Block("V", "v.", [merge.Sense(["hacer"])])]),
    ]
    tags = {"fer": {"fa": {"VMIP3S00"}}}

    def first_line(priority):
        (entry,) = opened_by(merge.merge(words, lambda word: tags.get(word, {}), priority), "fa")
        return text(entry)

    assert first_line({}).startswith("m. fa")
    assert first_line({"fa": ("fer", "")}).startswith("forma de fer")


def test_pronominal_verbs_join_the_plain_verb(make_dictionary):
    entries = make_dictionary(
        freedict=[("rentar", "v", "lavar"), ("rentar-se", "v", "lavarse"), ("penedir-se", "v", "arrepentirse")],
        softcatala=["renta rentar VMIP3S00", "penedeix penedir VMIP3S00"],
    )
    (entry,) = opened_by(entries, "renta")
    assert "lavar" in text(entry) and "lavarse" in text(entry)
    assert opened_by(entries, "rentar-se") == [entry]
    assert opened_by(entries, "penedeix")[0].headword == "penedir-se"


def test_an_acronym_does_not_hide_a_word(make_dictionary):
    entries = make_dictionary(
        freedict=[("DIU", "acronym", "DIU"), ("dir", "v", "decir")], softcatala=["diu dir VMIP3S00"]
    )
    (entry,) = opened_by(entries, "diu")
    assert text(entry).startswith("forma de dir : decir")
    assert "DIU" in text(entry)


def test_apertium_and_freedict_meanings_of_the_same_form_are_joined(make_dictionary):
    entries = make_dictionary(
        freedict=[("nova", "n", "noticia")],
        softcatala=["nou nou AQ0MS0", "nova nou AQ0FS0", "nova nova NCFS000"],
        apertium=[pair("nuevo", "nou", "adj")],
    )
    (entry,) = opened_by(entries, "nova")
    assert "noticia" in text(entry) and "nuevo" in text(entry)


def test_an_entry_shows_label_translation_and_then_the_definition(make_dictionary):
    entries = make_dictionary(
        freedict=[
            ("Canadà", "pn", [(["Canadá"], ["Canadà [1] (estat)"])]),
            ("falla", "n", [(["falla", "falla"], ["Fractura de l’escorça]] terrestre"]), (["hoguera"], [])]),
        ],
        softcatala=["falla falla NCFS000"],
    )
    (country,), (falla,) = opened_by(entries, "Canadà"), opened_by(entries, "falla")
    assert country.body == "<div><i>n. pr.</i> Canadá</div><div><small>estat</small></div>"
    assert text(falla) == "f. 1. falla Fractura de l’escorça terrestre 2. hoguera"


@pytest.fixture(scope="module")
def real():
    if not all(source_path(DEFAULT_WORK, name).exists() for name in ("freedict", "softcatala", "apertium")):
        pytest.skip("needs the real sources: python pipeline/fetch.py")
    words, morphology = build.load_words(DEFAULT_WORK)
    before = [(w.headword, list(w.forms), [s for b in w.blocks for s in b.senses]) for w in words]
    return before, merge.merge(words, morphology.forms, merge.read_priority())


def test_nothing_is_lost_in_the_real_dictionary(real):
    """Every gloss and form that goes into the merge comes out, and each form opens one
    entry that explains every word it belongs to."""
    before, entries = real
    entry_of = {}
    for entry in entries:
        for label in {word.lower() for word in (entry.headword, *entry.forms)}:
            assert label not in entry_of, f"{label} opens two entries"
            entry_of[label] = entry
    lemmas = {id(entry): {lemma.lower().removesuffix("-se") for lemma in entry.lemmas()} for entry in entries}
    problems = collections.Counter()
    for headword, forms, senses in before:
        home = entry_of[headword.lower()]
        for sense in senses:
            problems["gloss lost"] += ", ".join(sense.glosses) not in home.body
            problems["definition lost"] += "; ".join(sense.definitions) not in home.body
        for form in forms:
            entry = entry_of.get(form.lower())
            problems["form lost"] += entry is None
            problems["word not explained"] += headword.lower().removesuffix("-se") not in lemmas[id(entry)]
    assert not +problems


def test_the_translation_is_at_hand_in_the_real_dictionary(real):
    _, entries = real
    labels, late, leftovers = set(), [], []
    for entry in entries:
        found = re.findall(r"<i>(.*?)</i>", entry.body)
        labels |= {label for label in found if not label.endswith("</b>:")}
        before_translation = re.match(r"(?:<div><b>[^<]*</b></div>)?<div><i>.*?</i> (?:1\. )?", entry.body)
        if len(text(mobi.Entry("", body=before_translation[0]))) > 40:
            late.append(entry.headword)
        if re.search(r"\[\d|\[\[|\]\]|\{\{|/ˈ", entry.body):
            leftovers.append(entry.headword)
    assert {re.sub(r" \(.*\)", "", label) for label in labels} <= set(build.KIND_OF_LABEL)
    assert len(late) < len(entries) / 100
    assert not leftovers
