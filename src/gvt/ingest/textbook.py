"""Парсер data/textbook_verbs.csv (транскрипция таблиц учебника, стр. 201–206)."""

from __future__ import annotations

import csv
from pathlib import Path

from gvt.greek import nfc
from gvt.model import TextbookEntry

DASH = "—"
VARIANT_KEYS = {"lemma", "future", "aorist", "imperfect", "imperative_sg", "imperative_pl"}


def _cell(v: str | None) -> str | None:
    if v is None:
        return None
    v = nfc(v.strip())
    if not v or v in (DASH, "-", "–"):
        return None
    return v


def parse_imperative(raw: str) -> tuple[str | None, str | None]:
    """«γέλασε - γελάστε» → (γέλασε, γελάστε); «— - φανείτε» → (None, φανείτε); «—» → (None, None)."""
    raw = nfc(raw.strip())
    if not raw or raw == DASH:
        return None, None
    # разделитель — дефис/тире, окружённый пробелами
    for sep in (" - ", " – ", " — "):
        if sep in raw:
            sg, pl = raw.split(sep, 1)
            return _cell(sg), _cell(pl)
    if raw.startswith("- "):
        return None, _cell(raw[2:])
    return _cell(raw), None


def parse_variants(raw: str) -> dict[str, list[str]]:
    """«imperative_sg:άσε; imperative_pl:άστε» → {"imperative_sg": ["άσε"], ...}."""
    out: dict[str, list[str]] = {}
    raw = nfc(raw.strip())
    if not raw:
        return out
    for part in raw.split(";"):
        part = part.strip()
        if not part:
            continue
        if ":" not in part:
            raise ValueError(f"variant without slot: {part!r}")
        key, val = (x.strip() for x in part.split(":", 1))
        if key not in VARIANT_KEYS:
            raise ValueError(f"unknown variant slot {key!r}")
        out.setdefault(key, []).append(val)
    return out


def parse_row(row: dict[str, str]) -> TextbookEntry:
    sg, pl = parse_imperative(row.get("imperative", ""))
    mark = (row.get("augment_mark") or "").strip()
    alt = _cell(row.get("alt_ending"))
    return TextbookEntry(
        lemma=nfc(row["lemma"].strip()),
        alt_ending=alt,
        future=_cell(row.get("future")),
        aorist=_cell(row.get("aorist")),
        imperfect=_cell(row.get("imperfect")),
        imperative_sg=sg,
        imperative_pl=pl,
        variants=parse_variants(row.get("variants", "")),
        augment_mark=int(mark) if mark else None,
        voice=row["voice"].strip(),  # type: ignore[arg-type]
        page=int(row["page"]),
    )


def load_textbook(path: Path) -> list[TextbookEntry]:
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    entries = [parse_row(r) for r in rows]
    seen: set[str] = set()
    for e in entries:
        if e.lemma in seen:
            raise ValueError(f"duplicate lemma {e.lemma}")
        seen.add(e.lemma)
    return entries
