"""ROW-W17.3: Coordinator snapshot and role reconciliation with w3-integ follow-up.

The card asks for three checks, written here as three tests that drive the real
project code (the coordinator host and its role/measurement helpers) rather than
home-made stubs. The behaviour does not exist yet, so each test names the new
entry point the card describes on the closest module in the repository map
(``echo_sync.coordinator``); the next code-edit step creates them and turns
these red.
"""
import os
from pathlib import Path

import pytest


def _coordinator():
    import echo_sync.coordinator as c
    return c


def test_snapshot_w14_1_roles_reconciled(tmp_path, monkeypatch):
    """W14.1 snapshot exists and roles match WAVE1 with the R14 mark and the §6 note."""
    monkeypatch.chdir(tmp_path)
    snap_dir = Path("cloud_context")
    snap_dir.mkdir(exist_ok=True)
    snap_file = snap_dir / "agents_snapshot_w14_1"
    snap_file.write_text("WAVE1 roles: A1 lead, A2 follow, A5 corpus, A8-С признак\n", encoding="utf-8")

    c = _coordinator()
    snap = c.snapshot_w14_1(str(snap_file))
    roles = c.reconcile_roles(snap, "WAVE1")
    assert roles.reconciled is True
    assert roles.r14_marked is True
    assert roles.section6_note is True


def test_a1_a2_first_in_step15_when_unreached(tmp_path, monkeypatch):
    """If A1 or A2 was not reached, they are ordered first in step 15."""
    monkeypatch.chdir(tmp_path)
    c = _coordinator()
    order = c.step15_order(reached={"A5", "A8-С"})
    assert order[0] == "A1"
    assert order[1] == "A2"
    assert "A5" in order[2:]


def test_e48_final_measurement_recorded(tmp_path, monkeypatch):
    """E48 records the post-change value and CRITIC_R is confirmed with r5/R.md, r6/R.md evidence."""
    monkeypatch.chdir(tmp_path)
    evidence_dir = Path("evidence")
    evidence_dir.mkdir(exist_ok=True)
    (evidence_dir / "r5").mkdir(exist_ok=True)
    (evidence_dir / "r6").mkdir(exist_ok=True)
    (evidence_dir / "r5" / "R.md").write_text("CRITIC_R confirmed: final state matches the reconciled roles.\n", encoding="utf-8")
    (evidence_dir / "r6" / "R.md").write_text("CRITIC_R confirmed: E48 baseline recorded after the change.\n", encoding="utf-8")

    c = _coordinator()
    e48 = c.measure_e48("final reconciled state text")
    assert e48.baseline_recorded is True
    assert e48.value == 1
    assert c.critic_r_confirmed(str(evidence_dir)) is True
