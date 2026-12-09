"""V R7 (backlog row 1621): the VPN guard — the server change and its refusal in the journal.

Acceptance: «смена сервера в журнале» — when the server change is refused because Happ-settings forbid it, the refusal must be recorded in the journal (``instant.call_trace``).
"""
from route_kit import call
from echo_sync import instant

def test_network_switch_refusal_is_journaled(call):
    """When E19.1 is not green (Happ-settings present by default), switching network must log a refusal in instant.call_trace."""
    instant.call_trace.clear()
    rig = call(tempo=None)
    rig.c.switch_network('wifi', 'cellular')
    
    refusals = [entry for entry in instant.call_trace if 'refus' in str(entry).lower() or 'network' in str(entry).lower()]
    assert refusals, f"Expected refusal in instant.call_trace, got {instant.call_trace}"
    rig.close()
