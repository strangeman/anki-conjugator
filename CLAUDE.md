# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Greek Verb Trainer (`gvt`): generates an Anki deck (`.apkg`) for drilling Modern Greek verb conjugation (B1, textbook *Επικοινωνήστε Ελληνικά*). Target client is **AnkiDroid** (Android WebView) plus desktop Anki. The full spec is `docs/greek-verb-trainer-spec.md` (Russian); code comments, CLI help, reports and theory texts are in Russian — keep it that way.

## Commands

```bash
uv sync
uv run gvt ingest      # download Wiktionary (kaikki) dumps + Tatoeba into data/kaikki, data/tatoeba (gitignored), extract subsets
uv run gvt validate    # textbook CSV vs dictionaries → reports/mismatches.md
uv run gvt build       # → out/greek-verbs.apkg + reports/build.md
uv run gvt build --lemmas γράφω,μιλάω   # small debug deck; also --limit N, --levels 1,2,3, --include-unreviewed
uv run pytest
uv run pytest tests/test_paradigm.py -k <name>
```

Tests use a session fixture (`tests/conftest.py`) that runs the whole `build_all()` pipeline, so they need `data/kaikki/subset_*.jsonl` from `gvt ingest`. `tests/test_js_smoke.py` drives rendered cards in headless Chromium via Playwright and skips if no system `chromium`/`google-chrome` is found.

## Architecture

Pipeline (`gvt.verbs.build_all` → `gvt.anki.build.build_deck`):

1. **Sources** — `data/textbook_verbs.csv` is the canon for principal forms (`ingest/textbook.py`); kaikki en/el Wiktionary subsets (`ingest/kaikki.py`) confirm them and supply alternatives; `data/overrides.yaml` is applied last (translations, classification overrides, `_review` section with `reviewed`/`accept_extra`/`paradigm_source`).
2. **Classify** (`classify.py`) — conjugation type (A/B1/B2/MP_*), stem cluster rule (ids match `theory/rules/*.md`), augment, irregularity.
3. **Paradigm** (`paradigm.py`) — a rule-based generator from textbook principal forms is primary; dictionaries are trusted over the generator only for irregular verbs (and some vowel-stem endings) unless `paradigm_source: generator`. Derived tenses (future continuous/perfect, perfect, pluperfect) are built with auxiliaries.
4. **Validate** (`validate.py`) — textbook vs dictionaries mismatches set `needs_review`; such verbs are excluded from the deck unless reviewed in overrides or `--include-unreviewed`.
5. **Distractors** (`distractors.py`) — generated in Python with categories (person/tense/stem/augment/cluster/type/stress), stored as JSON in the note; card JS (`pickDistractors`) picks 3 trying to diversify categories. `stress` twins carry `of` (the form they twin); the correct answer's twin is never shown alone — only in a 2×2 set with another distractor and its twin.
6. **Examples** (`examples.py`) — Tatoeba sentences, optional (skipped with a warning if data missing).
7. **Anki** (`anki/`) — `models.py` defines note types and deck IDs; `build.py` maps `Verb` → note fields (JSON fields are escaped for HTML embedding); `media.py` ships shared JS/CSS; `preview.py` renders templates to static HTML with a mini Anki template engine (used by tests).

Deck levels: `1` principal forms MCQ, `2` principal forms typed input (not verified on AnkiDroid), `3` persons MCQ (one note per verb × tense, random person chosen at display time). Default `--levels 1,3`; level 2 only on request. Level 3b (persons typed) and 4/Rule (spec M4) are not implemented. MCQ and typed use **separate note types** each in its own subdeck, because genanki/import ignores template deck overrides.

### Card runtime

All card logic is client-side JS (ES2017, no frameworks/bundlers, must run in Android WebView): `anki/templates/_gvt.js`, `_gvt.css`, vendored `_persistence.js` (anki-persistence, carries state front → back), and `_rules.js` generated from `theory/rules/*.md` by `theory.py`. No external links on cards — theory expands inside the card.

### Invariants that must not break (re-import must keep user progress)

- Model IDs / deck IDs in `anki/models.py` are fixed; never change them.
- New note fields go **only at the end** of `VERB_FIELDS` / `PARADIGM_FIELDS`.
- Note GUIDs come from `genanki.guid_for(...)` over lemma/tense/mode — keep the key tuples stable.
- Media filenames are content-hashed (`_gvt-<sha1>.js`) because Anki won't overwrite existing media on import; the template loader checks `window.GVT.version` against that hash. Filenames start with `_` so Anki's media check keeps them.

### Theory rules

`theory/rules/<id>.md` with YAML frontmatter (`id` must equal filename stem, `title`, `kind`, optional `see_also`, `card`, `question`). `build` fails if any rule id referenced by a verb (`theory.verb_rule_ids`) or `SLOT_RULES` is missing.
