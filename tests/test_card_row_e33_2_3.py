import os
from pathlib import Path
import pytest


def test_sixth_failure_has_recorded_cause_and_proof():
    """
    Checks that the node 3r / A8-C record exists and contains both a 'cause' string
    and a 'proof' (repro command + expected failing assertion) for
    test_ear_shadow::test_an_endless_utterance_is_cut_and_goes_on_as_a_new_one.
    """
    # Look for record or artifact of node 3r / A8-C analysis
    # This expects an analysis file or record present in repository or docs,
    # e.g. nodes/3r.json, docs/a8_c.json, or similar analysis output.
    candidates = [
        Path("nodes/3r.json"),
        Path("docs/node_3r.json"),
        Path(".echo/node_3r.json"),
        Path("reports/node_3r.json"),
        Path("A8_C.json"),
    ]
    
    found_record = None
    for path in candidates:
        if path.exists():
            found_record = path
            break

    if found_record is None:
        pytest.fail("Node 3r / A8-C record not found. Expected a JSON file with cause and proof.")

    import json
    data = json.loads(found_record.read_text(encoding="utf-8"))

    assert "cause" in data, "Node 3r record must contain a 'cause' string."
    assert isinstance(data["cause"], str) and len(data["cause"].strip()) > 0

    assert "proof" in data, "Node 3r record must contain a 'proof'."
    proof = data["proof"]
    if isinstance(proof, dict):
        assert "repro" in proof or "command" in proof
    else:
        assert isinstance(proof, str) and len(proof.strip()) > 0
