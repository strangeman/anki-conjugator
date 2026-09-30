"""Примеры предложений из Tatoeba (CC-BY 2.0 FR) для оборота карточек.

Файлы (data/tatoeba/, скачиваются `gvt ingest`):
  ell_sentences.tsv.bz2, ell-rus_links.tsv.bz2, ell-eng_links.tsv.bz2,
  rus_sentences.tsv.bz2, eng_sentences.tsv.bz2
  https://downloads.tatoeba.org/exports/per_language/<lang>/…

Каждая словоформа парадигмы индексируется как (лемма, слот). Слот уточняется по
контексту: «θα + форма» → fut_simple, «έχω/είχα + форма» → perf/pluperf.
"""

from __future__ import annotations

import bz2
import re
from dataclasses import dataclass, field
from pathlib import Path

from gvt import paths
from gvt.greek import nfc
from gvt.model import Verb

TATOEBA = paths.DATA / "tatoeba"
BASE_URL = "https://downloads.tatoeba.org/exports/per_language"
FILES = {
    "ell_sentences.tsv.bz2": "ell",
    "ell-rus_links.tsv.bz2": "ell",
    "ell-eng_links.tsv.bz2": "ell",
    "rus_sentences.tsv.bz2": "rus",
    "eng_sentences.tsv.bz2": "eng",
}

WORD = re.compile(r"[Ͱ-Ͽἀ-῿]+")
EXO = {"έχω", "έχεις", "έχει", "έχουμε", "έχετε", "έχουν", "έχουνε"}
EIXA = {"είχα", "είχες", "είχε", "είχαμε", "είχατε", "είχαν", "είχανε"}
MAX_WORDS = 14
PER_VERB = 12


@dataclass
class Example:
    id: int
    el: str
    tr: str
    lang: str  # ru | en
    hits: list[tuple[str, str]] = field(default_factory=list)  # (форма, слот)

    def to_json(self) -> dict:
        return {"id": self.id, "el": self.el, "tr": self.tr, "lang": self.lang,
                "hits": [list(h) for h in self.hits]}


def _tsv(path: Path):
    with bz2.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            yield line.rstrip("\n").split("\t")


def available() -> bool:
    return all((TATOEBA / f).exists() for f in FILES)


def load_corpus() -> list[tuple[int, str, str, str]]:
    """[(id, el, перевод, ru|en)] — только греческие предложения с переводом."""
    el = {int(r[0]): nfc(r[2]) for r in _tsv(TATOEBA / "ell_sentences.tsv.bz2")}
    out = []
    for lang, links, sents in (("ru", "ell-rus_links.tsv.bz2", "rus_sentences.tsv.bz2"),
                               ("en", "ell-eng_links.tsv.bz2", "eng_sentences.tsv.bz2")):
        pairs: dict[int, int] = {}
        for r in _tsv(TATOEBA / links):
            a, b = int(r[0]), int(r[1])
            if a in el:
                pairs.setdefault(a, b)
        need = set(pairs.values())
        tr = {}
        for r in _tsv(TATOEBA / sents):
            i = int(r[0])
            if i in need:
                tr[i] = r[2]
        for a, b in pairs.items():
            if b in tr:
                out.append((a, el[a], tr[b], lang))
    # ru приоритетнее en для одного и того же предложения
    best: dict[int, tuple[int, str, str, str]] = {}
    for row in out:
        if row[0] not in best or (row[3] == "ru" and best[row[0]][3] != "ru"):
            best[row[0]] = row
    return list(best.values())


def form_index(verbs: list[Verb]) -> dict[str, list[tuple[str, str]]]:
    """словоформа (lower) → [(лемма, слот)]; слоты: pres.1s, aor.3p, imp.sg, inf …"""
    idx: dict[str, list[tuple[str, str]]] = {}

    def add(form: str | None, lemma: str, slot: str) -> None:
        if not form or " " in form:
            return
        lst = idx.setdefault(nfc(form).lower(), [])
        if (lemma, slot) not in lst:
            lst.append((lemma, slot))

    for v in verbs:
        for tense in ("pres", "imperf", "aor", "fut_simple"):
            for p, f in v.paradigm.get(tense, {}).items():
                add(f, v.lemma, f"{tense}.{p}")
                for a in v.accept.get(f"{tense}.{p}", []):
                    add(a, v.lemma, f"{tense}.{p}")
        add(v.principal.get("imperative_sg"), v.lemma, "imp.sg")
        add(v.principal.get("imperative_pl"), v.lemma, "imp.pl")
        add(v.principal.get("infinitive"), v.lemma, "inf")
    return idx


def _contextual(slot: str, prev: str) -> str:
    """Уточнить слот по предыдущему слову (θα / έχω / είχα)."""
    t = slot.split(".")[0]
    if prev in EXO and slot in ("inf", "fut_simple.3s"):
        return "perf"
    if prev in EIXA and slot in ("inf", "fut_simple.3s"):
        return "pluperf"
    if prev == "θα" and t == "pres":
        return "fut_cont." + slot.split(".")[1]
    if t == "fut_simple" and prev not in ("θα",):
        return "subj." + slot.split(".")[1]  # να/ας + форма — та же основа, но не будущее
    return slot


def find_examples(verbs: list[Verb], corpus=None) -> dict[str, list[Example]]:
    corpus = corpus if corpus is not None else load_corpus()
    idx = form_index(verbs)
    found: dict[str, list[Example]] = {}
    for sid, el, tr, lang in corpus:
        words = [w.lower() for w in WORD.findall(el)]
        if not words or len(el.split()) > MAX_WORDS:
            continue
        per_sentence: dict[str, Example] = {}
        for i, w in enumerate(words):
            prev = words[i - 1] if i else ""
            for lemma, slot in idx.get(w, []):
                ctx = _contextual(slot, prev)
                if ctx.startswith("imp.") and i > 0 and len(idx.get(w, [])) > 1:
                    continue  # μίλησε: повелительное ≈ 3sg аориста; внутри предложения это аорист
                if ctx == "inf":
                    continue  # απαρέμφατο вне έχω/είχα — это та же форма, что 3sg Απλού Μέλλοντα
                ex = per_sentence.setdefault(lemma, Example(sid, el, tr, lang))
                if (w, ctx) not in ex.hits:
                    ex.hits.append((w, ctx))
        for lemma, ex in per_sentence.items():
            found.setdefault(lemma, []).append(ex)
    return {lemma: _select(exs) for lemma, exs in found.items()}


def _select(exs: list[Example]) -> list[Example]:
    """Не больше PER_VERB: сначала ru, короткие; стараемся покрыть разные времена."""
    exs = sorted(exs, key=lambda e: (e.lang != "ru", len(e.el), e.id))
    picked: list[Example] = []
    seen_tenses: set[str] = set()
    for e in exs:  # первый проход — по одному на время
        t = {h[1].split(".")[0] for h in e.hits}
        if not t <= seen_tenses:
            picked.append(e)
            seen_tenses |= t
        if len(picked) >= PER_VERB:
            return picked
    for e in exs:
        if e not in picked:
            picked.append(e)
        if len(picked) >= PER_VERB:
            break
    return picked
