"""U03-05: agent schema (1-6-6 / 2-3-2) chosen for the call must reach the controller settings (echo_sync/settings.py) and be recorded by the generation telemetry (echo_sync/generation_telemetry.py)."""
from echo_sync.settings import controller_settings, resolve
from echo_sync.generation_telemetry import GenerationTelemetryCollector


def test_v_U03_05_agent_schema_reaches_controller():
    """A profile that names an agent_schema must keep it in the controller settings rather than dropping it."""
    profile = resolve({'agent_schema': '1-6-6'})
    cs = controller_settings(profile)
    assert cs.get('agent_schema') == '1-6-6', (
        'agent_schema must be kept in the controller settings, not dropped: ' + repr(cs.get('agent_schema'))
    )


def test_v_U03_05_agent_schema_recorded_in_telemetry():
    """When the telemetry row carries agent_schema, the collector must keep it in the written fields."""
    import tempfile
    from pathlib import Path
    tmp = Path(tempfile.mkdtemp()) / 'tel.jsonl'
    c = GenerationTelemetryCollector(str(tmp))
    c.write({'trace_id': 't1', 'outcome': 'ok', 'agent_schema': '2-3-2'})
    text = tmp.read_text()
    assert 'agent_schema' in text, 'generation telemetry must record agent_schema: ' + text
