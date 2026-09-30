"""Сверка транскрипции учебника со словарями (en/el Wiktionary).

Ловит ошибки OCR/транскрипции и расхождения источников. Результат —
reports/mismatches.md. Сборку не останавливает.
"""

from __future__ import annotations

from dataclasses import dataclass

from gvt.greek import strip_accents
from gvt.ingest.kaikki import DictEntry
from gvt.model import TextbookEntry

FIELD_SLOTS = {
    "future": "fut_simple.1s",
    "aorist": "aor.1s",
    "imperfect": "imperf.1s",
    "imperative_sg": "imp.sg",
    "imperative_pl": "imp.pl",
}


@dataclass
class Check:
    lemma: str
    field: str
    textbook: str
    status: str  # ok | stress | mismatch | nodata
    sources_ok: list[str]
    dict_forms: dict[str, list[str]]


def candidate_lemmas(e: TextbookEntry) -> list[str]:
    c = [e.lemma, *e.variants.get("lemma", [])]
    if e.lemma.endswith("άω"):
        c.append(e.lemma[:-2] + "ώ")
    if e.lemma.endswith("ώ") and not e.lemma.endswith("άω"):
        c.append(e.lemma[:-1] + "άω")
    # у отложительных/медиопассивных словари часто держат таблицу в статье активного глагола
    if e.lemma.endswith("ιέμαι"):
        c += [e.lemma[:-5] + "ώ", e.lemma[:-5] + "άω"]
    elif e.lemma.endswith("ούμαι"):
        c.append(e.lemma[:-5] + "ώ")
    elif e.lemma.endswith("ομαι"):
        c.append(e.lemma[:-4] + "ω")
    return c


def merged(e: TextbookEntry, entries: dict[str, DictEntry]) -> DictEntry | None:
    """Объединить статьи-кандидаты одного словаря в одну."""
    found = [entries[c] for c in candidate_lemmas(e) if c in entries]
    if not found:
        return None
    m = DictEntry(found[0].source, e.lemma)
    for f in found:
        for voice, slots in f.voices.items():
            for slot, forms in slots.items():
                for x in forms:
                    m.add(voice, slot, x)
        m.glosses += [g for g in f.glosses if g not in m.glosses]
        m.header_aorists += f.header_aorists
    return m


def dict_forms(entry: DictEntry | None, voice: str, slot: str) -> list[str]:
    if entry is None:
        return []
    return entry.get(voice, slot)


def check_entry(e: TextbookEntry, dicts: dict[str, dict[str, DictEntry]]) -> list[Check]:
    merged_by_src = {src: merged(e, entries) for src, entries in dicts.items()}
    out: list[Check] = []
    present = [s for s, m in merged_by_src.items() if m is not None]
    if not present:
        out.append(Check(e.lemma, "lemma", e.lemma, "nodata", [], {}))
        return out
    for field, slot in FIELD_SLOTS.items():
        values = [getattr(e, field)] if getattr(e, field) else []
        values += e.variants.get(field, [])
        for val in values:
            forms = {s: dict_forms(m, e.voice, slot) for s, m in merged_by_src.items()}
            ok = [s for s, fs in forms.items() if val in fs]
            if ok:
                status = "ok"
            elif not any(forms.values()):
                status = "nodata"
            elif any(strip_accents(val) == strip_accents(x) for fs in forms.values() for x in fs):
                status = "stress"
            else:
                status = "mismatch"
            out.append(Check(e.lemma, field, val, status, ok, forms))
    return out


def render_report(checks: list[Check]) -> str:
    bad = [c for c in checks if c.status in ("mismatch", "stress")]
    nodata = [c for c in checks if c.status == "nodata"]
    single = [c for c in checks if c.status == "ok" and len(c.sources_ok) == 1]
    lines = [
        "# Сверка учебника со словарями",
        "",
        "Источники: **en** — English Wiktionary (kaikki.org), **el** — Βικιλεξικό (kaikki.org/elwiktionary).",
        "",
        f"- проверено значений: {len(checks)}",
        f"- совпало: {sum(c.status == 'ok' for c in checks)}"
        f" (из них только в одном словаре: {len(single)})",
        f"- расхождения: {len(bad)}",
        f"- нет данных в словарях: {len(nodata)}",
        "",
        "## Расхождения",
        "",
        "| глагол | поле | учебник | тип | en | el |",
        "|---|---|---|---|---|---|",
    ]
    for c in bad:
        en = ", ".join(c.dict_forms.get("en", [])) or "—"
        el = ", ".join(c.dict_forms.get("el", [])) or "—"
        lines.append(f"| {c.lemma} | {c.field} | {c.textbook} | {c.status} | {en} | {el} |")
    lines += ["", "## Нет данных в словарях", "", "| глагол | поле | учебник |", "|---|---|---|"]
    for c in nodata:
        lines.append(f"| {c.lemma} | {c.field} | {c.textbook} |")
    return "\n".join(lines) + "\n"
