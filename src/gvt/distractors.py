"""Генерация дистракторов для MCQ (см. спеку §8)."""

from __future__ import annotations

import logging
from collections import Counter

from gvt.classify import CLUSTER_NEIGHBOURS
from gvt.greek import all_stress_variants, place_stress, strip_accents, strip_tonos, stress_index, syllable_count
from gvt.model import PERSONS, Distractor, Verb

log = logging.getLogger(__name__)

# кластер → (суффикс леммы, суффикс Απλού Μέλλοντα), без ударений
CLUSTER_SUFFIX = {
    "zo-so": ("ζω", "σω"), "zo-xo": ("ζω", "ξω"),
    "ao-iso": ("αω", "ησω"), "ao-aso": ("αω", "ασω"), "ao-eso": ("αω", "εσω"),
    "ao-ixo": ("αω", "ηξω"), "ao-axo": ("αω", "αξω"),
    "o-iso": ("ω", "ησω"), "o-eso": ("ω", "εσω"),
    "ono-oso": ("ωνω", "ωσω"), "evo-epso": ("ευω", "εψω"), "no-so": ("νω", "σω"),
    "mp-zomai-sto": ("ζομαι", "στω"), "mp-tho": ("ζομαι", "θω"),
}


def _is_word(w: str) -> bool:
    return bool(w) and sum(ch in "άέήίόύώΐΰ" for ch in w) <= 1


def neighbour_futures(v: Verb) -> list[str]:
    """Απλός Μέλλοντας по соседнему правилу кластера: αγοράζω → *αγοράξω."""
    fut = v.principal.get("future")
    if not fut or not v.stem_rule:
        return []
    k = stress_index(fut) or 0
    out = []
    lem = strip_tonos(v.lemma)
    for other in CLUSTER_NEIGHBOURS.get(v.stem_rule, []):
        ls, fs = CLUSTER_SUFFIX[other]
        if strip_accents(lem).endswith(ls):
            base = lem[: len(lem) - len(ls)]
            cand = place_stress(base + fs, k if not fs.endswith("θω") and not fs.endswith("στω") else 0)
            out.append(cand)
    return out


def past_from_future(fut: str, *, augment: bool) -> str:
    """*αγοράξω → *αγόραξα (ударение на 3-й с конца, έ- если основа короткая)."""
    base = strip_tonos(fut[:-1]) + "α"
    if syllable_count(base) < 3 and augment:
        base = "ε" + base
    return place_stress(base, 2)


VOWEL_START = tuple("αεηιουωάέήίόύώ")


def _augment_variants(form: str, lemma: str) -> list[str]:
    """Лишний / пропущенный аугмент. Только для «активных» прошедших на -α."""
    if not form.endswith(("α", "αμε", "ατε", "αν", "ες", "ε")) or form.endswith(("ηκα", "ούσα")):
        return []
    if form.startswith("έ") and not strip_accents(lemma).startswith("ε"):
        return [place_stress(form[1:], 1 if form.endswith("α") else 1)]  # *γράψα
    if form.startswith(VOWEL_START) or form.startswith(("ή", "εί")):
        return []
    return [place_stress("ε" + strip_tonos(form), 2)]  # *εμίλησα / *εγράψαμε


class _Pool:
    def __init__(self, correct: str, accept: list[str]):
        self.bad = {correct, *accept}
        self.items: list[Distractor] = []

    def add(self, form: str | None, cat: str, of: str | None = None) -> None:
        if not form or not all(_is_word(w) for w in form.replace(" - ", " ").split()):
            return
        if form in self.bad or any(d.form == form for d in self.items):
            return
        self.items.append(Distractor(form, cat, of))  # type: ignore[arg-type]


MAX_STRESS_FROM_END = 2  # закон трёх слогов: ударение дальше 3-го с конца выглядит заведомо невозможным
MAX_TWINNED = 3  # у скольких дистракторов делать ударного двойника (режим 2×2 берёт одного)


def _stress_twins(form: str) -> list[str]:
    """Правдоподобные варианты формы с ударением на другом слоге (ближайшие — первыми).

    В повелительном «sg - pl» меняется ударение только в ед. ч. и не на последний слог.
    """
    if " - " in form:
        sg, pl = form.split(" - ", 1)
        return [f"{t} - {pl}" for t in _stress_twins(sg) if stress_index(t) != 0]
    if " " in form:
        return []
    cur = stress_index(form)
    out = [s for s in all_stress_variants(form) if (stress_index(s) or 0) <= MAX_STRESS_FROM_END]
    if cur is not None:
        out.sort(key=lambda s: abs((stress_index(s) or 0) - cur))
    return out


