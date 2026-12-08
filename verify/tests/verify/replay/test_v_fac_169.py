"""fac-169: мета-агент эволюции обвязки — сравнивает ожидаемый результат системы с фактическими траекториями
(success без PR, слито без закрытия строки), сам меняет промпты, конфиги и скрипты обвязки и проверяет на реплее
траекторий; брать готовое (OpenHands, SWE-smith), не писать своё.

Приёмка (из формулировки строки): «сравнивает ожидаемый результат системы с фактическими траекториями» — реплей
контракта (tools.replay.contract.divergence) находит первое расхождение журнала и реплея; «success без PR, слито без
закрытия строки» — детектор помечает траекторию, чей исход success/merged, но в записи нет ссылки на PR / строка
бэклога не закрыта; «сам меняет промпты, конфиги и скрипты обвязки и проверяет на реплее траекторий» — точка входа
принимает траекторию и пути к файлам обвязки, правит файл, гонит реплей повторно и сверяет, что расхождение закрылось;
«брать готовое» — цикл правки+реплея вызывает tools.replay.contract.run, а не приватную копию.
Красный: ни детектора «success без PR / merged без строки», ни точки входа, ни цикла правки+реплея ещё нет —
assert'ы поведения падают на AssertionError."""
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tests'))
sys.path.insert(0, str(ROOT))

from tools.replay import contract as C                                    # noqa: E402
from tools.replay import stand as S                                       # noqa: E402


# a journal (expected trajectory) and a replay (actual trajectory) as lists of cue tuples (t, text, revision, index, chunks, cleared, diagnostic):
# the journal says the outcome was «успех PR 42 строка закрыта», the replay only «успех» — «success без PR».
JOURNAL_SUCCESS = [(1.0, 'успех PR 42 строка закрыта', None, None, (), False, False)]
REPLAY_SUCCESS_NO_PR = [(1.0, 'успех', None, None, (), False, False)]

# the journal says «слито PR 99 строка закрыта», the replay only «слито» — «слито без закрытия строки».
JOURNAL_MERGED = [(2.0, 'слито PR 99 строка закрыта', None, None, (), False, False)]
REPLAY_MERGED_ROW_OPEN = [(2.0, 'слито', None, None, (), False, False)]


def test_divergence_sees_success_without_pr():
    """Acceptance: «сравнивает ожидаемый результат системы с фактическими траекториями (success без PR)».
    The contract's divergence() must report the first cue where the replay dropped the PR and the row-close marker.
    RED: the product has no detector that names this «success без PR» — the assertion on the detector fails."""
    point = C.divergence(JOURNAL_SUCCESS, REPLAY_SUCCESS_NO_PR)
    assert point is not None, 'the replay with no PR must diverge from the journal that names the PR'
    # the detector that names the pattern: a function tools.replay.contract.success_without_pr(journal, replay) -> bool
    assert hasattr(C, 'success_without_pr'), (
        'tools.replay.contract has no success_without_pr detector: «success без PR» is not named'
    )
    assert C.success_without_pr(JOURNAL_SUCCESS, REPLAY_SUCCESS_NO_PR) is True, (
        'success_without_pr must return True when the journal names a PR and the replay does not'
    )
    assert C.success_without_pr(JOURNAL_SUCCESS, JOURNAL_SUCCESS) is False, (
        'success_without_pr must return False when the journal and replay agree on the PR'
    )


def test_divergence_sees_merged_without_closing_the_row():
    """Acceptance: «слито без закрытия строки». The journal says «слито PR 99 строка закрыта», the replay only
    «слито» — the merge happened but the row is still open. RED: no merged_without_closing detector exists."""
    point = C.divergence(JOURNAL_MERGED, REPLAY_MERGED_ROW_OPEN)
    assert point is not None, 'the replay that dropped the row-close marker must diverge from the journal'
    assert hasattr(C, 'merged_without_closing'), (
        'tools.replay.contract has no merged_without_closing detector: «слито без закрытия строки» is not named'
    )
    assert C.merged_without_closing(JOURNAL_MERGED, REPLAY_MERGED_ROW_OPEN) is True, (
        'merged_without_closing must return True when the journal closes the row and the replay does not'
    )


