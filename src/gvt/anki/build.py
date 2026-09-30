"""Сборка .apkg."""

from __future__ import annotations

import html
import json
import logging
import tempfile
from collections import Counter
from pathlib import Path

import genanki

from gvt import paths
from gvt import examples as ex_mod
from gvt.anki.media import write_media
from gvt.anki.models import DECKS, PARADIGM_FIELDS, VERB_FIELDS, paradigm_model, verb_model
from gvt.distractors import category_stats
from gvt.ingest.textbook import load_textbook
from gvt.model import PERSONS, Verb
from gvt.segment import breakdown
from gvt.theory import SLOT_RULES, load_rules, verb_rule_ids
from gvt.verbs import build_all

log = logging.getLogger(__name__)



def _json(obj) -> str:
    # безопасно для вставки в HTML поля: < > & экранируются внутри JSON
    s = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    return s.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")


def verb_tags(v: Verb) -> list[str]:
    tags = [f"gvt::type::{v.conj_type}", f"gvt::voice::{v.voice}", f"gvt::page::{v.page}"]
    if v.stem_rule:
        tags.append(f"gvt::stem::{v.stem_rule}")
    if v.irregular:
        tags.append("gvt::irregular")
    if v.needs_review:
        tags.append("gvt::needs_review")
    return tags


def examples_json(exs) -> str:
    return _json([e.to_json() for e in exs]) if exs else ""


def verb_fields(v: Verb, augment_mark: int | None, exs=None) -> list[str]:
    p = v.principal
    meta = {
        "rules": verb_rule_ids(v),
        "breakdown": breakdown(v, augment_mark),
        "review_notes": v.review_notes,
        "alt_lemmas": v.alt_lemmas,
    }
    distractors = {
        slot: [d.to_json() for d in ds] for slot, ds in v.distractors.items() if slot.startswith("principal.")
    }
    values = {
        "Lemma": v.lemma,
        "Translation": v.translation,
        "Voice": v.voice,
        "ConjType": v.conj_type,
        "Irregular": "1" if v.irregular else "",
        "StemRule": v.stem_rule or "",
        "Future": p.get("future") or "",
        "Aorist": p.get("aorist") or "",
        "Imperfect": p.get("imperfect") or "",
        "ImperativeSg": p.get("imperative_sg") or "",
        "ImperativePl": p.get("imperative_pl") or "",
        "Infinitive": p.get("infinitive") or "",
        "AugmentHint": v.augment_hint or "",
        "AcceptJSON": _json(v.accept),
        "ParadigmJSON": _json(v.paradigm),
        "DistractorsJSON": _json(distractors),
        "Examples": examples_json(exs),
        "Tags": " ".join(verb_tags(v)),
        "MetaJSON": _json(meta),
    }
    out = []
    for f in VERB_FIELDS:
        val = values[f]
        out.append(val if f.endswith("JSON") or f == "Examples" else html.escape(val, quote=False))
    return out


def paradigm_fields(v: Verb, tense: str, exs=None) -> list[str]:
    forms = v.paradigm[tense]
    meta = {"rules": verb_rule_ids(v), "review_notes": v.review_notes}
    values = {
        "Lemma": v.lemma, "Translation": v.translation, "Tense": tense,
        **{f"P{p}": forms.get(p, "") for p in PERSONS},
        "ConjType": v.conj_type, "StemRule": v.stem_rule or "",
        "AcceptJSON": _json({k: a for k, a in v.accept.items() if k.startswith(tense + ".")}),
        "DistractorsJSON": _json({k.split(".")[1]: [d.to_json() for d in ds]
                                  for k, ds in v.distractors.items() if k.startswith(tense + ".")}),
        "ParadigmJSON": _json(v.paradigm),
        "MetaJSON": _json(meta),
        "Examples": examples_json(exs),
    }
    return [values[f] if f.endswith("JSON") or f == "Examples" else html.escape(values[f], quote=False)
            for f in PARADIGM_FIELDS]


def check_rules(verbs: list[Verb], rule_ids: set[str]) -> list[str]:
    missing = set()
    for v in verbs:
        for r in verb_rule_ids(v):
            if r not in rule_ids:
                missing.add(r)
    for r in SLOT_RULES.values():
        if r not in rule_ids:
            missing.add(r)
    return sorted(missing)


