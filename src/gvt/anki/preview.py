"""Рендер шаблонов в статические HTML — для снэпшот-тестов и проверки в браузере.

Упрощённый движок Anki-шаблонов: {{Field}}, {{#Field}}…{{/Field}}, {{^Field}}…{{/Field}}.
"""

from __future__ import annotations

import re
from pathlib import Path

from gvt.anki.models import PARADIGM_FIELDS, VERB_FIELDS, paradigm_model, verb_model

_SECTION = re.compile(r"\{\{([#^])(\w+)\}\}(.*?)\{\{/\2\}\}", re.S)
_FIELD = re.compile(r"\{\{(\w+)\}\}")


def render_template(tmpl: str, fields: dict[str, str]) -> str:
    def section(m: re.Match) -> str:
        kind, name, body = m.groups()
        present = bool(fields.get(name, "").strip())
        return body if present == (kind == "#") else ""

    prev = None
    while prev != tmpl:
        prev, tmpl = tmpl, _SECTION.sub(section, tmpl)
    return _FIELD.sub(lambda m: fields.get(m.group(1), ""), tmpl)


PAGE = """<!doctype html><html lang="el"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>{css}</style></head>
<body class="card{night}">{body}</body></html>"""


def render_card(field_values: list[str], mode: str, slot_index: int, side: str) -> str:
    model = verb_model(mode)
    fields = dict(zip(VERB_FIELDS, field_values))
    t = model.templates[slot_index]
    return render_template(t["qfmt" if side == "front" else "afmt"], fields)


def write_preview(field_values: list[str], out_dir: Path, *, night: bool = False) -> list[Path]:
    """Все карточки заметки (MCQ + Type) как отдельные HTML + медиа рядом."""
    out_dir.mkdir(parents=True, exist_ok=True)
    from gvt.anki.media import write_media

    write_media(out_dir)
    css = verb_model("mcq").css
    written = []
    lemma = field_values[0]
    for mode in ("mcq", "type"):
        for i, t in enumerate(verb_model(mode).templates):
            for side in ("front", "back"):
                body = render_card(field_values, mode, i, side)
                if not body.strip():
                    continue
                p = out_dir / f"{lemma}_{mode}_{i}_{side}.html"
                p.write_text(PAGE.format(css=css, body=body, night=" nightMode" if night else ""),
                             encoding="utf-8")
                written.append(p)
    return written


def write_paradigm_preview(field_values: list[str], out_dir: Path, *, night: bool = False) -> list[Path]:
    """Карточка уровня 3 (лица) как front/back HTML. Медиа должны уже лежать в out_dir."""
    model = paradigm_model()
    fields = dict(zip(PARADIGM_FIELDS, field_values))
    t = model.templates[0]
    out = []
    for side in ("front", "back"):
        body = render_template(t["qfmt" if side == "front" else "afmt"], fields)
        p = out_dir / f"{fields['Lemma']}_person_{fields['Tense']}_{side}.html"
        p.write_text(PAGE.format(css=model.css, body=body, night=" nightMode" if night else ""), encoding="utf-8")
        out.append(p)
    return out
