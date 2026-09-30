import pytest


@pytest.mark.parametrize("lemma,ct,rule", [
    ("αγοράζω", "A", "zo-so"), ("αλλάζω", "A", "zo-xo"), ("μιλάω", "B1", "ao-iso"),
    ("γελάω", "B1", "ao-aso"), ("μπορώ", "B2", "o-eso"), ("οδηγώ", "B2", "o-iso"),
    ("δουλεύω", "A", "evo-epso"), ("γράφω", "A", "labial-pso"), ("κουράζομαι", "MP_A", "mp-zomai-sto"),
    ("θυμάμαι", "MP_B1", "mp-tho"), ("αρνούμαι", "MP_B2", "mp-tho"), ("ζω", "B2", None),
])
def test_cluster(verbs, lemma, ct, rule):
    v = verbs[lemma]
    assert v.conj_type == ct
    assert v.stem_rule == rule


def test_every_verb_classified(verbs):
    assert not [v.lemma for v in verbs.values() if not v.irregular and not v.stem_rule]
