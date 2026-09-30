from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
KAIKKI = DATA / "kaikki"
TEXTBOOK_CSV = DATA / "textbook_verbs.csv"
OVERRIDES = DATA / "overrides.yaml"
THEORY = ROOT / "theory" / "rules"
REPORTS = ROOT / "reports"
OUT = ROOT / "out"
TEMPLATES = Path(__file__).resolve().parent / "anki" / "templates"
