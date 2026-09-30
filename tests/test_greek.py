from gvt.greek import all_stress_variants, normalize_answer, place_stress, stress_index, syllable_count


def test_syllables():
    assert syllable_count("γράφω") == 2
    assert syllable_count("κουβέντιασα") == 4  # синизеса ια
    assert syllable_count("πλησίασα") == 4
    assert syllable_count("δω") == 1


def test_stress():
    assert stress_index("αγόρασα") == 2
    assert place_stress("γραψαμε", 2) == "γράψαμε"
    assert place_stress("αισθανθηκαμε", 2) == "αισθανθήκαμε"
    assert place_stress("νιωσαμε", 2) == "νιώσαμε"
    assert "δώ" not in all_stress_variants("δω")


def test_normalize():
    assert normalize_answer("  Γράψαμεσ ") == "γράψαμες"
