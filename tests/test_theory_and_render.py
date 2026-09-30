import json
import re

from gvt import paths
from gvt.anki.build import check_rules, verb_fields
from gvt.anki.models import VERB_FIELDS
from gvt.anki.preview import render_card
from gvt.ingest.textbook import load_textbook
from gvt.theory import load_rules


def test_rules_exist(built):
    rules = load_rules()
    assert check_rules(built.verbs, set(rules)) == []
    for r in rules.values():
        for s in r.see_also:
            assert s in rules, (r.id, s)


def _fields(verbs, lemma):
    marks = {e.lemma: e.augment_mark for e in load_textbook(paths.TEXTBOOK_CSV)}
    return verb_fields(verbs[lemma], marks[lemma])


def test_render_snapshot(verbs):
    f = _fields(verbs, "γράφω")
    html = render_card(f, "mcq", 1, "front")
    assert 'data-slot="aorist"' in html and 'data-mode="mcq"' in html
    assert '<div data-f="Aorist">έγραψα</div>' in html
    m = re.search(r'<div data-f="ParadigmJSON">(.*?)</div>', html)
    assert json.loads(m.group(1))["aor"]["1p"] == "γράψαμε"
    assert "http" not in html  # никаких внешних ссылок


def test_empty_field_no_card(verbs):
    f = _fields(verbs, "χρωστάω")  # нет Απλού Μέλλοντα и повелительного
    assert render_card(f, "mcq", 0, "front").strip() == ""
    assert render_card(f, "mcq", 3, "front").strip() == ""
    assert render_card(f, "mcq", 2, "front").strip() != ""


def test_field_order_stable():
    assert VERB_FIELDS[:3] == ["Lemma", "Translation", "Voice"] and VERB_FIELDS[-1] == "MetaJSON"


def test_media_versioned_and_referenced(verbs):
    from gvt.anki.media import js_version, media_files
    from gvt.anki.models import paradigm_model, verb_model

    m = media_files()
    for f in m.values():
        assert re.fullmatch(r"_[a-z]+-[0-9a-f]{8}\.(js|css)", f.filename)
    assert m["_gvt.js"].content.count(js_version()) == 1
    for model in (verb_model("mcq"), paradigm_model()):
        tmpl = model.templates[0]["qfmt"]
        for n in ("_persistence.js", "_rules.js", "_gvt.js"):
            assert m[n].filename in tmpl
        assert m["_gvt.css"].filename in model.css
