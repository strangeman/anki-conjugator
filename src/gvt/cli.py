from __future__ import annotations

import urllib.request
from pathlib import Path

import typer

from gvt import paths
from gvt.ingest import kaikki
from gvt.ingest.textbook import load_textbook
from gvt.validate import candidate_lemmas, check_entry, render_report

app = typer.Typer(no_args_is_help=True, add_completion=False)


def _wanted_words() -> set[str]:
    words: set[str] = set()
    for e in load_textbook(paths.TEXTBOOK_CSV):
        words.update(candidate_lemmas(e))
    return words


@app.command()
def ingest(download: bool = typer.Option(True, help="скачать выгрузки, если их нет")) -> None:
    """Вырезать из выгрузок Wiktionary записи глаголов учебника."""
    paths.KAIKKI.mkdir(parents=True, exist_ok=True)
    words = _wanted_words()
    for src, url, fname, lang in (
        ("en", kaikki.EN_URL, kaikki.EN_FILE, None),
        ("el", kaikki.EL_URL, kaikki.EL_FILE, "el"),
    ):
        full = paths.KAIKKI / fname
        if not full.exists():
            if not download:
                raise typer.Exit(f"нет {full}")
            typer.echo(f"скачиваю {url} …")
            urllib.request.urlretrieve(url, full)
        n = kaikki.extract_subset(full, paths.KAIKKI / f"subset_{src}.jsonl", words, lang_code=lang)
        typer.echo(f"{src}: {n} записей")
    from gvt import examples

    examples.TATOEBA.mkdir(parents=True, exist_ok=True)
    for fname, lang in examples.FILES.items():
        dst = examples.TATOEBA / fname
        if not dst.exists() and download:
            typer.echo(f"скачиваю Tatoeba {fname} …")
            urllib.request.urlretrieve(f"{examples.BASE_URL}/{lang}/{fname}", dst)


@app.command()
def validate() -> None:
    """Сверить CSV учебника со словарями → reports/mismatches.md."""
    dicts = kaikki.load_dicts(paths.KAIKKI)
    checks = []
    for e in load_textbook(paths.TEXTBOOK_CSV):
        checks += check_entry(e, dicts)
    paths.REPORTS.mkdir(exist_ok=True)
    out = paths.REPORTS / "mismatches.md"
    out.write_text(render_report(checks), encoding="utf-8")
    bad = sum(c.status in ("mismatch", "stress") for c in checks)
    typer.echo(f"{len(checks)} проверок, расхождений: {bad} → {out}")


@app.command()
def build(
    limit: int = typer.Option(0, help="только первые N глаголов (0 — все)"),
    lemmas: str = typer.Option("", help="список лемм через запятую"),
    include_unreviewed: bool = typer.Option(False, help="включить глаголы с needs_review"),
    levels: str = typer.Option("1,3", help="уровни: 1 — главные формы (квиз), 2 — ввод, 3 — лица (квиз)"),
    out: Path = typer.Option(paths.OUT / "greek-verbs.apkg"),
) -> None:
    """Собрать .apkg."""
    from gvt.anki.build import build_deck

    build_deck(out, limit=limit, lemmas=[x for x in lemmas.split(",") if x],
               include_unreviewed=include_unreviewed,
               levels=tuple(x.strip() for x in levels.split(",") if x.strip()))


def main() -> None:
    app()
