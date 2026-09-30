"""Мердж: учебник + словари + overrides → список Verb (спека §3.3)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from gvt import paths
from gvt.classify import classify
from gvt.distractors import attach
from gvt.greek import strip_accents
from gvt.ingest import kaikki
from gvt.ingest.textbook import load_textbook
from gvt.model import TextbookEntry, Verb
from gvt.paradigm import merge_paradigm
from gvt.validate import check_entry, merged


def load_overrides(path: Path = paths.OVERRIDES) -> dict[str, dict]:
    if not path.exists():
        return {}
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    review = raw.pop("_review", {}) or {}
    out: dict[str, dict] = {k: dict(v or {}) for k, v in raw.items()}
    for lemma, extra in review.items():
        out.setdefault(lemma, {}).update(extra or {})
    return out


def _uniq(xs) -> list[str]:
    return [x for x in dict.fromkeys(x for x in xs if x)]


@dataclass
class BuildResult:
    verbs: list[Verb]
    notes: dict[str, list[str]]


def build_verb(e: TextbookEntry, dicts: dict[str, dict[str, kaikki.DictEntry]], ov: dict) -> tuple[Verb, list[str]]:
    cls = classify(e)
    conj = ov.get("type", cls.conj_type)
    dict_entries = [m for m in (merged(e, dicts[s]) for s in ("en", "el") if s in dicts) if m]

    # словарю доверяем против генератора только для неправильных глаголов
    # (у правильных генератор от форм учебника надёжнее; в словарях бывают опечатки)
    trust = ov.get("paradigm_source", "auto") != "generator" and (
        cls.irregular or strip_accents(e.lemma).endswith(("εω", "ουω", "ωω", "αιω"))
    )
    par, acc, notes, inf, dict_inf = merge_paradigm(e, conj, dict_entries, trust_dict=trust)
    impersonal = e.lemma == "βρέχει"
    if impersonal:
        par = {t: {"3s": f["3s"]} for t, f in par.items() if "3s" in f}
        par["pres"] = {"3s": e.lemma}
        par["fut_cont"] = {"3s": "θα " + e.lemma}

    def dict_1s(slot: str) -> list[str]:
        out: list[str] = []
        for d in dict_entries:
            out += d.get(e.voice, slot)
        return out

    extra = ov.get("accept_extra", {}) or {}
    accept: dict[str, list[str]] = {k: v for k, v in acc.items()}
    principal = {
        "future": e.future,
        "aorist": e.aorist,
        "imperfect": e.imperfect,
        "imperative_sg": e.imperative_sg,
        "imperative_pl": e.imperative_pl,
        "infinitive": inf,
    }
    for fld, slot in (("future", "fut_simple.1s"), ("aorist", "aor.1s"), ("imperfect", "imperf.1s")):
        cand = [*e.variants.get(fld, []), *dict_1s(slot), *extra.get(fld, [])]
        accept[f"principal.{fld}"] = [x for x in _uniq(cand) if x != principal[fld]]
    accept["principal.infinitive"] = [x for x in _uniq([*dict_inf, *extra.get("infinitive", [])]) if x != inf]

    sg_opts = _uniq([e.imperative_sg, *e.variants.get("imperative_sg", []), *dict_1s("imp.sg")])
    pl_opts = _uniq([e.imperative_pl, *e.variants.get("imperative_pl", []), *dict_1s("imp.pl")])
    main_imp = f"{e.imperative_sg or '—'} - {e.imperative_pl or '—'}"
    imp_acc = [f"{s} - {p}" for s in (sg_opts or ["—"]) for p in (pl_opts or ["—"])]
    imp_acc += extra.get("imperative", [])
    accept["principal.imperative"] = [x for x in _uniq(imp_acc) if x != main_imp]

    # ревью расхождений со словарями
    checks = check_entry(e, dicts)
    problems = [c for c in checks if c.status in ("mismatch", "stress")]
    reviewed = bool(ov.get("reviewed"))
    needs_review = bool(problems) and not reviewed
    review_notes = [f"{c.field}: учебник «{c.textbook}», словари: "
                    f"{', '.join(x for fs in c.dict_forms.values() for x in fs) or '—'}" for c in problems]
    if ov.get("review_note"):
        review_notes.append("ревью: " + ov["review_note"])

    glosses = [g for d in dict_entries for g in d.glosses]
    translation = ov.get("translation") or (glosses[0] if glosses else "")

    v = Verb(
        lemma=e.lemma,
        voice=e.voice,
        translation=translation,
        conj_type=conj,
        irregular=bool(ov.get("irregular", cls.irregular)),
        stem_rule=ov.get("stem_rule", cls.stem_rule),
        principal=principal,
        accept={k: v for k, v in accept.items() if v},
        augment_hint=cls.augment_hint,
        paradigm=par,
        needs_review=needs_review,
        review_notes=review_notes,
        page=e.page,
        impersonal=impersonal,
        alt_lemmas=e.variants.get("lemma", []),
    )
    v.augment = cls.augment  # type: ignore[attr-defined]
    if not dict_entries:
        notes.append("нет ни одной словарной статьи — парадигма только из генератора")
    attach(v)
    return v, notes


def build_all(textbook: Path = paths.TEXTBOOK_CSV) -> BuildResult:
    dicts = kaikki.load_dicts(paths.KAIKKI)
    overrides = load_overrides()
    verbs: list[Verb] = []
    notes: dict[str, list[str]] = {}
    for e in load_textbook(textbook):
        v, n = build_verb(e, dicts, overrides.get(e.lemma, {}))
        verbs.append(v)
        if n:
            notes[e.lemma] = n
    return BuildResult(verbs, notes)