def _add_stress(pool: _Pool, correct: str) -> None:
    """Ударные двойники верной формы (все) и нескольких содержательных дистракторов (по одному).

    Карточка показывает ударного двойника верной формы только вместе с парой «дистрактор + его двойник»,
    иначе верный ответ вычисляется как «один из двух почти одинаковых вариантов» (см. pickDistractors в _gvt.js).
    """
    for s in _stress_twins(correct):
        pool.add(s, "stress", correct)
    plain = sorted((d for d in pool.items if d.category != "stress"), key=lambda d: d.category == "person")
    for d in plain[:MAX_TWINNED]:
        for s in _stress_twins(d.form):
            n = len(pool.items)
            pool.add(s, "stress", d.form)
            if len(pool.items) > n:
                break


def principal_distractors(v: Verb) -> dict[str, list[Distractor]]:
    p = v.principal
    par = v.paradigm
    res: dict[str, list[Distractor]] = {}

    def fill(slot: str, pool: _Pool, correct: str) -> None:
        if len(pool.items) < 3:
            log.info("мало дистракторов для %s %s: %d", v.lemma, slot, len(pool.items))
        _add_stress(pool, correct)
        res[slot] = pool.items

    nf = neighbour_futures(v)

    if fut := p.get("future"):
        pool = _Pool(fut, v.accept.get("principal.future", []))
        pool.add(v.lemma, "tense")
        pool.add(p.get("aorist"), "tense")
        for c in nf:
            pool.add(c, "cluster")
        if v.conj_type in ("B1", "B2") and v.stem_rule:
            # тип: -άσω вместо -ήσω и наоборот уже покрыт кластером; добавим «-ίσω»
            pool.add(place_stress(strip_tonos(fut)[:-3] + "ισω", 1), "type")
        pool.add(par.get("fut_simple", {}).get("3s"), "person")
        fill("principal.future", pool, fut)

    if aor := p.get("aorist"):
        pool = _Pool(aor, v.accept.get("principal.aorist", []))
        pool.add(p.get("imperfect"), "tense")
        for a in _augment_variants(aor, v.lemma):
            pool.add(a, "augment")
        if v.augment_hint and "Внутренний" in v.augment_hint:
            ps = strip_tonos(fut[:-1]) if (fut := p.get("future")) else None
            if ps:
                pool.add(place_stress(ps + "α", 2), "augment")  # *ανάφερα
        for c in nf:
            pool.add(past_from_future(c, augment=aor.startswith("έ")), "cluster")
        pool.add(par.get("aor", {}).get("3s"), "person")
        pool.add(p.get("future"), "tense")
        fill("principal.aorist", pool, aor)

    if imp := p.get("imperfect"):
        pool = _Pool(imp, v.accept.get("principal.imperfect", []))
        pool.add(p.get("aorist"), "tense")
        if imp.endswith("ούσα") and v.conj_type == "B2":
            pool.add(place_stress(strip_tonos(imp[:-4]) + "αγα", 2), "type")  # *μπόραγα
        if not imp.endswith(("ούσα", "όμουν")) and v.conj_type == "A" and v.lemma[-2] not in "αεηιουωάέήίόύώ":
            pool.add(strip_tonos(v.lemma[:-1]) + "ούσα", "type")  # *γραφούσα
        for a in _augment_variants(imp, v.lemma):
            pool.add(a, "augment")
        pool.add(par.get("imperf", {}).get("3s"), "person")
        pool.add(par.get("pres", {}).get("1s"), "tense")
        fill("principal.imperfect", pool, imp)

    sg, pl = p.get("imperative_sg"), p.get("imperative_pl")
    if sg or pl:
        correct = f"{sg or '—'} - {pl or '—'}"
        pool = _Pool(correct, v.accept.get("principal.imperative", []))
        a3 = par.get("aor", {}).get("3s")
        if sg and pl:
            # аугментированная форма (= 3sg аориста) вместо повелительной
            if a3 and a3 != sg:
                pool.add(f"{a3} - {pl}", "augment")
            # несовершенный вид
            pr = par.get("pres", {})
            if v.voice == "active" and v.conj_type in ("A", "B1") and pr.get("2p"):
                pool.add(f"{_imperf_imp_sg(v)} - {pr['2p']}", "tense")
            # «полное» окончание -ετε там, где его нет, и наоборот
            consonant_stem = pl[-3:-2] not in "αεηιουωάέήίόύώ"
            if pl.endswith("τε") and not pl.endswith("ετε") and consonant_stem and v.voice == "active":
                pool.add(f"{sg} - {place_stress(strip_tonos(pl[:-2]) + 'ετε', 2)}", "stem")
            elif pl.endswith("ετε") and v.voice == "active":
                pool.add(f"{sg} - {place_stress(strip_tonos(pl[:-3]) + 'τε', 1)}", "stem")
            for c in nf:
                cs = strip_tonos(c[:-1])
                if v.voice == "active":
                    pool.add(f"{place_stress(cs + 'ε', 2)} - {place_stress(cs + 'τε', 1)}", "cluster")
            if v.voice == "mediopassive" and pl.endswith("είτε"):
                pool.add(f"{place_stress(strip_tonos(pl[:-4]) + 'ου', 1)} - {pl}", "stem")  # *θυμήθου
        # общие путаницы: формы Απλού Μέλλοντα / Αορίστου 2-го лица
        fs, ao = par.get("fut_simple", {}), par.get("aor", {})
        if fs.get("2s") and fs.get("2p"):
            pool.add(f"{fs['2s']} - {fs['2p']}", "tense")
        if ao.get("2s") and ao.get("2p"):
            pool.add(f"{ao['2s']} - {ao['2p']}", "tense")
        if v.voice == "mediopassive" and par.get("pres", {}).get("2p"):
            pool.add(f"{sg or '—'} - {par['pres']['2p']}", "tense")
        fill("principal.imperative", pool, correct)

    if inf := p.get("infinitive"):
        pool = _Pool(inf, v.accept.get("principal.infinitive", []))
        pool.add(par.get("pres", {}).get("3s"), "tense")
        pool.add(par.get("aor", {}).get("3s"), "tense")
        pool.add(p.get("future"), "person")
        pool.add(par.get("fut_simple", {}).get("2s"), "person")
        for c in nf:
            pool.add(c[:-1] + ("εί" if c.endswith("ώ") else "ει"), "cluster")
        fill("principal.infinitive", pool, inf)

    return res


