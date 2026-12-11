"""V R7 (backlog row 1621): the VPN guard — the server change is in the journal.

Acceptance: «смена сервера в журнале». When the VPN guard toggles the server (network or route) and the Happ-settings
forbid the change (E19.1 not green), the refusal must be recorded in the call journal (``instant.call_trace``) —
not silently dropped. The row asks the owner to allow the UAC confirmation for the VPN guard once; the system may
turn the VPN off and on only without Happ-settings.

Drives the REAL ControlledMedia through the ``call`` rig of test_h3_tempo (the real ear, the real wire on the
world's clock). RED on the current code: ``switch_network``/``switch_route`` write to ``instant.call_trace`` only
when E19.1 is green; when the Happ-settings forbid the change the refusal is not journaled.
"""
from echo_sync import instant
from answer_kit import call, TICK      # noqa: F401 - call is the fixture


def test_the_refusal_of_a_server_change_is_journaled(call):
    """Acceptance: «смена сервера в журнале» — when the Happ-settings forbid the server change (E19.1 not green),
    the refusal of the switch must be recorded in the call journal (``instant.call_trace``), not silently dropped."""
    instant.call_trace.clear()
    rig = call(tempo=None)
    rig.c.switch_network('wifi', 'cellular')
    rig.pump(TICK)
    refusals = [entry for entry in instant.call_trace if 'refus' in str(entry).lower() or 'network' in str(entry).lower()]
    assert refusals, (
        f'R7: the refusal of the network server change was not journaled; instant.call_trace: {list(instant.call_trace)!r}'
    )
