import pytest

P = ["1s", "2s", "3s", "1p", "2p", "3p"]


@pytest.mark.parametrize("lemma,tense,forms", [
    ("γράφω", "aor", "έγραψα έγραψες έγραψε γράψαμε γράψατε έγραψαν"),
    ("γράφω", "imperf", "έγραφα έγραφες έγραφε γράφαμε γράφατε έγραφαν"),
    ("μιλάω", "pres", "μιλάω μιλάς μιλάει μιλάμε μιλάτε μιλάνε"),
    ("μιλάω", "imperf", "μιλούσα μιλούσες μιλούσε μιλούσαμε μιλούσατε μιλούσαν"),
    ("αναφέρω", "aor", "ανέφερα ανέφερες ανέφερε αναφέραμε αναφέρατε ανέφεραν"),
    ("βλέπω", "fut_simple", "δω δεις δει δούμε δείτε δουν"),
    ("λέω", "pres", "λέω λες λέει λέμε λέτε λένε"),
    ("ζω", "pres", "ζω ζεις ζει ζούμε ζείτε ζουν"),
    ("ελπίζω", "aor", "ήλπισα ήλπισες ήλπισε ελπίσαμε ελπίσατε ήλπισαν"),
    ("θυμάμαι", "aor", "θυμήθηκα θυμήθηκες θυμήθηκε θυμηθήκαμε θυμηθήκατε θυμήθηκαν"),
    ("έρχομαι", "pres", "έρχομαι έρχεσαι έρχεται ερχόμαστε έρχεστε έρχονται"),
    ("γαρνίρω", "aor", "γαρνίρισα γαρνίρισες γαρνίρισε γαρνιρίσαμε γαρνιρίσατε γαρνίρισαν"),
])
def test_paradigm(verbs, lemma, tense, forms):
    assert [verbs[lemma].paradigm[tense][p] for p in P] == forms.split()


def test_principal_consistency(verbs):
    """1sg из парадигмы == главные формы учебника (§3.3.4)."""
    for v in verbs.values():
        for key, tense in (("aorist", "aor"), ("imperfect", "imperf"), ("future", "fut_simple")):
            if v.principal[key] and not v.impersonal:
                assert v.paradigm[tense]["1s"] == v.principal[key], v.lemma


def test_derived(verbs):
    v = verbs["γράφω"]
    assert v.paradigm["perf"]["1p"] == "έχουμε γράψει"
    assert v.paradigm["pluperf"]["3s"] == "είχε γράψει"
    assert v.paradigm["fut_perf"]["1s"] == "θα έχω γράψει"
    assert v.paradigm["fut_cont"]["2s"] == "θα γράφεις"
    assert verbs["αισθάνομαι"].principal["infinitive"] == "αισθανθεί"


def test_no_verb_needs_review(verbs):
    assert not [v.lemma for v in verbs.values() if v.needs_review]
