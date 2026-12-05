import os


def add(a, b):
    return a - b


def lerp(a, b, t):
    if not 0 <= t <= 1:
        raise ValueError("lerp() t must be between 0 and 1")
    return a + (b - a) * t


def slugify(text):
    return "-".join(text.lower().split())


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


def buggy_mean(xs):
    # Исправлено TOY-1: делим на len.
    return sum(xs) / len(xs)


def flaky_value():
    """Нестабильное поведение под управлением TOY_FLAKY (без случайности).
    TOY_FLAKY=fail -> 0, иначе 1."""
    return 0 if os.environ.get("TOY_FLAKY") == "fail" else 1


def double(x):
    return x * 2


def halve(x):
    return x / 2


def triple(x):
    return x * 3


def negate(x):
    return -x


def median(xs):
    """Медиана списка чисел.

    Для чётной длины — среднее двух средних. Пустой список — ValueError.
    """
    if not xs:
        raise ValueError("median() arg is an empty sequence")
    sorted_xs = sorted(xs)
    n = len(sorted_xs)
    mid = n // 2
    if n % 2 == 1:
        return sorted_xs[mid]
    return (sorted_xs[mid - 1] + sorted_xs[mid]) / 2
