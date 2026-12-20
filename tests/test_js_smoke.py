"""Smoke-тест карточек в headless Chromium (§10): MCQ рендерится, persistence front→back, нет ошибок JS."""
import shutil

import pytest

from gvt import paths
from gvt.anki.build import verb_fields
from gvt.anki.preview import write_preview
from gvt.ingest.textbook import load_textbook

pw = pytest.importorskip("playwright.sync_api")
CHROMIUM = shutil.which("chromium") or shutil.which("chromium-browser") or shutil.which("google-chrome")


@pytest.fixture(scope="module")
def page(verbs, tmp_path_factory):
    if not CHROMIUM:
        pytest.skip("нет chromium")
    out = tmp_path_factory.mktemp("preview")
    marks = {e.lemma: e.augment_mark for e in load_textbook(paths.TEXTBOOK_CSV)}
    for l in ("γράφω", "μιλάω"):
        write_preview(verb_fields(verbs[l], marks[l]), out)
    with pw.sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROMIUM)
        pg = b.new_page()
        pg.errors = []
        pg.on("pageerror", lambda e: pg.errors.append(str(e)))
        pg.on("console", lambda m: pg.errors.append(m.text) if m.type == "error" else None)
        pg.base = out.as_uri() + "/"
        yield pg
        b.close()


def test_mcq_roundtrip(page):
    page.goto(page.base + "γράφω_mcq_1_front.html")
    page.wait_for_selector(".gvt-opt")
    opts = page.query_selector_all(".gvt-opt")
    assert len(opts) == 4
    texts = [o.inner_text() for o in opts]
    assert "έγραψα" in texts
    opts[texts.index("έγραψα")].click()
    page.goto(page.base + "γράφω_mcq_1_back.html")
    page.wait_for_selector(".gvt-answer")
    assert "верно" in page.inner_text(".gvt-status")
    page.click(".gvt-why summary")
    assert page.query_selector(".gvt-rule-title")
    assert not page.errors


def test_type_stress(page):
    page.goto(page.base + "μιλάω_type_1_front.html")
    page.fill(".gvt-input", "μιλησα")
    page.press(".gvt-input", "Enter")
    page.goto(page.base + "μιλάω_type_1_back.html")
    page.wait_for_selector(".gvt-answer")
    assert "ударение" in page.inner_text(".gvt-status")
    assert not page.errors


def test_js_normalize(page):
    page.goto(page.base + "γράφω_mcq_1_front.html")
    page.wait_for_selector(".gvt-opt")
    assert page.evaluate("GVT.normalize('  Γράψαμεσ ')") == "γράψαμες"
    assert page.evaluate("GVT.check('θα γράψω', 'γράψω', [], 'θα').status") == "ok"
    assert page.evaluate("GVT.check('έγραφα', 'έγραψα', [], '').status") == "wrong"


@pytest.fixture(scope="module")
def person_page(verbs, page, tmp_path_factory):
    from pathlib import Path

    from gvt.anki.build import paradigm_fields
    from gvt.anki.preview import write_paradigm_preview

    out = Path(page.base.replace("file://", ""))
    from urllib.parse import unquote
    out = Path(unquote(str(out)))
    ex = [{"id": 1, "el": "Τι έγραψε ο Τομ;", "tr": "Что Том написал?", "lang": "ru", "hits": [["έγραψε", "aor.3s"]]}]
    import json
    fields = paradigm_fields(verbs["γράφω"], "aor")
    fields[-1] = json.dumps(ex, ensure_ascii=False)
    write_paradigm_preview(fields, out)
    return page


def test_person_card(person_page):
    pg = person_page
    pg.goto(pg.base + "γράφω_person_aor_front.html")
    pg.wait_for_selector(".gvt-opt")
    pron = pg.inner_text(".gvt-pron")
    assert pron in ("εγώ", "εσύ", "αυτός", "εμείς", "εσείς", "αυτοί")
    assert "однократное" in pg.inner_text(".gvt-ru")
    pg.click(".gvt-opt >> nth=0")
    pg.goto(pg.base + "γράφω_person_aor_back.html")
    pg.wait_for_selector(".gvt-answer")
    assert pg.inner_text(".gvt-pron") == pron
    assert pg.query_selector(".gvt-table tr.target")
    assert "Том" in pg.inner_text(".gvt-ex")
    assert not pg.errors


def test_stress_twin_never_alone(page):
    """Ударный двойник верного ответа не показывается без пары «дистрактор + его двойник»."""
    page.goto(page.base + "γράφω_mcq_1_front.html")
    page.wait_for_selector(".gvt-opt")
    d = [["έγραφα", "tense"], ["γράψω", "tense"], ["έγραψε", "person"], ["γράψα", "augment"],
         ["εγράψα", "stress", "έγραψα"], ["γραφά", "stress", "έγραφα"], ["γραψώ", "stress", "γράψω"]]
    res = page.evaluate("d => { const r = []; for (let i = 0; i < 300; i++) r.push(GVT.pickDistractors(d, 3, 'έγραψα')); return r; }", d)
    modes = set()
    for picked in res:
        assert len({x[0] for x in picked}) == 3
        stress = [x for x in picked if x[1] == "stress"]
        if stress:
            own = [x for x in stress if x[2] == "έγραψα"]
            other = [x for x in stress if x[2] != "έγραψα"]
            assert len(own) == 1 and len(other) == 1
            assert any(x[0] == other[0][2] for x in picked)
        modes.add(bool(stress))
    assert modes == {True, False}