def _imperf_imp_sg(v: Verb) -> str:
    if v.conj_type == "B1":
        return strip_tonos(v.lemma[:-2]) + "α" if syllable_count(v.lemma) < 3 else place_stress(strip_tonos(v.lemma[:-2]) + "α", 1)
    if v.conj_type == "B2":
        return place_stress(strip_tonos(v.lemma[:-1]) + "ειε", 1)
    return place_stress(strip_tonos(v.lemma[:-1]) + "ε", 2)


def person_distractors(v: Verb, tense: str, person: str) -> list[Distractor]:
    """Дистракторы для слота tense.person (уровни 3/3b)."""
    par = v.paradigm
    correct = par[tense][person]
    pool = _Pool(correct, v.accept.get(f"{tense}.{person}", []))
    for p in PERSONS:
        if p != person:
            pool.add(par[tense].get(p), "person")
    for t in ("pres", "imperf", "aor", "fut_simple"):
        if t != tense and t in par:
            pool.add(par[t].get(person), "tense")
    if tense in ("aor", "imperf"):
        for a in _augment_variants(correct, v.lemma):
            pool.add(a, "augment")
    _add_stress(pool, correct)
    return pool.items


def attach(v: Verb) -> None:
    v.distractors = principal_distractors(v)
    for t in ("pres", "imperf", "aor", "fut_simple"):
        for p in PERSONS:
            if t in v.paradigm and p in v.paradigm[t]:
                v.distractors[f"{t}.{p}"] = person_distractors(v, t, p)


def category_stats(verbs: list[Verb]) -> Counter:
    c: Counter = Counter()
    for v in verbs:
        for slot, ds in v.distractors.items():
            if slot.startswith("principal."):
                for d in ds:
                    c[d.category] += 1
    return c
