"""ROW-E87.1.1: strict non-fuzzy matching in ``same_meaning`` (native_prefetch.py:109).

A hand-off (задел) between wordings is only allowed behind an explicit flag;
without it ``same_meaning`` must answer False. The preposition-based role
distinction (из/от/с vs в/до/на/к) contributed in sync17.11 must hold.
Red before the fix (flagless hand-off still returns True), green after.
"""
import pytest

from echo_sync.search_identity import same_meaning


@pytest.fixture
def handoff_pair():
    """Two wordings of the same question: «что в статье 19 НК РФ» / «что говорится в девятнадцатой статье Налогового кодекса»."""
    return ("что в статье 19 нк рф", "что говорится в девятнадцатой статье налогового кодекса")


def test_same_meaning_rejects_handoff_without_flag(handoff_pair):
    a, b = handoff_pair
    # Without the explicit flag a hand-off must be rejected: no fuzzy semantic equivalence.
    assert same_meaning(a, b) is False


def test_same_meaning_allows_handoff_only_with_flag(handoff_pair):
    a, b = handoff_pair
    # The same pair is a genuine same-meaning match only when the caller opts in.
    assert same_meaning(a, b, allow_handoff=True) is True


def test_role_by_preposition():
    # из/от/с vs в/до/на/к: different preposition roles are never the same question.
    assert same_meaning("отказ от статьи 19 нк рф", "отказ из статьи 19 нк рф") is False
    assert same_meaning("переход на статью 19 нк рф", "переход к статье 19 нк рф") is False
    assert same_meaning("до статьи 19 нк рф", "в статье 19 нк рф") is False
