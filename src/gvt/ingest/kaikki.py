"""Загрузка словарных парадигм из выгрузок Wiktionary (kaikki.org / wiktextract).

Два независимых словаря:
  * en — English Wiktionary, Greek dictionary:
        https://kaikki.org/dictionary/Greek/kaikki.org-dictionary-Greek.jsonl
  * el — Βικιλεξικό (Greek Wiktionary), raw dump:
        https://kaikki.org/elwiktionary/raw-wiktextract-data.jsonl.gz

Полные выгрузки большие, поэтому `extract_subset` один раз прогоняет их и
сохраняет только записи нужных лемм в data/kaikki/subset_{en,el}.jsonl.

Нормализованная форма результата (DictEntry):
    voices[voice][slot] -> list[str], где voice ∈ {"active","mediopassive"},
    slot ∈ {"pres.1s", …, "imperf.3p", "aor.*", "fut_simple.*", "imp.sg", "imp.pl", "inf"}.
Первый элемент списка — основная форма словаря, остальные — варианты.
"""

from __future__ import annotations

import gzip
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Iterator

from gvt.greek import nfc

EN_URL = "https://kaikki.org/dictionary/Greek/kaikki.org-dictionary-Greek.jsonl"
EL_URL = "https://kaikki.org/elwiktionary/raw-wiktextract-data.jsonl.gz"
EN_FILE = "kaikki.org-dictionary-Greek.jsonl"
EL_FILE = "el-raw-wiktextract-data.jsonl.gz"

PERSON_TAGS = {
    ("first-person", "singular"): "1s",
    ("second-person", "singular"): "2s",
    ("third-person", "singular"): "3s",
    ("first-person", "plural"): "1p",
    ("second-person", "plural"): "2p",
    ("third-person", "plural"): "3p",
}
EL_PERSON = {
    "α' ενικ.": "1s", "β' ενικ.": "2s", "γ' ενικ.": "3s",
    "α' πληθ.": "1p", "β' πληθ.": "2p", "γ' πληθ.": "3p",
}


@dataclass
class DictEntry:
    source: str  # "en" | "el"
    lemma: str
    voices: dict[str, dict[str, list[str]]] = field(default_factory=dict)
    glosses: list[str] = field(default_factory=list)
    header_aorists: list[str] = field(default_factory=list)

    def add(self, voice: str, slot: str, form: str) -> None:
        # в Βικιλεξικό варианты иногда в одной ячейке: «άφησε, άσε, άσ'», «δείτε και δέστε»
        for part in re.split(r",\s*|\s+και\s+|\s*/\s*", nfc(form.strip())):
            part = part.strip()
            if not part or part in ("-", "—", "‑") or part.endswith("'"):
                continue
            lst = self.voices.setdefault(voice, {}).setdefault(slot, [])
            if part not in lst:
                lst.append(part)

    def get(self, voice: str, slot: str) -> list[str]:
        return self.voices.get(voice, {}).get(slot, [])

    def has_table(self, voice: str) -> bool:
        return bool(self.voices.get(voice))


def _open(path: Path) -> Iterator[str]:
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8") as f:
            yield from f
    else:
        with path.open(encoding="utf-8") as f:
            yield from f


def extract_subset(src: Path, dst: Path, words: set[str], *, lang_code: str | None = None) -> int:
    """Скопировать из полной выгрузки только глагольные записи для `words`."""
    n = 0
    word_re = re.compile(r'"word": "([^"]*)"')
    with dst.open("w", encoding="utf-8") as out:
        for line in _open(src):
            # быстрый префильтр до json.loads: хоть одно "word" из нужных
            if not any(m in words for m in word_re.findall(line)):
                continue
            d = json.loads(line)
            if d.get("word") not in words or d.get("pos") != "verb":
                continue
            if lang_code and d.get("lang_code") != lang_code:
                continue
            out.write(json.dumps(d, ensure_ascii=False) + "\n")
            n += 1
    return n


def _read_jsonl(path: Path) -> Iterable[dict]:
    for line in _open(path):
        line = line.strip()
        if line:
            yield json.loads(line)


# ---------------------------------------------------------------- en.wiktionary


def _en_slot(tags: set[str]) -> str | None:
    if tags & {"subjunctive", "participle", "progressive", "continuative", "romanization",
               "table-tags", "inflection-template"}:
        return None
    if "infinitive-aorist" in tags:
        return "inf"
    person = next((p for (a, b), p in PERSON_TAGS.items() if a in tags and b in tags), None)
    if "imperative" in tags:
        if "perfective" not in tags or "second-person" not in tags:
            return None
        return "imp.sg" if "singular" in tags else "imp.pl"
    if person is None:
        return None
    if "imperfect" in tags:
        return f"imperf.{person}"
    if "past" in tags and "perfective" in tags:
        return f"aor.{person}"
    if "dependent" in tags and "perfective" in tags:
        return f"fut_simple.{person}"
    if "present" in tags and "imperfective" in tags and "future" not in tags:
        return f"pres.{person}"
    return None


def _en_voice_of(form: str, tags: set[str], lemma_is_mp: bool) -> str:
    if "passive" in tags:
        return "mediopassive"
    if "active" in tags:
        return "active"
    return "mediopassive" if lemma_is_mp else "active"


