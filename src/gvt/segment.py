"""Разбивка главной формы на аугмент · основу · окончание (для оборота карточки)."""

from __future__ import annotations

from gvt.greek import strip_accents
from gvt.model import Verb

Part = tuple[str, str]  # (текст, роль: pre|aug|stem|end)

PAST_ENDINGS = ("ούσα", "όμουν", "ηκα", "α")


def _ending(form: str, candidates: tuple[str, ...]) -> str:
    for e in candidates:
        if strip_accents(form).endswith(strip_accents(e)) and len(form) > len(e):
            return form[len(form) - len(e):]
    return ""


def _past(v: Verb, form: str, augment_mark: int | None) -> list[Part]:
    end = _ending(form, PAST_ENDINGS)
    body = form[: len(form) - len(end)] if end else form
    parts: list[Part] = []
    lemma_plain = strip_accents(v.lemma)
    if augment_mark is not None and 0 < augment_mark < len(body) and body[augment_mark] in "έε":
        parts += [(body[:augment_mark], "pre"), (body[augment_mark], "aug"), (body[augment_mark + 1 :], "stem")]
    elif body[:1] in ("έ", "ή") and not lemma_plain.startswith(strip_accents(body[:1])) and len(body) > 1:
        parts += [(body[0], "aug"), (body[1:], "stem")]
    else:
        parts.append((body, "stem"))
    if end:
        parts.append((end, "end"))
    return [p for p in parts if p[0]]


def _simple(form: str, endings: tuple[str, ...]) -> list[Part]:
    end = _ending(form, endings)
    if not end or len(form) == len(end):
        return [(form, "stem")]
    return [(form[: len(form) - len(end)], "stem"), (end, "end")]


def breakdown(v: Verb, augment_mark: int | None) -> dict[str, list[Part]]:
    p = v.principal
    out: dict[str, list[Part]] = {}
    if p.get("aorist"):
        out["aorist"] = _past(v, p["aorist"], augment_mark)
    if p.get("imperfect"):
        out["imperfect"] = _past(v, p["imperfect"], augment_mark if p["imperfect"][augment_mark or 0: (augment_mark or 0) + 1] in "έ" else None)
    if p.get("future"):
        out["future"] = _simple(p["future"], ("ώ", "ω"))
    if p.get("infinitive"):
        out["infinitive"] = _simple(p["infinitive"], ("εί", "ει"))
    return out
