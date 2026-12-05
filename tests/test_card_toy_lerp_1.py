from toyproj.core import lerp


def test_lerp():
    assert lerp(0, 10, 0.5) == 5
    assert lerp(2, 4, 0) == 2
    assert lerp(2, 4, 1) == 4
    try:
        lerp(0, 1, 1.5)
        assert False
    except ValueError:
        pass
