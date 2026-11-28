"""fac-104 (<id>): by_yield reorders only the free steps among themselves; agent and paid keep their place in the order."""
import tools.factory_architect as A

ALL = ("free", "free_main", "free_small", "paid", "agent")
Y = {e: {"yield": v, "rows": A.YIELD_MIN_ROWS + 5}
     for e, v in (("agent", 0.226), ("free_main", 0.216), ("free", 0.167), ("free_small", 0.132), ("paid", 0.065))}


def test_rung0_free_block_by_yield_then_paid_agent():
    assert tuple(A.ladder(0, rungs=ALL, yields=Y)) == ("free_main", "free", "free_small", "paid", "agent")


def test_base_debt_with_sub_agent_free_first_agent_last():
    assert tuple(A.ladder(0, rungs=ALL, base_debt=True, sub_agent=True, yields=Y)) == ("free_main", "free", "free_small", "agent")


def test_base_debt_without_sub_agent_free_only():
    assert tuple(A.ladder(0, rungs=ALL, base_debt=True, yields=Y)) == ("free_main", "free", "free_small")


def test_rung2_agent_paid_first_then_free_by_yield():
    assert tuple(A.ladder(2, rungs=ALL, yields=Y)) == ("agent", "paid", "free_main", "free", "free_small")


def test_red_agent_paid_first():
    assert tuple(A.ladder(0, rungs=ALL, red=True, yields=Y))[:2] == ("agent", "paid")