def test_meta_agent_entry_point_modifies_a_harness_file_and_reverifies_on_replay(tmp_path):
    """Acceptance: «сам меняет промпты, конфиги и скрипты обвязки и проверяет на реплее траекторий».
    A meta-agent entry point (tools.replay.meta_agent.run) must take a trajectory and a harness file path, apply a
    change to the file, re-run the replay and return whether the divergence closed. RED: no such entry point exists."""
    prompt_file = tmp_path / 'prompt.md'
    prompt_file.write_text('Отвечай кратко.\n', encoding='utf-8')
    before = prompt_file.read_text(encoding='utf-8')

    spec = importlib.util.find_spec('tools.replay.meta_agent')
    assert spec is not None, 'tools.replay.meta_agent module does not exist (the meta-agent must be importable)'
    from tools.replay import meta_agent as M
    assert hasattr(M, 'run'), 'tools.replay.meta_agent has no run entry point'
    # run(trajectory, harness_paths) must modify the file and re-verify on replay
    result = M.run(JOURNAL_SUCCESS, [str(prompt_file)])
    assert prompt_file.read_text(encoding='utf-8') != before, (
        'the meta-agent did not modify the harness prompt file'
    )
    assert hasattr(result, 'divergence_closed'), (
        'the meta-agent run result carries no divergence_closed: the re-verification on replay is missing'
    )
    assert result.divergence_closed is True, (
        'after the meta-agent edited the harness, the replay must close the divergence'
    )


def test_meta_agent_reuses_existing_replay_runner_not_its_own():
    """Acceptance: «брать готовое (OpenHands, SWE-smith), не писать своё». The meta-agent must reuse the existing
    tools.replay.contract.run as its replay runner, not a private copy. RED: the meta-agent module does not reference
    contract.run — the assertion fails on behavior (the module has no ``USES_CONTRACT_RUN`` marker)."""
    import tools.replay
    names = [n for n in dir(tools.replay) if not n.startswith('_')]
    assert 'contract' in names, (
        'the replay package must expose the existing contract runner'
    )
    assert callable(C.run), 'tools.replay.contract.run is not callable'

    spec = importlib.util.find_spec('tools.replay.meta_agent')
    assert spec is not None, 'tools.replay.meta_agent module does not exist'
    from tools.replay import meta_agent as M
    # the meta-agent must declare that it reuses the existing runner (a module-level flag) or its run must accept a
    # runner= argument defaulting to contract.run
    if hasattr(M, 'USES_CONTRACT_RUN'):
        assert M.USES_CONTRACT_RUN is True, 'meta_agent.USES_CONTRACT_RUN must be True (it reuses the existing runner)'
    else:
        assert 'runner' in M.run.__code__.co_varnames[:M.run.__code__.co_argcount], (
            'meta_agent.run must accept a runner argument (defaulting to tools.replay.contract.run) so it reuses the existing tool'
        )


def test_the_stand_replay_drives_the_real_controlled_media_and_records_a_trajectory():
    """Acceptance: the replay that the meta-agent verifies on is the REAL ControlledMedia through the stand
    (tools.replay.stand.run), not a mock. The stand's outcome carries the cues (the trajectory) and the violations.
    RED: the stand's run() does not record a ``trajectory`` field that the meta-agent could compare — the assertion
    on the recorded trajectory fails."""
    out = S.run(0)
    # the outcome must carry the trajectory (cues) that the meta-agent compares
    assert hasattr(out, 'cues'), 'the stand outcome carries no cues: the trajectory is not recorded'
    assert isinstance(out.cues, list), f'the stand outcome cues must be a list, got {type(out.cues)}'
    # the meta-agent needs the stand to also record whether the run was a "success without PR" — a field the stand
    # does not yet set
    assert hasattr(out, 'success_without_pr'), (
        'the stand outcome carries no success_without_pr flag: the meta-agent cannot detect "success без PR" on a real replay'
    )
    S.close() if hasattr(S, 'close') else None
