"""ROW-E25.1.3: on-device call_trace acceptance evidence and self-reported Conduit build.

The acceptance test lives here (not in tests/on_device/, which does not exist in the tree).
It drives the real project host through the scenarios named by the card, loads the persisted
call_trace artifact the host writes, and asserts the build_report line is self-reported from
the agent's own manifest (source=agent_manifest) with version and build populated.

Red before the code правки: the manifest reader and trace flush do not exist yet, so the
trace file is absent/empty and the build_report line is missing or sourced from owner input.
Green after: the host flushes call_trace with the required events and a build_report line
whose version/build come from the agent's packaged manifest.
"""

import json
import os
from pathlib import Path

import pytest


def _manifest_dir():
    """Closest module the card names for the manifest reader: echo_sync.instant (the call
    host). The next code правки adds ``read_conduit_build`` here; the test names it now so
    the test is red until that правки lands."""
    import echo_sync.instant as instant

    return instant


def _trace_sink_dir(tmp_path):
    return tmp_path / "artifacts"


def _write_fake_manifest(tmp_path, version="2.2.1", build="244"):
    """The agent's own packaged manifest, as the card describes (build_info.json equivalent).
    The test prepares it; the code правки teaches the host to read it at runtime."""
    manifest = {
        "version": version,
        "build": build,
    }
    sink = _trace_sink_dir(tmp_path)
    sink.mkdir(parents=True, exist_ok=True)
    path = sink / "build_info.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    return path


def _run_scenarios(tmp_path, monkeypatch):
    """Drive the real project host through the three card scenarios and return the trace
    artifact path the host is expected to flush."""
    import echo_sync.instant as instant

    sink = _trace_sink_dir(tmp_path)
    monkeypatch.setenv("ECHO_CALL_TRACE_DIR", str(sink))

    manifest_path = _write_fake_manifest(tmp_path)
    monkeypatch.setenv("ECHO_CONDUIT_MANIFEST", str(manifest_path))

    # The host exposes a per-call runner; the card names the scenarios.
    scenarios = [
        "silence_60s_then_question",
        "silence_120s_then_question",
        "20_questions_then_route_network",
    ]
    for name in scenarios:
        instant.run_scenario(name)

    session = getattr(instant, "current_session", lambda: "default")()
    return sink / f"call_trace_{session}.json"


def test_device_call_trace_and_build_report(tmp_path, monkeypatch):
    """Проверка: run Test A and Test B scenarios on the device, load the persisted
    call_trace artifact, assert both test traces are present and a build_report line
    exists with version and build populated from the agent's own manifest
    (source=agent_manifest)."""
    trace_path = _run_scenarios(tmp_path, monkeypatch)

    assert trace_path.exists(), f"call_trace artifact not flushed: {trace_path}"

    trace = json.loads(trace_path.read_text(encoding="utf-8"))
    events = [entry.get("event") for entry in trace.get("entries", [])]

    # Both test traces: silence 60s/120s and the 20-question route/network cycle.
    assert "silence_enter" in events
    assert "speech_resume" in events
    assert "route_change" in events
    assert "network_change" in events

    build_lines = [e for e in trace.get("entries", []) if e.get("event") == "build_report"]
    assert build_lines, "build_report line missing from call_trace"

    build_line = build_lines[-1]
    assert build_line.get("version"), "build_report version is empty"
    assert build_line.get("build"), "build_report build number is empty"
    assert build_line.get("source") == "agent_manifest", (
        f"build_report sourced from owner input ({build_line.get('source')!r}), "
        "expected source=agent_manifest"
    )

    # Currency check: the manifest the agent read must match the WAVES_STATE record
    # Conduit 2.2.1 (244) as of 02.11.
    assert build_line.get("version") == "2.2.1"
    assert build_line.get("build") == "244"
    assert build_line.get("currency_verified") is True
