"""Классификация: тип спряжения, кластер основы (lemma → future), иррегулярность, аугмент."""

from __future__ import annotations

import re
from dataclasses import dataclass

from gvt.greek import strip_accents, syllable_count
from gvt.model import TextbookEntry


def conj_type(lemma: str, voice: str) -> str:
    l = lemma
    if voice == "mediopassive" or l.endswith("μαι"):
        if l.endswith("ούμαι"):
            return "MP_B2"
        if l.endswith(("άμαι", "ιέμαι")):
            return "MP_B1"
        return "MP_A"
    if l.endswith("άω"):
        return "B1"
    if syllable_count(l) == 1:  # ζω: ζεις, ζει, ζούμε…
        return "B2"
    if l.endswith("ώ"):
        return "B2"
    return "A"


# Кластеры: (id, regex по лемме без ударений, regex по future без ударений).
# Порядок важен — берётся первое совпадение. Все id должны быть в theory/rules/.
CLUSTERS: list[tuple[str, str, str]] = [
    # --- активные, тип A
    ("zo-so", r"ζω$", r"σω$"),
    ("zo-xo", r"ζω$", r"ξω$"),
    ("ono-oso", r"ωνω$", r"ωσω$"),
    ("evo-epso", r"ευω$", r"εψω$"),
    ("labial-pso", r"(φ|π|β|πτ|φτ)ω$", r"ψω$"),
    ("velar-xo", r"(γ|χ|κ|χν|γχ|σκ)ω$", r"ξω$"),
    ("dental-so", r"(θ|τ)ω$", r"σω$"),
    ("no-so", r"[αεηιυ]νω$", r"σω$"),
    ("nasal-drop", r"(αιν|μβαν)ω$", r"[^σ]ω$"),
    ("aino-iso", r"αινω$", r"ησω$"),
    ("liquid", r"(ρ|λ|ν|ρν|λν)ω$", r"(ρ|λ|ν)ω$"),
    # --- активные, тип B1 (-άω)
    ("ao-iso", r"αω$", r"ησω$"),
    ("ao-aso", r"αω$", r"ασω$"),
    ("ao-eso", r"αω$", r"εσω$"),
    ("ao-ixo", r"αω$", r"ηξω$"),
    ("ao-axo", r"αω$", r"αξω$"),
    # --- активные, тип B2 (-ώ)
    ("o-iso", r"ω$", r"ησω$"),
    ("o-eso", r"ω$", r"εσω$"),
    # --- медиопассивные / отложительные
    ("mp-zomai-sto", r"ζομαι$", r"στω$"),
    ("mp-evomai-efto", r"ευομαι$", r"ευτω$"),
    ("mp-velar-xto", r"(κ|χ|γ)ομαι$", r"χτω$"),
    ("mp-labial-fto", r"(πτ|φτ|π|φ)ομαι$", r"φτω$"),
    ("mp-tho", r"μαι$", r"θω$"),
]

# Аористная основа не выводится правилом кластера — «просто запомнить».
IRREGULAR = {
    "βλέπω", "λέω", "τρώω", "πίνω", "βγαίνω", "μπαίνω", "βρίσκω", "παίρνω", "πάω",
    "έρχομαι", "γίνομαι", "κάθομαι", "στέκομαι", "φαίνομαι", "χαίρομαι", "βρίσκομαι",
    "βάζω", "βγάζω", "δίνω", "πέφτω", "πλένω", "ζω", "θέλω", "έχω", "ξέρω", "φταίω",
    "ανεβαίνω", "κατεβαίνω", "φεύγω", "υπόσχομαι", "προβάλλομαι", "βαριέμαι",
    "συμμετέχω", "ακούω", "συνδέω", "φέρνω", "καταφέρνω", "στέλνω", "μένω", "επιμένω",
    "παρκάρω", "γαρνίρω", "φρεσκάρω", "βρέχει", "υπάρχω", "χρωστάω",
}

# Более понятные теории «соседи» для дистракторов-кластеров.
CLUSTER_NEIGHBOURS = {
    "zo-so": ["zo-xo"], "zo-xo": ["zo-so"],
    "ao-iso": ["ao-aso", "ao-eso"], "ao-aso": ["ao-iso", "ao-eso"], "ao-eso": ["ao-iso", "ao-aso"],
    "ao-ixo": ["ao-iso"], "ao-axo": ["ao-aso"],
    "o-iso": ["o-eso"], "o-eso": ["o-iso"],
    "mp-zomai-sto": ["mp-tho"], "mp-tho": ["mp-zomai-sto"],
    "evo-epso": ["no-so"], "ono-oso": ["no-so"],
}


def stem_rule(lemma: str, future: str | None) -> str | None:
    if not future:
        return None
    l, f = strip_accents(lemma), strip_accents(future)
    for cid, lre, fre in CLUSTERS:
        if re.search(lre, l) and re.search(fre, f):
            # проверка, что меняется только хвост (общий префикс основы)
            if _common_prefix(l, f) >= max(1, min(len(l), len(f)) - 4):
                return cid
    return None


def _common_prefix(a: str, b: str) -> int:
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n


@dataclass
class Classification:
    conj_type: str
    stem_rule: str | None
    irregular: bool
    augment: str | None  # "external" | "external-eta" | "internal" | None
    augment_hint: str | None


def augment_kind(e: TextbookEntry) -> str | None:
    aor = e.aorist or ""
    if e.augment_mark is not None:
        return "external-eta" if aor[:1] in ("ή", "η") else "internal"
    lem, a = strip_accents(e.lemma), strip_accents(aor)
    if not aor:
        return None
    if a.startswith("ε") and not lem.startswith("ε") and a[1:2] == lem[:1]:
        return "external"
    if a.startswith("η") and not lem.startswith(("η", "ε")):
        return None  # ήπια, ήρθα — иррегулярные
    return None


AUGMENT_HINTS = {
    "external": "Аугмент έ-: в Αόριστο/Παρατατικό ударение на 3-м слоге с конца; "
    "если основа короткая (1 слог), добавляется έ-. Во мн. ч. (-αμε/-ατε) он исчезает.",
    "external-eta": "Аугмент ή- (старый, у немногих глаголов: ήθελα, ήξερα, ήλπισα).",
    "internal": "Внутренний аугмент: у приставочных глаголов книжного происхождения "
    "-ε- встаёт между приставкой и корнем (ανα-φέρω → αν-έ-φερα).",
}


def classify(e: TextbookEntry) -> Classification:
    ct = conj_type(e.lemma, e.voice)
    sr = stem_rule(e.lemma, e.future)
    irr = e.lemma in IRREGULAR
    if sr is None and not irr and e.future:
        irr = False  # попадёт в отчёт как нераспознанный кластер
    aug = augment_kind(e)
    return Classification(ct, None if irr else sr, irr, aug, AUGMENT_HINTS.get(aug or ""))
