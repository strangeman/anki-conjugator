def test_invariants(verbs):
    for v in verbs.values():
        for slot, ds in v.distractors.items():
            forms = [d.form for d in ds]
            assert len(forms) == len(set(forms)), (v.lemma, slot)
            if slot.startswith("principal."):
                key = slot.split(".")[1]
                correct = (f"{v.principal['imperative_sg'] or '—'} - {v.principal['imperative_pl'] or '—'}"
                           if key == "imperative" else v.principal[key])
                assert len(ds) >= 3, (v.lemma, slot)
            else:
                t, p = slot.split(".")
                correct = v.paradigm[t][p]
            bad = {correct, *v.accept.get(slot, [])}
            assert not bad & set(forms), (v.lemma, slot, bad & set(forms))


def test_b1_variants_not_distractors(verbs):
    ds = {d.form for d in verbs["μιλάω"].distractors["pres.3s"]}
    assert "μιλά" not in ds


def test_cluster_neighbour(verbs):
    forms = {d.form: d.category for d in verbs["αγοράζω"].distractors["principal.aorist"]}
    assert forms.get("αγόραξα") == "cluster"
