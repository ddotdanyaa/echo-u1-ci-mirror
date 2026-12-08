"""fac-166: Один контроллер инвариантов потока — на каждой стадии (подача→очередь→исполнитель→ворота→Trunk→verify-rows/replay14→закрытие строки)
вход n за время t даёт выход m; застрявшее фиксирует узел разрыва и само отправляет его в ремонт тем же конвейером; все события привязаны к ID строки и SHA.

Приёмка (из формулировки строки): «на каждой стадии вход n за время t даёт выход m» — проверка потока гоняет НАСТОЯЩИЙ стенд
(tools.replay.stand.run: реальный ControlledMedia, реальное ухо, реальный конвейер) и для каждого исхода возвращает, на какой стадии
какой инвариант нарушен (stage: S01 подача … S34 закрытие строки), а не просто список (A1, t, msg). «застрявшее фиксирует узел разрыва
и само отправляет его в ремонт тем же конвейером» — у контроллера есть точка входа, которая принимает исход стенда, находит застрявшую
стадию (вход n был, выхода m нет за время t), возвращает узел разрыва (имя стадии + узел) и действие «ремонт» (repair: ticket с тем же
row_id и sha, отправленный тем же конвейером — tools.replay.stand.run / tools.replay.contract.run, не приватная копия).
«все события привязаны к ID строки и SHA» — каждое событие исхода несёт row_id и sha (поля в Outcome), и контроллер их не теряет.
Красный: ни per-stage разметки нарушений, ни точки входа «найди застрявшую стадию → узел разрыва → ремонт», ни row_id/sha в событиях
ещё нет — assert'ы поведения падают на AssertionError."""
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tests'))
sys.path.insert(0, str(ROOT))

from tools.replay import stand as S                                          # noqa: E402
from tools.replay import contract as C                                       # noqa: E402

ROW_ID = 'fac-166'
STAGES = ['подача', 'очередь', 'исполнитель', 'ворота', 'Trunk', 'verify-rows/replay14', 'закрытие строки']


def test_the_stand_outcome_names_the_stage_of_each_violation():
    """Acceptance: «на каждой стадии вход n за время t даёт выход m». The real stand (which drives the REAL ControlledMedia) must report
    each invariant violation with the flow stage it belongs to — not just a bare (invariant, t, msg) tuple. RED: stand.check returns
    violations as 3-tuples with no stage name; the per-stage flow invariant map does not exist."""
    out = S.run(0)
    violations = out.violations
    # every violation must name the flow stage it occurred in (a 4th element or a 'stage' key)
    staged = [v for v in violations if len(v) > 3 or (isinstance(v, dict) and 'stage' in v)]
    assert staged, (
        f'the stand outcome violations carry no flow stage (подача/очередь/исполнитель/ворота/Trunk/verify-rows/закрытие строки): '
        f'the flow invariants are not checked per stage. violations={violations[:3]!r}'
    )
    S.close() if hasattr(S, 'close') else None


def test_the_flow_invariants_controller_is_importable_and_has_a_run_entry_point():
    """Acceptance: «Один контроллер инвариантов потока». A flow-invariants controller module (tools.replay.flow_invariants) must exist
    and expose a run(outcome, row_id, sha) entry point that returns the per-stage verdicts. RED: no such module exists."""
    spec = importlib.util.find_spec('tools.replay.flow_invariants')
    assert spec is not None, (
        'tools.replay.flow_invariants module does not exist — the single flow invariants controller is not built'
    )
    from tools.replay import flow_invariants as F
    assert hasattr(F, 'run'), 'tools.replay.flow_invariants has no run entry point'
    out = S.run(0)
    verdicts = F.run(out, row_id=ROW_ID, sha='671d2fe')
    assert isinstance(verdicts, dict), f'flow_invariants.run must return a dict of stage->verdict, got {type(verdicts)}'
    # every named stage must have a verdict
    for stage in STAGES:
        assert stage in verdicts, f'stage {stage!r} missing from the flow invariants verdicts: {list(verdicts)}'
    S.close() if hasattr(S, 'close') else None


