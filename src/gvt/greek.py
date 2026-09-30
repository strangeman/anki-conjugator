"""Низкоуровневые утилиты для новогреческой орфографии: ударения, слоги, нормализация."""

from __future__ import annotations

import unicodedata

TONOS = "́"
DIALYTIKA = "̈"

VOWELS = set("αεηιουω")
# Двугласные/диграфы, читающиеся как один слог. Ударение пишется на второй букве.
DIGRAPHS = ("αι", "ει", "οι", "ου", "υι", "αυ", "ευ", "ηυ")


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def strip_accents(s: str) -> str:
    """Снять тонос и диалитику: μιλάει → μιλαει, προϋπάρχω → προυπαρχω."""
    d = unicodedata.normalize("NFD", s)
    return nfc("".join(c for c in d if c not in (TONOS, DIALYTIKA)))


def strip_tonos(s: str) -> str:
    d = unicodedata.normalize("NFD", s)
    return nfc("".join(c for c in d if c != TONOS))


def normalize_answer(s: str) -> str:
    """Нормализация пользовательского ввода (зеркалит JS-версию в _gvt.js)."""
    s = nfc(s).strip().lower()
    s = " ".join(s.split())
    # финальная сигма: σ в конце слова → ς
    out = []
    for i, ch in enumerate(s):
        if ch == "σ" and (i + 1 == len(s) or not s[i + 1].isalpha()):
            ch = "ς"
        out.append(ch)
    return "".join(out)


def _base(ch: str) -> str:
    return strip_accents(ch).lower()


def _has_tonos(ch: str) -> bool:
    return TONOS in unicodedata.normalize("NFD", ch)


def _has_dialytika(ch: str) -> bool:
    return DIALYTIKA in unicodedata.normalize("NFD", ch)


def syllable_nuclei(word: str) -> list[tuple[int, int]]:
    """Список гласных ядер слова как (start, end) индексов в NFC-строке.

    Учитывает двугласные (αι, ει, ου, …) и синизесу: безударное ι/υ перед гласной
    после согласной читается как глайд (κουβέντιασα → κου-βέν-τια-σα,
    γεννιέμαι → γεν-νιέ-μαι).
    """
    w = nfc(word)
    nuclei: list[tuple[int, int]] = []
    i = 0
    n = len(w)
    while i < n:
        b = _base(w[i])
        if b not in VOWELS:
            i += 1
            continue
        start = i
        # двугласный: вторая буква без диалитики, первая без тоноса
        if i + 1 < n:
            pair = b + _base(w[i + 1])
            if (
                pair in DIGRAPHS
                and not _has_dialytika(w[i + 1])
                and not _has_tonos(w[i])
            ):
                i += 2
                # ου + гласная после ι-синизесы уже покрыто; ничего не делаем
                nuclei.append((start, i))
                continue
            # синизеса: безударное ι перед гласной, если перед ι согласная
            if (
                b == "ι"
                and not _has_tonos(w[i])
                and not _has_dialytika(w[i])
                and _base(w[i + 1]) in VOWELS
                and not _has_dialytika(w[i + 1])
                and i > 0
                and _base(w[i - 1]) not in VOWELS
            ):
                i += 1
                # глайд + следующее ядро (которое само может быть двугласным)
                nxt = _base(w[i])
                if i + 1 < n and (nxt + _base(w[i + 1])) in DIGRAPHS and not _has_tonos(w[i]):
                    i += 2
                else:
                    i += 1
                nuclei.append((start, i))
                continue
        i += 1
        nuclei.append((start, i))
    return nuclei


def syllable_count(word: str) -> int:
    return len(syllable_nuclei(word))


def stress_index(word: str) -> int | None:
    """Номер ударного слога с конца (0 — последний), None если ударения нет."""
    w = nfc(word)
    nuc = syllable_nuclei(w)
    for k, (a, b) in enumerate(nuc):
        if any(_has_tonos(c) for c in w[a:b]):
            return len(nuc) - 1 - k
    return None


def _accent_char(ch: str) -> str:
    return nfc(unicodedata.normalize("NFD", ch) + TONOS)


def place_stress(word: str, from_end: int) -> str:
    """Поставить ударение на слог `from_end` с конца (снимая старое)."""
    w = strip_tonos(nfc(word))
    nuc = syllable_nuclei(w)
    if not nuc:
        return w
    from_end = min(from_end, len(nuc) - 1)
    a, b = nuc[len(nuc) - 1 - from_end]
    # в двугласном ударение на второй букве; в глайде ι+V — на гласной после ι
    pos = a
    seg = w[a:b]
    if len(seg) >= 2:
        if _base(seg[0]) == "ι" and len(seg) >= 2:
            pos = a + 1
            if len(seg) == 3:
                pos = a + 2
        else:
            pos = a + 1
    ch = w[pos]
    if _has_dialytika(ch):
        # ϊ → ΐ
        return w[:pos] + nfc(unicodedata.normalize("NFD", ch) + TONOS) + w[pos + 1 :]
    return w[:pos] + _accent_char(ch) + w[pos + 1 :]


def all_stress_variants(word: str) -> list[str]:
    """Все варианты слова с ударением на других слогах (для дистракторов)."""
    cur = stress_index(word)
    n = syllable_count(word)
    if n <= 1:
        return []
    out = []
    for k in range(n):
        if k == cur:
            continue
        v = place_stress(word, k)
        if v != word and v not in out:
            out.append(v)
    return out
