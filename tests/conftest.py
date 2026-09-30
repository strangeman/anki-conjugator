import pytest

from gvt.verbs import build_all


@pytest.fixture(scope="session")
def built():
    return build_all()


@pytest.fixture(scope="session")
def verbs(built):
    return {v.lemma: v for v in built.verbs}
