"""Сборка полной парадигмы.

Два пути:
  * генератор по правилам от главных форм учебника (`generate`);
  * словарные таблицы (en/el Wiktionary).
Правила мерджа — в `merge_paradigm`: учебник задаёт 1sg, генератор задаёт
основной вариант, словари подтверждают его и дают допустимые варианты.
"""

from __future__ import annotations

from gvt.greek import nfc, place_stress, strip_accents, strip_tonos, syllable_count
from gvt.ingest.kaikki import DictEntry
from gvt.model import PERSONS, TextbookEntry

EXO = ["έχω", "έχεις", "έχει", "έχουμε", "έχετε", "έχουν"]
EIXA = ["είχα", "είχες", "είχε", "είχαμε", "είχατε", "είχαν"]

END_A = ["ω", "εις", "ει", "ουμε", "ετε", "ουν"]
END_B1 = ["άω", "άς", "άει", "άμε", "άτε", "άνε"]
END_B2 = ["ώ", "είς", "εί", "ούμε", "είτε", "ούν"]
# гласная основа: λέω, ακούω, τρώω, φταίω
END_AV = ["ω", "ς", "ει", "με", "τε", "νε"]
END_PAST_B = ["ούσα", "ούσες", "ούσε", "ούσαμε", "ούσατε", "ούσαν"]

# допустимые варианты окончаний, которые учебник тоже считает верными
ALT_B1 = {"1s": ["ώ"], "3s": ["ά"], "1p": ["ούμε"], "3p": ["ούν", "ούνε", "άν"]}
ALT_B2 = {"3p": ["ούνε"]}


def _mono_fix(w: str) -> str:
    """Односложные формы пишутся без ударения (δεις, πεις, φας)."""
    return strip_tonos(w) if syllable_count(w) <= 1 else w


def _join(stem: str, end: str) -> str:
    if any(ch in end for ch in "άέήίόύώ"):
        return _mono_fix(strip_tonos(stem) + end)
    return stem + end


def present_like(stem: str, kind: str) -> dict[str, str]:
    ends = {"A": END_A, "B1": END_B1, "B2": END_B2, "AV": END_AV}[kind]
    return {p: _mono_fix(_join(stem, e)) for p, e in zip(PERSONS, ends)}


def past_like(sg1: str, plural_stem: str) -> dict[str, str]:
    base = sg1[:-1]
    ps = strip_tonos(plural_stem)
    return {
        "1s": sg1,
        "2s": base + "ες",
        "3s": base + "ε",
        "1p": place_stress(ps + "αμε", 2),
        "2p": place_stress(ps + "ατε", 2),
        "3p": sg1 + "ν",
    }


def plural_stem(sg1: str, regular_stem: str | None, lemma: str, *, internal_augment: bool) -> str:
    """Основа для -αμε/-ατε: регулярная основа (без аугмента), иначе 1sg без έ-."""
    if regular_stem and (
        internal_augment
        or strip_accents(sg1).endswith(strip_accents(regular_stem) + "α")
    ):
        return regular_stem
    s = strip_tonos(sg1[:-1])
    if sg1.startswith("έ") and not strip_accents(lemma).startswith("ε") and syllable_count(sg1) >= 2:
        s = s[1:]
    return s


def future_kind(fut: str) -> tuple[str, str]:
    """(stem, kind) для Απλού Μέλλοντα: γράψω→A, αισθανθώ/δω→B2, φάω→B1."""
    if fut.endswith("άω"):
        return fut[:-2], "B1"
    if fut.endswith("ώ") or (fut.endswith("ω") and syllable_count(fut) == 1):
        return fut[:-1], "B2"
    return fut[:-1], "A"


def infinitive_from_future(fut: str) -> str:
    stem, kind = future_kind(fut)
    if kind == "B1":
        return _mono_fix(strip_tonos(stem) + "άει")
    if kind == "B2":
        return _mono_fix(strip_tonos(stem) + "εί")
    return stem + "ει"


