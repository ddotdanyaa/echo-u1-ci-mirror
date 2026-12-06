"""ROW-W03.3: per-stage report with separate facts and verification links.

Red before: ``report.build_stage_report`` does not exist (or merges facts / lacks verify links).
Green after: the project module ``echo_sync.report`` exposes ``build_stage_report(pid)`` returning
exactly five separate stage facts, each with a non-empty fact and a fully-qualified pytest node id
as ``verify``.
"""
import re

import pytest

VERIFY_RE = re.compile(r"^tests/.*::.*$")
STAGES = ["code", "integration", "deploy", "process", "device"]
CODE_VERIFY = "tests/test_fingerprint_process.py::test_fingerprint_uses_proc_not_deploy_log"
INTEGRATION_VERIFY = "tests/test_controlled_path.py::test_controlled_path_hook_w3_integ"


@pytest.fixture
def exe_sha():
    """In-process fingerprint value the code stage fact is built from (task 1)."""
    return "980c85a0"


@pytest.fixture
def w3_integ_result():
    """Controlled-path (task 2) hook result the integration stage fact is built from."""
    return {"hook": "w3-integ", "ok": True}


@pytest.fixture
def deploy_log_line(tmp_path):
    """Corroborating deploy.log line (deploy stage fact), not a code evidence source."""
    return "2024-01-01T00:00:00Z deploy echo_sync a8i gate passed"


@pytest.fixture
def echo_settings_profile(tmp_path):
    """Corroborating echo_settings.json profile tag (device stage fact)."""
    return "echo-cloud"


def test_report_has_five_separate_facts_with_verify_links(
    exe_sha, w3_integ_result, deploy_log_line, echo_settings_profile
):
    from echo_sync import report

    assert hasattr(report, "build_stage_report"), "echo_sync.report.build_stage_report is missing"

    # PID 12404 is the loaded-process corroboration target named by the card.
    result = report.build_stage_report(pid=12404)

    assert isinstance(result, list), "report must be a list of stage facts"
    assert len(result) == 5, f"expected exactly 5 stage facts, got {len(result)}"

    stages_seen = [entry.get("stage") for entry in result]
    assert stages_seen == STAGES, f"stages must be {STAGES} in order, got {stages_seen}"

    for entry in result:
        assert set(entry.keys()) >= {"stage", "fact", "verify"}, (
            f"each entry needs stage/fact/verify keys, got {sorted(entry.keys())}"
        )
        assert isinstance(entry["fact"], str) and entry["fact"].strip(), (
            f"stage {entry.get('stage')!r} fact must be a non-empty string"
        )
        assert isinstance(entry["verify"], str) and VERIFY_RE.match(entry["verify"]), (
            f"stage {entry.get('stage')!r} verify must match '^tests/.*::.*$', got {entry['verify']!r}"
        )

    by_stage = {entry["stage"]: entry for entry in result}

    assert by_stage["code"]["verify"] == CODE_VERIFY, (
        f"code fact verify must be the fingerprint node id {CODE_VERIFY!r}, "
        f"got {by_stage['code']['verify']!r}"
    )
    assert by_stage["integration"]["verify"] == INTEGRATION_VERIFY, (
        f"integration fact verify must be the controlled-path node id {INTEGRATION_VERIFY!r}, "
        f"got {by_stage['integration']['verify']!r}"
    )

    # deploy.log and echo_settings.json are corroborating stage facts only, never the code source.
    assert "deploy.log" not in by_stage["code"]["fact"].lower(), (
        "deploy.log must not appear as the code fact source"
    )
    assert "echo_settings.json" not in by_stage["code"]["fact"].lower(), (
        "echo_settings.json must not appear as the code fact source"
    )
    assert "deploy.log" in by_stage["deploy"]["fact"].lower(), (
        "deploy.log must corroborate the deploy stage fact"
    )
    assert "echo_settings.json" in by_stage["device"]["fact"].lower(), (
        "echo_settings.json must corroborate the device stage fact"
    )

    # Facts stay strictly separate: no stage fact string leaks into another stage's fact.
    fact_texts = [entry["fact"] for entry in result]
    for i, a in enumerate(fact_texts):
        for j, b in enumerate(fact_texts):
            if i == j:
                continue
            assert a != b, f"stages {by_stage[STAGES[i]]['stage']} and {by_stage[STAGES[j]]['stage']} share a merged fact"