def parse_en(path: Path) -> dict[str, DictEntry]:
    out: dict[str, DictEntry] = {}
    for d in _read_jsonl(path):
        lemma = nfc(d["word"])
        e = out.setdefault(lemma, DictEntry("en", lemma))
        lemma_is_mp = lemma.endswith("μαι")
        for s in d.get("senses", []):
            for g in s.get("glosses", [])[:1]:
                if g not in e.glosses and not s.get("form_of") and not s.get("alt_of"):
                    e.glosses.append(g)
        header: list[tuple[str, str]] = []
        for f in d.get("forms", []):
            tags = set(f.get("tags", []))
            form = f.get("form", "")
            if f.get("source") != "conjugation":
                # заголовок статьи: главные формы (нужны, если таблицы нет, как у έχω)
                if tags == {"past"}:
                    e.header_aorists.append(nfc(form))
                    header.append(("aor.1s", form))
                elif tags == {"imperfect"}:
                    header.append(("imperf.1s", form))
                continue
            slot = _en_slot(tags)
            if slot is None:
                continue
            if slot.startswith("fut_simple") and form.startswith("θα "):
                form = form[3:]
            if " " in form.strip():
                continue
            e.add(_en_voice_of(form, tags, lemma_is_mp), slot, form)
        # после таблицы, чтобы не сбить порядок вариантов (параллельные ряды)
        for slot, form in header:
            e.add("mediopassive" if lemma_is_mp else "active", slot, form)
    return out


# ---------------------------------------------------------------- el.wiktionary

_EL_TENSE = {
    "Ενεστώτας": "pres",
    "Παρατατικός": "imperf",
    "Αόριστος": "aor",
    "Συνοπτ. Μέλλ.": "fut_simple",
}
# сокращения в заголовке статьи Βικιλεξικού (только активные/отложительные)
_EL_HEADER = {"αόρ": "aor.1s", "πρτ": "imperf.1s", "στ.μέλλ": "fut_simple.1s"}


def parse_el(path: Path) -> dict[str, DictEntry]:
    out: dict[str, DictEntry] = {}
    for d in _read_jsonl(path):
        if d.get("lang_code") != "el":
            continue
        lemma = nfc(d["word"])
        e = out.setdefault(lemma, DictEntry("el", lemma))
        for s in d.get("senses", []):
            for g in s.get("glosses", [])[:1]:
                if g not in e.glosses:
                    e.glosses.append(g)
        # Раздел таблицы начинается с inflection-template; залог определяем по 1sg Ενεστώτα.
        sections: list[list[dict]] = []
        header: list[tuple[str, str]] = []
        for f in d.get("forms", []):
            if f.get("source") == "header":
                raw = f.get("raw_tags") or []
                slot = next((_EL_HEADER[r] for r in raw if r in _EL_HEADER), None)
                if slot:
                    header.append((slot, nfc(f["form"])))
                    if slot == "aor.1s":
                        e.header_aorists.append(nfc(f["form"]))
                continue
            if "inflection-template" in f.get("tags", []):
                sections.append([])
                continue
            if f.get("source") != "conjugation":
                continue
            if not sections:
                sections.append([])
            sections[-1].append(f)
        for sec in sections:
            voice = "active"
            for f in sec:
                raw = f.get("raw_tags", [])
                if "Ενεστώτας" in raw and "α' ενικ." in raw:
                    voice = "mediopassive" if nfc(f["form"]).endswith("μαι") else "active"
                    break
            for f in sec:
                raw = set(f.get("raw_tags", []))
                form = nfc(f.get("form", ""))
                if "Υποτακτική" in raw or "Μετοχή" in raw:
                    continue
                if "Απαρέμφατο" in raw:
                    e.add(voice, "inf", form)
                    continue
                person = next((EL_PERSON[r] for r in raw if r in EL_PERSON), None)
                if person is None:
                    continue
                if "Προστακτική" in raw:
                    if "Συνοπτικοί χρόνοι" in raw and person in ("2s", "2p"):
                        e.add(voice, "imp.sg" if person == "2s" else "imp.pl", form)
                    continue
                tense = next((_EL_TENSE[r] for r in raw if r in _EL_TENSE), None)
                if tense is None:
                    continue
                if tense == "fut_simple":
                    if not form.startswith("θα "):
                        continue
                    form = form[3:]
                if " " in form:
                    continue
                e.add(voice, f"{tense}.{person}", form)
        # Заголовок статьи (αόρ/πρτ/στ.μέλλ) — главные формы; нужны, когда таблицы нет.
        hvoice = "mediopassive" if lemma.endswith("μαι") else "active"
        for slot, form in header:
            if form not in ("/", "-", "—") and " " not in form:
                e.add(hvoice, slot, form)
    return out


def load_dicts(kaikki_dir: Path) -> dict[str, dict[str, DictEntry]]:
    res: dict[str, dict[str, DictEntry]] = {}
    for src, parser in (("en", parse_en), ("el", parse_el)):
        p = kaikki_dir / f"subset_{src}.jsonl"
        res[src] = parser(p) if p.exists() else {}
    return res
