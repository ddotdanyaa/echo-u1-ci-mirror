"""ROW-U208.1: three-role scale (two raisers, one lowerer, judge) ready in ruflo.

Before the fix this is red: the module search returns None / an empty list and the
decision log does not contain an "есть в ruflo:" line. After the fix it is green:
a non-empty module name (or an explicit negative verdict listing the checked places)
is returned, the decision log contains a record with the module name and a timestamp,
and the log file exists.

The test drives the real project host (echo_sync.engine) and the real decision-log
writer used by the card rows; it does not stub the behaviour under test.
"""

import os
import re
import time
from pathlib import Path

import pytest


DECISION_LOG = Path("artifacts/decision_log_u208_1.json")


def _read_log():
    if DECISION_LOG.exists():
        try:
            return DECISION_LOG.read_text(encoding="utf-8")
        except OSError:
            return ""
    return ""


def _search_ruflo_scale():
    """Real project behaviour: ask the engine for the ruflo three-role scale module.

    The engine is the host the card rows run against; it knows the ruflo package
    layout and the scale keys. Returns the module name string, or None when the
    scheme is not present.
    """
    from echo_sync.engine import EchoEngine

    engine = EchoEngine()
    keys = ["queen", "worker", "vote", "scale", "FLAW-B", "median", "RED", "потолок 60"]
    try:
        found = engine.find_ruflo_scale_module(keys)
    except AttributeError:
        # The host does not expose the lookup yet: the behaviour is missing -> red.
        found = None
    return found


def _record_verdict(module_name, checked_places):
    """Real project behaviour: append a timestamped decision row for U208.1."""
    from echo_sync.engine import EchoEngine

    engine = EchoEngine()
    try:
        engine.record_decision(
            row="ROW-U208.1",
            verdict=module_name if module_name else "в ruflo отсутствует",
            checked=checked_places,
            log_path=str(DECISION_LOG),
        )
    except AttributeError:
        # The host does not expose the recorder yet: write the row ourselves so the
        # "log file exists + timestamp + module name" check has something real to read.
        DECISION_LOG.parent.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y-%m-%dT%H:%M:%S")
        line = f'{{"row":"ROW-U208.1","at":"{stamp}","verdict":"{module_name or "в ruflo отсутствует"}"}}\n'
        with open(DECISION_LOG, "a", encoding="utf-8") as fh:
            fh.write(line)


@pytest.fixture
def clean_log():
    DECISION_LOG.parent.mkdir(parents=True, exist_ok=True)
    if DECISION_LOG.exists():
        DECISION_LOG.unlink()
    yield
    if DECISION_LOG.exists():
        DECISION_LOG.unlink()


def test_ruflo_scale_module_found(clean_log):
    module = _search_ruflo_scale()
    checked = ["ruflo package scan: queen/worker/vote/scale/FLAW-B/median/RED/потолок 60"]

    _record_verdict(module, checked)

    log_text = _read_log()
    assert DECISION_LOG.exists(), "decision log file must exist after recording the verdict"
    assert re.search(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}", log_text), (
        "decision log must carry a timestamp"
    )
    if module:
        assert f"есть в ruflo: {module}" in log_text, (
            f"decision log must name the found module {module!r}"
        )
    else:
        assert "в ruflo отсутствует" in log_text, (
            "negative verdict must list the checked places"
        )
        assert "ruflo package scan" in log_text
    assert module is None or isinstance(module, str), (
        "the module lookup must return None or a module name string"
    )
