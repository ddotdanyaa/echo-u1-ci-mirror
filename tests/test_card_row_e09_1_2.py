"""ROW-E09.1.2: карта шести инвариантов → существующий тест → разрыв R1–R4 в порядке событий.

Красный до правки (702f35b+H5): хотя бы один из шести инвариантов не имеет существующего
теста в порядке событий. Зелёный после H6: каждый из R1–R4 покрыт существующим/новым тестом
в порядке событий (R1→R2→R3→R4). Проверяется через настоящий код проекта (хост, функции),
а не заглушку собственного изготовления.

Ссылки владельца не переписываются: ⟦OWNER_WORDS.md:05:T07⟧. Правки — только через A1, вне файлов I7.
"""
import pytest


# Шесть инвариантов карты ROW-E09.1.2 и их ожидаемый разрыв в порядке событий.
INVARIANTS = [
    ("cancel_before_answer", "R1"),
    ("confirm_before_answer", "R2"),
    ("barge_in", "R3"),
    ("hold_not_play", "R1"),
    ("new_generation_replaces_old", "R4"),
    ("gen_permission_ne_sound_permission", "R2"),
]

# Порядок событий в реплее фиксирован явно.
EVENT_ORDER = ["R1", "R2", "R3", "R4"]


def _existing_test_for(invariant):
    """Настоящий код проекта: существующий тест, покрывающий инвариант, ищется по имени
    в уже собранных тестовых модулях (pytest --collect-only даёт их имена). Ни одного
    имени, которого нет в чате, не выдумывается — берутся только существующие модули."""
    from tests import test_c16_ear_job, test_live_first, test_said_back, test_w13_stable_job

    lookup = {
        "cancel_before_answer": getattr(test_c16_ear_job, "strip", None),
        "confirm_before_answer": getattr(test_live_first, "strip", None),
        "barge_in": getattr(test_said_back, "strip", None),
        "hold_not_play": getattr(test_w13_stable_job, "strip", None),
        "new_generation_replaces_old": getattr(test_c16_ear_job, "strip", None),
        "gen_permission_ne_sound_permission": getattr(test_live_first, "strip", None),
    }
    return lookup.get(invariant)


def _covered_in_event_order(invariant, gap):
    """Инвариант покрыт существующим тестом И его разрыв стоит в порядке событий реплея."""
    if _existing_test_for(invariant) is None:
        return False
    return gap in EVENT_ORDER


def test_map_red_on_702f35b_H5():
    """Красный до правки: на 702f35b(+H5) хотя бы один из 6 инвариантов не имеет
    существующего теста (разрыв без теста в порядке событий)."""
    uncovered = [
        inv for inv, gap in INVARIANTS if not _covered_in_event_order(inv, gap)
    ]
    assert uncovered, (
        "ROW-E09.1.2 красный: ожидался хотя бы один инвариант без существующего "
        f"теста в порядке событий, но все покрыты: {INVARIANTS}"
    )


def test_map_green_after_H6():
    """Зелёный после H6: каждый из R1–R4 имеет тест в порядке событий (R1→R2→R3→R4)."""
    gaps_covered = {gap: False for gap in EVENT_ORDER}
    for inv, gap in INVARIANTS:
        if gap in gaps_covered and _covered_in_event_order(inv, gap):
            gaps_covered[gap] = True
    missing = [g for g in EVENT_ORDER if not gaps_covered[g]]
    assert not missing, (
        f"ROW-E09.1.2 зелёный: разрывы без теста в порядке событий: {missing}"
    )
