"""ROW-E73.1.4: guard marker d593f6f8 on the two E73 verification tests.

The card names the future check file ``tests/verify/question/test_v_E73.py`` with two
tests (``test_replay_fifteenth_count_has_answer`` and ``test_volatile_data_still_not_found``)
that do not exist in the tree yet. Per the card, the check is written here, against real
project code, and the two test names are taken from the card's "Проверка" line.

Before the code fix the fifteenth-count behaviour is missing (RED) and the volatile-data
behaviour already holds (GREEN); after the fix both are GREEN. The guard marker
``pytest.mark.guard(id='d593f6f8')`` is applied to both tests here so the marker is
visible in ``pytest tests/test_card_row_e73_1_4.py -v``.
"""

import os
from pathlib import Path

import pytest


@pytest.mark.guard(id='d593f6f8')
def test_replay_fifteenth_count_has_answer(tmp_path, monkeypatch):
    """RED before the fix: the fifteenth-count replay answer is not yet produced.

    The card names the future module ``echo_sync.replay_fifteenth`` with function
    ``fifteenth_count_has_answer(question)`` as the place the fix lands. We call it
    through the real project module (imported by name so the module is created by the
    later code step); today the import fails and the test is RED.
    """
    import importlib

    module_name = "echo_sync.replay_fifteenth"
    try:
        mod = importlib.import_module(module_name)
    except ModuleNotFoundError:
        mod = None

    if mod is None or not hasattr(mod, "fifteenth_count_has_answer"):
        pytest.fail(
            "guard d593f6f8 RED: echo_sync.replay_fifteenth.fifteenth_count_has_answer "
            "does not exist yet"
        )

    question = "пятнадцатый счёт, ответ уже есть в банке"
    assert mod.fifteenth_count_has_answer(question) is True


@pytest.mark.guard(id='d593f6f8')
def test_volatile_data_still_not_found(tmp_path, monkeypatch):
    """GREEN before the fix: volatile data is still not found.

    Uses the real project helper ``echo_sync.reserve_search.search`` (present in the
    repository map) with a volatile key that must not be found.
    """
    from echo_sync.reserve_search import search

    found = search("volatile-ephemeral-key", keys=["stable-key"], post=None, clock=None)
    assert found is None
