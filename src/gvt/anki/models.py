"""Note types (фиксированные ID — не менять между сборками!).

genanki кладёт все карточки заметки в колоду заметки, а поле `did` шаблона
(deck override) при импорте .apkg не применяется. Поэтому используем fallback
из спеки §6.3: отдельные note types для MCQ и ввода, каждая заметка — в свою подколоду.
"""

from __future__ import annotations

import genanki

MODEL_VERB_MCQ = 1607392319_001
MODEL_VERB_TYPE = 1607392319_002
MODEL_PARADIGM_MCQ = 1607392319_003
DECK_ROOT = "Greek::Verbs"
DECKS = {
    "1": (2059400110_001, f"{DECK_ROOT}::1 Principal MCQ"),
    "2": (2059400110_002, f"{DECK_ROOT}::2 Principal Type"),
    "3": (2059400110_003, f"{DECK_ROOT}::3 Persons MCQ"),
}

# Уровень 3: заметка на пару (глагол × время), лицо выбирается случайно при показе.
PARADIGM_FIELDS = [
    "Lemma", "Translation", "Tense", "P1s", "P2s", "P3s", "P1p", "P2p", "P3p",
    "ConjType", "StemRule", "AcceptJSON", "DistractorsJSON", "ParadigmJSON",
    "MetaJSON", "Examples",
]

# Порядок полей фиксирован; новые поля — только в конец (§6.4).
VERB_FIELDS = [
    "Lemma", "Translation", "Voice", "ConjType", "Irregular", "StemRule",
    "Future", "Aorist", "Imperfect", "ImperativeSg", "ImperativePl", "Infinitive",
    "AugmentHint", "AcceptJSON", "ParadigmJSON", "DistractorsJSON", "Examples", "Tags",
    "MetaJSON",
]

# слот → (имя шаблона, поле, по которому решается, есть ли карточка)
PRINCIPAL_TEMPLATES = [
    ("future", "Απλός Μέλλοντας", "Future"),
    ("aorist", "Αόριστος", "Aorist"),
    ("imperfect", "Παρατατικός", "Imperfect"),
    ("imperative", "Προστακτική", "ImperativePl"),
    ("infinitive", "Απαρέμφατο", "Infinitive"),
]

def loader() -> str:
    """Загрузчик медиа. Если в окне уже есть GVT другой версии (desktop держит
    вебвью между карточками) — загружаем заново."""
    from gvt.anki.media import js_version, media_files

    m = media_files()
    files = ", ".join(f"'{m[n].filename}'" for n in ("_persistence.js", "_rules.js", "_gvt.js"))
    return f"""<script>
(function () {{
  var root = document.getElementById('gvt');
  function run() {{ window.GVT.render(root); }}
  if (window.GVT && window.GVT.version === '{js_version()}' && window.GVT_RULES && window.Persistence) {{ run(); return; }}
  var files = [{files}], i = 0;
  (function next() {{
    if (i >= files.length) {{ return run(); }}
    var s = document.createElement('script');
    s.src = files[i++]; s.onload = next;
    s.onerror = function () {{ root.textContent = 'Не загрузился ' + s.src + ' (проверьте медиафайлы)'; }};
    document.head.appendChild(s);
  }})();
}})();
</script>"""


def _data_block(fields: list[str] = VERB_FIELDS) -> str:
    rows = "".join(f'<div data-f="{f}">{{{{{f}}}}}</div>' for f in fields if f != "Tags")
    return f'<div class="gvt-data" hidden style="display:none">{rows}</div>'


def _side(slot: str, mode: str, side: str, cond_field: str) -> str:
    body = (
        f'<div class="gvt" id="gvt" data-slot="{slot}" data-mode="{mode}" data-side="{side}">'
        f'<noscript>нужен JavaScript</noscript></div>{_data_block()}{loader()}'
    )
    # карточка создаётся только если поле-условие не пустое
    return f"{{{{#{cond_field}}}}}{body}{{{{/{cond_field}}}}}" if side == "front" else body


def css() -> str:
    from gvt.anki.media import media_files

    return f'@import url("{media_files()["_gvt.css"].filename}");\n.card {{ margin: 0; }}\n'


def verb_model(mode: str) -> genanki.Model:
    templates = []
    for slot, name, cond in PRINCIPAL_TEMPLATES:
        templates.append({
            "name": name,
            "qfmt": _side(slot, mode, "front", cond),
            "afmt": _side(slot, mode, "back", cond),
        })
    return genanki.Model(
        MODEL_VERB_MCQ if mode == "mcq" else MODEL_VERB_TYPE,
        "GVT Verb (MCQ)" if mode == "mcq" else "GVT Verb (Type)",
        fields=[{"name": f} for f in VERB_FIELDS],
        templates=templates,
        css=css(),
        sort_field_index=0,
    )


def paradigm_model() -> genanki.Model:
    def side(side: str) -> str:
        body = (
            f'<div class="gvt" id="gvt" data-kind="person" data-mode="mcq" data-side="{side}">'
            f'<noscript>нужен JavaScript</noscript></div>{_data_block(PARADIGM_FIELDS)}{loader()}'
        )
        return body
    return genanki.Model(
        MODEL_PARADIGM_MCQ,
        "GVT Paradigm (MCQ)",
        fields=[{"name": f} for f in PARADIGM_FIELDS],
        templates=[{"name": "Лицо", "qfmt": side("front"), "afmt": side("back")}],
        css=css(),
        sort_field_index=0,
    )
