from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

Person = Literal["1s", "2s", "3s", "1p", "2p", "3p"]
PERSONS: tuple[Person, ...] = ("1s", "2s", "3s", "1p", "2p", "3p")
PRONOUNS = {"1s": "εγώ", "2s": "εσύ", "3s": "αυτός", "1p": "εμείς", "2p": "εσείς", "3p": "αυτοί"}

TenseKey = Literal["pres", "imperf", "aor", "fut_simple", "fut_cont", "fut_perf", "perf", "pluperf"]
DRILLED_TENSES: tuple[TenseKey, ...] = ("pres", "imperf", "aor", "fut_simple")
ALL_TENSES: tuple[TenseKey, ...] = (
    "pres", "imperf", "aor", "fut_simple", "fut_cont", "fut_perf", "perf", "pluperf",
)
TENSE_NAMES = {
    "pres": "Ενεστώτας",
    "imperf": "Παρατατικός",
    "aor": "Αόριστος",
    "fut_simple": "Απλός Μέλλοντας",
    "fut_cont": "Εξακολουθητικός Μέλλοντας",
    "fut_perf": "Συντελεσμένος Μέλλοντας",
    "perf": "Παρακείμενος",
    "pluperf": "Υπερσυντέλικος",
}

# Перевод названий времён (показывается под греческим).
TENSE_NAMES_RU = {
    "pres": "настоящее",
    "imperf": "прошедшее длительное (несов. вид)",
    "aor": "прошедшее однократное (сов. вид)",
    "fut_simple": "будущее однократное (сов. вид)",
    "fut_cont": "будущее длительное (несов. вид)",
    "fut_perf": "будущее завершённое: «к тому моменту уже сделаю»",
    "perf": "перфект: «уже сделал(а)»",
    "pluperf": "плюсквамперфект: «сделал(а) ещё до того»",
}

# Главные формы, которые отрабатываются на уровнях 1–2.
PRINCIPAL_SLOTS = ("future", "aorist", "imperfect", "imperative", "infinitive")
PRINCIPAL_NAMES = {
    "future": "Απλός Μέλλοντας",
    "aorist": "Αόριστος",
    "imperfect": "Παρατατικός",
    "imperative": "Προστακτική",
    "infinitive": "Απαρέμφατο",
}

DistractorCategory = Literal["person", "tense", "stem", "augment", "cluster", "type", "stress"]


@dataclass
class TextbookEntry:
    """Строка из textbook_verbs.csv после парсинга."""

    lemma: str
    alt_ending: str | None
    future: str | None
    aorist: str | None
    imperfect: str | None
    imperative_sg: str | None
    imperative_pl: str | None
    variants: dict[str, list[str]]
    augment_mark: int | None
    voice: Literal["active", "mediopassive"]
    page: int


@dataclass
class Distractor:
    form: str
    category: DistractorCategory
    of: str | None = None  # для stress: форма (верная или дистрактор), ударным двойником которой является

    def to_json(self) -> list[str]:
        return [self.form, self.category] + ([self.of] if self.of else [])


@dataclass
class Verb:
    lemma: str
    voice: Literal["active", "mediopassive"]
    translation: str
    conj_type: str
    irregular: bool
    stem_rule: str | None
    principal: dict[str, str | None]
    accept: dict[str, list[str]]
    augment_hint: str | None
    paradigm: dict[str, dict[str, str]]
    distractors: dict[str, list[Distractor]] = field(default_factory=dict)
    examples: list[str] = field(default_factory=list)
    needs_review: bool = False
    review_notes: list[str] = field(default_factory=list)
    page: int = 0
    impersonal: bool = False
    alt_lemmas: list[str] = field(default_factory=list)
    # задел под бэклог (пассив активных глаголов)
    paradigm_passive: dict[str, dict[str, str]] | None = None
