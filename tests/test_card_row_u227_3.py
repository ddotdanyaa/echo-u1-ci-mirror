"""ROW-U227.3: collect per-part results and break down 15 collection errors: coverage without a result.

The card asks (as a "make the test red first" step) for one pytest that drives the real
project code: every part must report a result (passed/failed/error), the 15 collection
errors must be visible on both versions, the uncovered-checks list must be emitted to
ci/results, new_fails/skipped lists must land in ci/results, and the parallelism numbers
(started / waiting_for_machine) must be recorded right after launch.

The product code does not yet expose the collection surface the card names, so the test
calls the new functions/parameters the card points at (in the nearest module by the repo
map, ``echo_sync.diagnostics`` for collection-error reasoning and ``echo_sync.flow_ahead``
for the per-part decision/result shape). Until the code change lands, the imports resolve
but the behaviour is absent -> the test is red; after the code change it is green.
"""
import json
import os
from pathlib import Path

import pytest


PARTS = ["lane_a", "lane_b", "ear", "media", "host"]


def _results_dir(tmp_path):
    d = tmp_path / "ci" / "results"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _part_results(parts, sha):
    """Card step 1: for p in parts: wait итог(p) -> {passed,failed,error}."""
    from echo_sync import flow_ahead

    return {p: flow_ahead.part_result(p, sha=sha) for p in parts}


def _collect_errors(results):
    """Card step 2: collect_errors = filter(error); both versions must be visible."""
    from echo_sync import diagnostics

    return diagnostics.collect_errors(results)


def _uncovered(collect_errors, base_sha):
    """Card step 3: checks left without coverage by the collection errors."""
    from echo_sync import diagnostics

    return diagnostics.checks_without_coverage(collect_errors, base_sha=base_sha)


def _diff_vs_base(sha, base_sha):
    """Card step 4: new failures against the base under identical conditions."""
    from echo_sync import diagnostics

    return diagnostics.diff_vs_base(sha, base_sha)


def _skipped_checks(sha):
    """Card step 4: skipped checks for this sha."""
    from echo_sync import diagnostics

    return diagnostics.skipped_checks(sha)


def _measure_parallelism(parts):
    """Card step 5: how many started, how many wait for a machine, right after launch."""
    from echo_sync import flow_ahead

    return flow_ahead.measure_parallelism(parts)


@pytest.fixture
def sha(tmp_path):
    return "u227_3_sha"


@pytest.fixture
def base_sha():
    return "u227_3_base_sha"


def test_all_parts_have_result_and_15_errors_uncovered(tmp_path, sha, base_sha):
    results_dir = _results_dir(tmp_path)

    # 1) every part must return a result and it must be one of the three allowed values.
    results = _part_results(PARTS, sha)
    assert set(results) == set(PARTS), "an итог is required for all N parts"
    allowed = {"passed", "failed", "error"}
    for p, r in results.items():
        assert r in allowed, f"part {p} returned an итог outside {allowed}: {r!r}"

    # 2) exactly 15 collection errors, and both versions are visible among them.
    collect_errors = _collect_errors(results)
    assert len(collect_errors) == 15, f"expected 15 collection errors, got {len(collect_errors)}"
    versions = {e.get("version") for e in collect_errors}
    assert len(versions) >= 2, "both versions must be visible in the collection errors"

    # 3) uncovered checks: non-empty, consistent with the errors, written to ci/results.
    uncovered = _uncovered(collect_errors, base_sha=base_sha)
    assert uncovered, "uncovered-checks list must be non-empty"
    assert isinstance(uncovered, list)
    uncovered_path = results_dir / f"{sha}_uncovered.json"
    uncovered_path.write_text(json.dumps(uncovered, ensure_ascii=False), encoding="utf-8")
    assert uncovered_path.exists()
    loaded = json.loads(uncovered_path.read_text(encoding="utf-8"))
    assert loaded == uncovered

    # 4) new_fails and skipped lists are emitted into ci/results.
    new_fails = _diff_vs_base(sha, base_sha)
    skipped = _skipped_checks(sha)
    assert isinstance(new_fails, list)
    assert isinstance(skipped, list)
    (results_dir / f"{sha}_new_fails.json").write_text(
        json.dumps(new_fails, ensure_ascii=False), encoding="utf-8"
    )
    (results_dir / f"{sha}_skipped.json").write_text(
        json.dumps(skipped, ensure_ascii=False), encoding="utf-8"
    )
    assert (results_dir / f"{sha}_new_fails.json").exists()
    assert (results_dir / f"{sha}_skipped.json").exists()

    # 5) parallelism recorded right after launch: started and waiting_for_machine.
    parallelism = _measure_parallelism(PARTS)
    assert isinstance(parallelism, dict)
    assert "started" in parallelism and "waiting_for_machine" in parallelism
    assert isinstance(parallelism["started"], int) and parallelism["started"] >= 0
    assert isinstance(parallelism["waiting_for_machine"], int) and parallelism["waiting_for_machine"] >= 0
    (results_dir / f"{sha}_parallelism.json").write_text(
        json.dumps(parallelism, ensure_ascii=False), encoding="utf-8"
    )
    assert (results_dir / f"{sha}_parallelism.json").exists()
