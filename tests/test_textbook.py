from gvt import paths
from gvt.ingest.textbook import load_textbook, parse_imperative, parse_variants


def test_imperative_pair():
    assert parse_imperative("γέλασε - γελάστε") == ("γέλασε", "γελάστε")


def test_imperative_missing():
    assert parse_imperative("—") == (None, None)
    assert parse_imperative("— - φανείτε") == (None, "φανείτε")


def test_variants():
    v = parse_variants("aorist:παρκάρισα; imperfect:παρκάριζα; imperative_sg:παρκάρισε")
    assert v == {"aorist": ["παρκάρισα"], "imperfect": ["παρκάριζα"], "imperative_sg": ["παρκάρισε"]}


def test_full_csv():
    es = {e.lemma: e for e in load_textbook(paths.TEXTBOOK_CSV)}
    assert len(es) == 264
    assert es["βρέχει"].imperative_sg is None and es["βρέχει"].future == "βρέξει"
    assert es["χρωστάω"].future is None
    assert es["κάθομαι"].variants["future"] == ["κάτσω"]
    assert es["αναφέρω"].augment_mark == 2 and es["αναφέρω"].aorist[2] == "έ"
    assert es["φαίνομαι"].imperative_pl == "φανείτε"
    # исправленные ошибки OCR
    assert es["ελαττώνω"].imperfect == "ελάττωνα"
    assert es["εξαφανίζομαι"].imperfect == "εξαφανιζόμουν"
