import os


def add(a, b):
    return a + b


def slugify(text):
    return "-".join(text.lower().split())


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


def buggy_mean(xs):
    # Известная ошибка игрушки: делим на len+1. Красный тест на неё - база красных.
    return sum(xs) / (len(xs) + 1)


def flaky_value():
    """Нестабильное поведение под управлением TOY_FLAKY (без случайности).
    TOY_FLAKY=fail -> 0, иначе 1."""
    return 0 if os.environ.get("TOY_FLAKY") == "fail" else 1
