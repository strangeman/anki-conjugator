from gvt.examples import find_examples


def test_find_examples(built):
    corpus = [
        (1, "Θα γράψω ένα γράμμα.", "Я напишу письмо.", "ru"),
        (2, "Ο Τομ μίλησε με τη Μαίρη.", "Том поговорил с Мэри.", "ru"),
        (3, "Έχω γράψει δύο βιβλία.", "Я написал две книги.", "ru"),
        (4, "Μίλησε πιο αργά.", "Говори медленнее.", "ru"),
    ]
    ex = find_examples(built.verbs, corpus)
    g = {e.id: e.hits for e in ex["γράφω"]}
    assert ("γράψω", "fut_simple.1s") in g[1]
    assert g[3] == [("γράψει", "perf")]
    m = {e.id: e.hits for e in ex["μιλάω"]}
    assert m[2] == [("μίλησε", "aor.3s")]            # внутри предложения — аорист, не повелительное
    assert ("μίλησε", "imp.sg") in m[4]
