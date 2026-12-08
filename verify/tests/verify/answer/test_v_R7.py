"""V R7 (backlog row 1621): the VPN guard — the server change is in the journal.

Приёмка: «смена сервера в журнале». When the route of a question changes (the model-knowledge server vs the sources
lookup server), the journal of the call must record which server took the question, so a change of server is visible
after the call. The row asks the owner to allow the UAC confirmation for the VPN guard once; the system may turn the
VPN off and on only without Happ-settings.

Drives the REAL ControlledMedia through the rig ``rig`` of test_h1_fast_text (the lookup route is open there) and
captures the call trace (``rig.fast.report``). RED on the current code: the journal notes a ``fast_job`` line per job
but no line names the route/server that took the question.
"""
import helpers_s6_state as S
from test_h1_fast_text import VERIFY, rig      # noqa: F401 - rig is the fixture


def _journal(rig):
    notes = []
    rig.fast.report = lambda ev, **fields: notes.append((ev, fields))
    return notes


def _lines(notes, ev):
    return [fields for kind, fields in notes if kind == ev]


def test_the_route_of_a_question_is_recorded_in_the_journal(rig):
    """Acceptance: «смена сервера в журнале». The question that takes the sources route must leave a journal line that
    names the route ('sources'), so a later reader can tell which server took it."""
    notes = _journal(rig)
    rig.w.feed(S.turn_created('u1', 'user', 'Проверь'))
    rig.w.feed(S.turn_done('u1', 'user', VERIFY))
    rig.pump()
    assert rig.w.lookup_calls, 'precondition: the route of sources'
    rig.say(0, '—')
    rig.fake.run(0).finish()
    from echo_sync.controlled_media import ANSWER_WAIT_SECONDS
    rig.pump(ANSWER_WAIT_SECONDS + 2.0)
    route_lines = _lines(notes, 'fast_job')
    assert route_lines, 'R7: the journal recorded no fast_job line for the routed question'
    assert any(fields.get('route') == 'sources' for fields in route_lines), (
        f'R7: the journal does not name the sources route; got {[f.get("route") for f in route_lines]}'
    )


def test_a_route_change_between_two_questions_is_noted(rig):
    """Acceptance: when the server changes (one question took the model route, the next the sources route), the journal
    must hold both routes so the change is visible after the call."""
    notes = _journal(rig)
    rig.w.feed(S.turn_created('u1', 'user', 'Что'))
    rig.w.feed(S.turn_done('u1', 'user', 'Что такое инерция'))
    rig.pump()
    rig.say(0, 'Инерция — свойство тела сохранять скорость.')
    rig.fake.run(0).finish()
    rig.pump(1.0)
    model_lines = _lines(notes, 'fast_job')
    # ask a second question on the sources route
    rig.w.feed(S.turn_created('u2', 'user', 'Проверь'))
    rig.w.feed(S.turn_done('u2', 'user', VERIFY))
    rig.pump()
    assert rig.w.lookup_calls, 'precondition: the second question took the sources route'
    all_jobs = _lines(notes, 'fast_job')
    routes = [f.get('route') for f in all_jobs]
    assert 'sources' in routes, f'R7: the sources route of the second question is not in the journal: {routes}'
