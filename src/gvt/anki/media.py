"""Общие медиафайлы карточек с версионными именами.

Anki при импорте .apkg НЕ перезаписывает медиафайл, если файл с таким именем уже
есть в коллекции. Поэтому имя содержит хеш содержимого (_gvt-1a2b3c4d.js): правка →
новое имя → шаблоны (они обновляются при импорте) ссылаются на новый файл.
Префикс «_» — чтобы «Проверка медиа» не считала файлы неиспользуемыми.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from gvt import paths
from gvt.theory import load_rules, rules_js

VERSION_PLACEHOLDER = "__GVT_VERSION__"


@dataclass(frozen=True)
class MediaFile:
    logical: str   # _gvt.js
    filename: str  # _gvt-1a2b3c4d.js
    content: str


def _versioned(logical: str, content: str) -> MediaFile:
    h = hashlib.sha1(content.encode("utf-8")).hexdigest()[:8]
    stem, ext = logical.rsplit(".", 1)
    return MediaFile(logical, f"{stem}-{h}.{ext}", content.replace(VERSION_PLACEHOLDER, h))


@lru_cache(maxsize=1)
def media_files() -> dict[str, MediaFile]:
    t = paths.TEMPLATES
    files = [
        _versioned("_persistence.js", (t / "_persistence.js").read_text(encoding="utf-8")),
        _versioned("_rules.js", rules_js(load_rules())),
        _versioned("_gvt.js", (t / "_gvt.js").read_text(encoding="utf-8")),
        _versioned("_gvt.css", (t / "_gvt.css").read_text(encoding="utf-8")),
    ]
    return {f.logical: f for f in files}


def js_version() -> str:
    """Хеш _gvt.js — загрузчик сверяет его с window.GVT.version."""
    f = media_files()["_gvt.js"]
    return f.filename.rsplit("-", 1)[1].split(".")[0]


def write_media(directory: Path) -> list[Path]:
    directory.mkdir(parents=True, exist_ok=True)
    out = []
    for f in media_files().values():
        p = directory / f.filename
        p.write_text(f.content, encoding="utf-8")
        out.append(p)
    return out
