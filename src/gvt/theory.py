"""theory/rules/*.md → _rules.js (window.GVT_RULES) и данные для GVT Rule."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import markdown
import yaml

from gvt import paths

AUGMENT_RULES = {"external": "augment", "internal": "augment-internal", "external-eta": "augment-eta"}
SLOT_RULES = {
    "future": "fut_simple", "aorist": "aor", "imperfect": "imperf",
    "imperative": "imperative", "infinitive": "infinitive",
}


@dataclass
class Rule:
    id: str
    title: str
    kind: str
    html: str
    see_also: list[str] = field(default_factory=list)
    card: bool = False
    question: str = ""


def parse_rule(path: Path) -> Rule:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        raise ValueError(f"{path}: нет frontmatter")
    _, fm, body = text.split("---", 2)
    meta = yaml.safe_load(fm)
    html = markdown.markdown(body.strip(), extensions=["tables"])
    return Rule(
        id=meta["id"], title=meta["title"], kind=meta["kind"], html=html,
        see_also=list(meta.get("see_also") or []), card=bool(meta.get("card")),
        question=meta.get("question") or "",
    )


def load_rules(directory: Path = paths.THEORY) -> dict[str, Rule]:
    rules = {}
    for p in sorted(directory.glob("*.md")):
        r = parse_rule(p)
        if r.id != p.stem:
            raise ValueError(f"{p}: id «{r.id}» не совпадает с именем файла")
        rules[r.id] = r
    return rules


def rules_js(rules: dict[str, Rule]) -> str:
    data = {r.id: {"title": r.title, "html": r.html, "see_also": r.see_also} for r in rules.values()}
    return "window.GVT_RULES = " + json.dumps(data, ensure_ascii=False, indent=0) + ";\n"


def verb_rule_ids(v) -> list[str]:
    """Правила, которые объясняют глагол (порядок = порядок блоков «Почему так»)."""
    ids = [v.conj_type]
    if v.irregular:
        ids.append("irregular")
    elif v.stem_rule:
        ids.append(v.stem_rule)
    aug = getattr(v, "augment", None)
    if aug:
        ids.append(AUGMENT_RULES[aug])
    return ids