def write_build_report(verbs: list[Verb], notes: dict[str, list[str]], included: list[Verb], out: Path) -> None:
    lines = ["# Отчёт сборки", ""]
    lines.append(f"- глаголов всего: {len(verbs)}, в колоде: {len(included)}")
    lines.append(f"- needs_review (не в колоде): {sum(v.needs_review for v in verbs)}")
    cnt = Counter(v.conj_type for v in included)
    lines.append(f"- по типам: {dict(cnt)}")
    lines.append(f"- иррегулярных: {sum(v.irregular for v in included)}")
    unk = [v.lemma for v in included if not v.irregular and not v.stem_rule]
    lines.append(f"- без кластера и не иррегулярные: {', '.join(unk) or '—'}")
    lines += ["", "## Категории дистракторов (уровни 1–2)", ""]
    for cat, n in category_stats(included).most_common():
        lines.append(f"- {cat}: {n}")
    lines += ["", "## needs_review", ""]
    for v in verbs:
        if v.needs_review:
            lines.append(f"- **{v.lemma}**: " + "; ".join(v.review_notes))
    lines += ["", "## Генератор vs словари (информативно)", ""]
    for lemma, ns in notes.items():
        lines.append(f"- **{lemma}**: " + "; ".join(ns))
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_deck(out: Path, *, limit: int = 0, lemmas: list[str] | None = None,
               include_unreviewed: bool = False, levels: tuple[str, ...] = ("1", "3")) -> Path:
    result = build_all()
    verbs = result.verbs
    marks = {e.lemma: e.augment_mark for e in load_textbook(paths.TEXTBOOK_CSV)}

    rules = load_rules()
    missing = check_rules(verbs, set(rules))
    if missing:
        raise SystemExit(f"нет правил в theory/rules: {missing}")

    included = [v for v in verbs if include_unreviewed or not v.needs_review]
    if lemmas:
        included = [v for v in included if v.lemma in lemmas]
    if limit:
        included = included[:limit]

    exs = ex_mod.find_examples(verbs) if ex_mod.available() else {}
    if not exs:
        log.warning("нет data/tatoeba — примеры не добавлены (gvt ingest)")
    paths.REPORTS.mkdir(exist_ok=True)
    write_build_report(verbs, result.notes, included, paths.REPORTS / "build.md")
    with (paths.REPORTS / "build.md").open("a", encoding="utf-8") as f:
        f.write(f"\n## Примеры (Tatoeba)\n\n- глаголов с примерами: {sum(v.lemma in exs for v in included)}"
                f" из {len(included)}\n- без примеров: "
                f"{', '.join(v.lemma for v in included if v.lemma not in exs) or '—'}\n")

    models = {"mcq": verb_model("mcq"), "type": verb_model("type")}
    pmodel = paradigm_model()
    unknown = set(levels) - set(DECKS)
    if unknown:
        raise SystemExit(f"неизвестные уровни: {sorted(unknown)}; доступны: {sorted(DECKS)}")
    decks = {lvl: genanki.Deck(did, name) for lvl, (did, name) in DECKS.items() if lvl in levels}
    for v in included:
        fields = verb_fields(v, marks.get(v.lemma), exs.get(v.lemma))
        tags = verb_tags(v)
        if "3" in decks:
            for tense in ("pres", "imperf", "aor", "fut_simple"):
                if not v.paradigm.get(tense):
                    continue
                decks["3"].add_note(genanki.Note(
                    model=pmodel, fields=paradigm_fields(v, tense, exs.get(v.lemma)),
                    tags=tags + [f"gvt::tense::{tense}"],
                    guid=genanki.guid_for("gvt-paradigm", v.lemma, tense, "mcq"),
                ))
        for lvl, mode in (("1", "mcq"), ("2", "type")):
            if lvl not in decks:
                continue
            decks[lvl].add_note(genanki.Note(
                model=models[mode], fields=fields, tags=tags,
                guid=genanki.guid_for("gvt-verb", v.lemma, mode),
            ))

    tmp = Path(tempfile.mkdtemp(prefix="gvt-media-"))
    media = [str(p) for p in write_media(tmp)]

    out.parent.mkdir(parents=True, exist_ok=True)
    pkg = genanki.Package(list(decks.values()))
    pkg.media_files = media
    pkg.write_to_file(str(out))
    n_cards = sum(len(d.notes) for d in decks.values())
    print(f"{out}: {len(included)} глаголов, {n_cards} заметок, уровни {','.join(levels)}; "
          "отчёт → reports/build.md")
    return out
