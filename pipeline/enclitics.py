"""Verbs with pronouns attached: dir-li, fer-ho, mira'l, anar-se'n.

Only infinitives, gerunds and imperatives take them. The shape depends on how the
verb ends: `mirem-lo`, `portar-me` after a consonant or -u; `mira'l`, `veure'm` after
another vowel.
"""

from __future__ import annotations

LEVELS = ("none", "simple", "double")

AFTER_CONSONANT = "-me -te -se -nos -vos -lo -la -los -les -li -ho -hi -ne".split()
AFTER_VOWEL = "'m 't 's 'ns -us -vos 'l -la 'ls -les -li -ho -hi 'n".split()

_PERSONAL = [
    f"-{first}{second}" for first in ("me", "te", "se") for second in ("'l", "-la", "'ls", "-les", "-li", "'n")
] + [f"-{first}'{second}" for first in "mts" for second in ("ho", "hi")]
_COMMON = [
    *_PERSONAL,
    *"-se'm -se't -se'ns -se-us -li-ho -li'n -li'l -li-la -li'ls -li-les -l'hi -la-hi -les-hi -n'hi".split(),
]
_PLURAL_ENDINGS = "-el -la -els -les -en -ho -hi".split()
DOUBLE_AFTER_CONSONANT = _COMMON + [f"-{p}{end}" for p in ("nos", "vos", "los") for end in _PLURAL_ENDINGS]
DOUBLE_AFTER_VOWEL = _COMMON + [f"{p}{end}" for p in ("'ns", "-us", "-vos", "'ls") for end in _PLURAL_ENDINGS]


# Two pronouns on an imperative (dona-me'l) only for the verbs that are really used so:
# for all 6,000 it would be millions of forms nobody writes.
DOUBLE_IMPERATIVES = set(
    "anar comprar deixar demanar dir donar dur emportar endur ensenyar explicar fer llegir mirar passar portar posar "
    "prendre recordar tornar treure".split()
)


def with_enclitics(lemma: str, form: str, tags: set[str], level: str) -> list[str]:
    """`tags` are the Softcatalà tags of the form; the mood is their third letter."""
    moods = {tag[2] for tag in tags if tag.startswith("V")} & set("NGM")
    if level == "none" or not moods:
        return []
    vowel = form[-1].lower() in "aeioàèéíòóúï"
    groups = list(AFTER_VOWEL if vowel else AFTER_CONSONANT)
    if level == "double" and (moods & set("NG") or lemma.lower() in DOUBLE_IMPERATIVES):
        groups += DOUBLE_AFTER_VOWEL if vowel else DOUBLE_AFTER_CONSONANT
    forms = [form + group for group in groups]
    if "N" in moods and form[0].lower() in "aeiouhàèéíòóú":
        forms += [f"d'{word}" for word in forms]
    return forms
