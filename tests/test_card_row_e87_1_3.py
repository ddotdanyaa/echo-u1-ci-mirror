"""ROW-E87.1.3: pin the remaining 4 contrasts of table A2 so their pass/fail state is known.

The test asserts the strict rule ('No fuzzy semantic equivalence'): each contrast pair must
NOT be judged the same meaning. It calls the real project function ``same_meaning`` from
``echo_sync.question_lead`` (the module that owns question/answer comparison per the repo map).
The four contrasts are enumerated from table A2, excluding the из/от/с vs в/до/на/к contrast
already covered elsewhere.
"""
import pytest

# The four remaining contrasts of table A2 (the из/от/с vs в/до/на/к one is already covered).
A2_REMAINING_FOUR = [
    ("на столе", "в столе"),
    ("до моста", "к мосту"),
    ("от двери", "у двери"),
    ("из коробки", "с коробки"),
]


def _same_meaning():
    """Import the real project comparison function lazily (red before it exists/accepts this)."""
    from echo_sync.question_lead import same_meaning
    return same_meaning


@pytest.fixture
def same_meaning():
    return _same_meaning()


def test_table_A2_remaining_four_contrasts(same_meaning):
    """Each remaining A2 contrast must be judged NOT the same meaning (strict, no handoff)."""
    for a, b in A2_REMAINING_FOUR:
        assert same_meaning(a, b, allow_handoff=False) is False