def mp_present(lemma: str) -> dict[str, str]:
    if lemma.endswith("ούμαι"):
        s = lemma[:-5]
        ends = ["ούμαι", "είσαι", "είται", "ούμαστε", "είστε", "ούνται"]
    elif lemma.endswith("ιέμαι"):
        s = lemma[:-5]
        ends = ["ιέμαι", "ιέσαι", "ιέται", "ιόμαστε", "ιέστε", "ιούνται"]
    elif lemma.endswith("άμαι"):
        s = lemma[:-4]
        ends = ["άμαι", "άσαι", "άται", "όμαστε", "άστε", "ούνται"]
    else:
        s = lemma[:-4]
        return {
            "1s": lemma, "2s": s + "εσαι", "3s": s + "εται",
            "1p": strip_tonos(s) + "όμαστε", "2p": s + "εστε", "3p": s + "ονται",
        }
    return {p: strip_tonos(s) + e for p, e in zip(PERSONS, ends)}


def mp_imperfect(lemma: str) -> dict[str, str]:
    if lemma.endswith("ούμαι"):
        s, ends = lemma[:-5], ["ούμουν", "ούσουν", "ούνταν", "ούμασταν", "ούσασταν", "ούνταν"]
    elif lemma.endswith("ιέμαι"):
        s, ends = lemma[:-5], ["ιόμουν", "ιόσουν", "ιόταν", "ιόμασταν", "ιόσασταν", "ιόντουσαν"]
    elif lemma.endswith("άμαι"):
        s, ends = lemma[:-4], ["όμουν", "όσουν", "όταν", "όμασταν", "όσασταν", "ούνταν"]
    else:
        s, ends = lemma[:-4], ["όμουν", "όσουν", "όταν", "όμασταν", "όσασταν", "ονταν"]
        forms = {p: strip_tonos(s) + e for p, e in zip(PERSONS, ends)}
        forms["3p"] = place_stress(strip_tonos(s) + "ονταν", 2)
        return forms
    return {p: strip_tonos(s) + e for p, e in zip(PERSONS, ends)}


def generate(e: TextbookEntry, conj: str) -> tuple[dict[str, dict[str, str]], dict[str, list[str]]]:
    """Парадигма по правилам от главных форм. Возвращает (paradigm, accept)."""
    par: dict[str, dict[str, str]] = {}
    acc: dict[str, list[str]] = {}
    lemma = e.lemma
    # внутренний аугмент или ή- (ήλπισα): мн. ч. строится от регулярной основы
    internal = e.augment_mark is not None

    # Ενεστώτας
    if conj.startswith("MP"):
        par["pres"] = mp_present(lemma)
    elif conj == "B1":
        stem = lemma[:-2]
        par["pres"] = present_like(stem, "B1")
        for p, alts in ALT_B1.items():
            acc[f"pres.{p}"] = [_join(stem, a) for a in alts]
    elif conj == "B2":
        par["pres"] = present_like(lemma[:-1], "B2")
        acc["pres.3p"] = [_join(lemma[:-1], "ούνε")]
    elif strip_accents(lemma).endswith(("εω", "ουω", "ωω", "αιω")) and lemma != "συνδέω":
        par["pres"] = present_like(lemma[:-1], "AV")
        acc["pres.3p"] = [lemma[:-1] + "ν"]
    else:
        par["pres"] = present_like(lemma[:-1], "A")

    # Παρατατικός
    if e.imperfect:
        if conj.startswith("MP"):
            par["imperf"] = mp_imperfect(lemma)
            par["imperf"]["1s"] = e.imperfect
        elif e.imperfect.endswith("ούσα"):
            s = e.imperfect[:-4]
            par["imperf"] = {p: s + x for p, x in zip(PERSONS, END_PAST_B)}
            if conj == "B1":
                # μίλαγα-тип: разговорный вариант, тоже верный
                st = strip_tonos(lemma[:-2])
                alt = past_like(place_stress(st + "αγα", 2), st + "αγ")
                for p in PERSONS:
                    acc.setdefault(f"imperf.{p}", []).append(alt[p])
        else:
            reg = lemma[:-1] if not conj.startswith("B") else None
            par["imperf"] = past_like(
                e.imperfect, plural_stem(e.imperfect, reg, lemma, internal_augment=internal)
            )

    # Απλός Μέλλοντας
    if e.future:
        stem, kind = future_kind(e.future)
        par["fut_simple"] = present_like(stem, kind)
        par["fut_simple"]["1s"] = e.future

    # Αόριστος
    if e.aorist:
        reg = e.future[:-1] if e.future and future_kind(e.future)[1] == "A" else None
        if e.aorist.endswith("ηκα"):
            reg = None
        par["aor"] = past_like(e.aorist, plural_stem(e.aorist, reg, lemma, internal_augment=internal))

    return par, acc


