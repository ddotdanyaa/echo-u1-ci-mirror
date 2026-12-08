import pytest
from echo_sync.cm_probes import probe, PROBES

def test_skeptic_h7_probe_behavior():
    """
    Acceptance: skeptic probe (H7) check must be registered and return a concrete report.
    Currently red: the H7 skeptic report is not implemented in the product path.
    """
    # Check if the probe is registered; fail on assertion if missing
    assert "skeptic_h7_check" in PROBES, "Skeptic H7 probe must be registered in the product"
    
    result = probe("skeptic_h7_check", "H6-H7 skeptic analysis for row E33.4")
    assert result is not None, "Skeptic probe must return a report object"
    assert "H7" in str(result), "Skeptic report must explicitly mention H7 analysis"