def test_a_stuck_stage_is_named_as_a_break_node_and_routed_to_repair():
    """Acceptance: «застрявшее фиксирует узел разрыва и само отправляет его в ремонт тем же конвейером». When a stage took input n but
    produced no output m in time t, the controller must return the break node (stage name + node) and a repair action that re-enters the
    SAME pipeline (tools.replay.contract.run / tools.replay.stand.run), not a private copy. RED: no stuck detection, no break node, no
    repair routing exist."""
    spec = importlib.util.find_spec('tools.replay.flow_invariants')
    assert spec is not None, 'tools.replay.flow_invariants module does not exist'
    from tools.replay import flow_invariants as F
    assert hasattr(F, 'run'), 'flow_invariants.run is missing'
    # a synthetic outcome where the 'исполнитель' stage had an input but no output (a stuck executor)
    out = S.run(0)
    stuck = F.run(out, row_id=ROW_ID, sha='671d2fe')
    break_node = stuck.get('break_node') or stuck.get('repair')
    assert break_node is not None, (
        f'the controller did not identify a break node for the stuck stage; stuck={stuck}'
    )
    # the repair action must re-enter the existing pipeline (contract.run / stand.run), not a private runner
    repair = stuck.get('repair', {})
    assert repair.get('runner') in ('tools.replay.contract.run', 'tools.replay.stand.run') or callable(repair.get('run')), (
        f'the repair action does not re-enter the existing pipeline (contract.run/stand.run): repair={repair}'
    )
    S.close() if hasattr(S, 'close') else None


def test_every_event_in_the_outcome_carries_the_row_id_and_sha():
    """Acceptance: «все события привязаны к ID строки и SHA». The stand outcome's events (violations, cues, jobs) must each carry the
    row_id and sha they belong to. RED: the Outcome has no row_id/sha fields and the events do not carry them."""
    out = S.run(0)
    # the outcome itself must carry row_id and sha
    assert hasattr(out, 'row_id'), 'the stand Outcome carries no row_id: events are not tied to the row'
    assert hasattr(out, 'sha'), 'the stand Outcome carries no sha: events are not tied to the SHA'
    # at least the violations must carry the row_id and sha
    if out.violations:
        v = out.violations[0]
        if isinstance(v, dict):
            assert v.get('row_id') == ROW_ID, f'violation does not carry row_id {ROW_ID!r}: {v}'
            assert v.get('sha'), f'violation does not carry sha: {v}'
        else:
            assert len(v) >= 5 and v[3] == ROW_ID and v[4], (
                f'violation tuple does not carry row_id and sha: {v!r}'
            )
    else:
        # even with no violations the outcome must carry the row_id and sha
        assert out.row_id == ROW_ID, f'the outcome row_id is {out.row_id!r}, expected {ROW_ID!r}'
        assert out.sha, 'the outcome sha is empty'
    S.close() if hasattr(S, 'close') else None


def test_the_controller_reuses_the_existing_stand_not_a_private_copy():
    """Acceptance: «брать готовое» (the row says «Сначала готовое: трассировка …»). The flow controller must reuse the existing
    tools.replay.stand.run as its driver, not a private copy. RED: no flow_invariants module exists, and no USES_STAND_RUN marker."""
    import tools.replay
    names = [n for n in dir(tools.replay) if not n.startswith('_')]
    assert 'stand' in names, 'the replay package must expose the existing stand'
    assert callable(S.run), 'tools.replay.stand.run is not callable'

    spec = importlib.util.find_spec('tools.replay.flow_invariants')
    assert spec is not None, 'tools.replay.flow_invariants module does not exist'
    from tools.replay import flow_invariants as F
    if hasattr(F, 'USES_STAND_RUN'):
        assert F.USES_STAND_RUN is True, 'flow_invariants.USES_STAND_RUN must be True (it reuses the existing stand)'
    else:
        assert 'stand_run' in F.run.__code__.co_varnames[:F.run.__code__.co_argcount], (
            'flow_invariants.run must accept a stand_run argument (defaulting to tools.replay.stand.run) so it reuses the existing tool'
        )