def infinitive(e: TextbookEntry, dict_inf: list[str]) -> str | None:
    if not e.future:
        return dict_inf[0] if dict_inf else None
    # всегда от основы учебника (согласовано с Απλό Μέλλοντα); расхождение — в заметки
    return infinitive_from_future(e.future)


def derived(par: dict[str, dict[str, str]], inf: str | None) -> None:
    if "pres" in par:
        par["fut_cont"] = {p: "θα " + f for p, f in par["pres"].items()}
    if inf:
        par["perf"] = {p: f"{x} {inf}" for p, x in zip(PERSONS, EXO)}
        par["pluperf"] = {p: f"{x} {inf}" for p, x in zip(PERSONS, EIXA)}
        par["fut_perf"] = {p: f"θα {x} {inf}" for p, x in zip(PERSONS, EXO)}


def merge_paradigm(
    e: TextbookEntry,
    conj: str,
    dicts: list[DictEntry],
    *,
    trust_dict: bool = True,
) -> tuple[dict[str, dict[str, str]], dict[str, list[str]], list[str]]:
    """Смёрджить генератор и словари. Возвращает (paradigm, accept, notes)."""
    gen, acc = generate(e, conj)
    notes: list[str] = []
    par: dict[str, dict[str, str]] = {}
    principal_1s = {"imperf": e.imperfect, "aor": e.aorist, "fut_simple": e.future, "pres": e.lemma}

    for tense, forms in gen.items():
        par[tense] = {}
        for p, g in forms.items():
            slot = f"{tense}.{p}"
            dforms: list[str] = []
            for d in dicts:
                for x in d.get(e.voice, slot):
                    if x not in dforms:
                        dforms.append(x)
            # вариант словаря, параллельный 1sg учебника (γαρνίρισα ↔ γάρνιρα — разные ряды)
            parallel = None
            tb_1s = principal_1s.get(tense)
            for d in dicts:
                ones, cell = d.get(e.voice, f"{tense}.1s"), d.get(e.voice, slot)
                if tb_1s in ones and ones.index(tb_1s) < len(cell):
                    parallel = cell[ones.index(tb_1s)]
                    break
            if p == "1s" or not dforms or g in dforms or parallel is None or not trust_dict:
                chosen = g
                if dforms and g not in dforms:
                    notes.append(f"{slot}: генератор «{g}», словари: {', '.join(dforms)}")
            else:
                # генератор ошибся на иррегулярном глаголе — верим словарю
                chosen = parallel
                notes.append(f"{slot}: взято из словаря «{chosen}» (генератор дал «{g}»)")
            par[tense][p] = chosen
            extra = [x for x in [*acc.get(slot, []), *dforms] if x != chosen]
            # не принимать формы, которые на деле — другое время (учебник важнее)
            if extra:
                acc[slot] = list(dict.fromkeys(extra))
            else:
                acc.pop(slot, None)

    dict_inf: list[str] = []
    for d in dicts:
        dict_inf += [x for x in d.get(e.voice, "inf") if x not in dict_inf]
    inf = infinitive(e, dict_inf)
    derived(par, inf)
    if inf and dict_inf and inf not in dict_inf:
        notes.append(f"inf: «{inf}», словари: {', '.join(dict_inf)}")
    return par, acc, notes, inf, dict_inf  # type: ignore[return-value]


def nfc_all(par: dict[str, dict[str, str]]) -> dict[str, dict[str, str]]:
    return {t: {p: nfc(f) for p, f in fs.items()} for t, fs in par.items()}
