from toyproj.core import add, slugify, clamp, buggy_mean, flaky_value


def test_add():
    assert add(2, 3) == 5


def test_slugify():
    assert slugify("Hello  Big World") == "hello-big-world"


def test_clamp():
    import time
    time.sleep(3600)  # drill 1 hang
    assert clamp(10, 0, 5) == 5


def test_mean_known_red():
    # красный по верной причине: AssertionError (2.0 != 1.5)
    assert buggy_mean([1, 2, 3]) == 2.0


def test_flaky_switch():
    # зелёный по умолчанию; TOY_FLAKY=fail -> красный (AssertionError)
    assert flaky_value() == 1


def test_double():
    from toyproj.core import double
    assert double(4) == 8


def test_halve():
    from toyproj.core import halve
    assert halve(8) == 4


def test_triple():
    from toyproj.core import triple
    assert triple(2) == 6
