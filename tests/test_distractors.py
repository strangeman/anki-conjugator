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


def test_stress_twins(verbs):
    """Ударные варианты: в пределах трёх последних слогов, каждый — двойник верной формы или дистрактора."""
    from gvt.greek import stress_index, strip_accents

    for v in verbs.values():
        for slot, ds in v.distractors.items():
            forms = {d.form for d in ds if d.category != "stress"}
            for d in ds:
                if d.category != "stress":
                    continue
                assert d.of, (v.lemma, slot, d.form)
                assert d.of in forms or not any(x.form == d.of for x in ds), (v.lemma, slot, d)
                assert strip_accents(d.form) == strip_accents(d.of), (v.lemma, slot, d)
                w = d.form.split(" - ")[0]
                assert (stress_index(w) or 0) <= 2, (v.lemma, slot, d.form)
    forms = {d.form: d for d in verbs["αγοράζω"].distractors["aor.2s"]}
    assert "άγορασες" not in forms
    assert forms["αγοράσες"].of == "αγόρασες"
