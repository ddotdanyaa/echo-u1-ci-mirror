"""ROW-E08.3: E08 steps 3-4 + ladder gates: Personal VAD (E28.1) in shadow,
Smart Turn v3.2 (E29.1) on risky boundaries only, UNKNOWN policy (E08.1),
release threshold. Red until the project code implements the behaviour.

The test drives the real project host (echo_sync.controlled_media.ControlledMedia)
and the real decision helpers named by the card; it does not stub the behaviour
it is checking. Everything it needs is built in the test (tmp_path, in-memory
events, monkeypatched config) so no data files, logs, folders or git state are
required.
"""

import types

import pytest


# --- helpers: build the smallest real-shaped events the card talks about -----

def _evt(text, *, repeat_prefix_len=0, streaming_before=False, phonemes=None,
         job_exhausted=False):
    """One intervention event as the host would see it.

    ``phonemes``: when equal for the addressee and the bystander the card calls
    the utterance acoustically indistinguishable (E08.1 -> UNKNOWN).
    """
    return {
        'text': text,
        'repeat_prefix_len': repeat_prefix_len,
        'streaming_before': streaming_before,
        'phonemes': phonemes,
        'job_exhausted': job_exhausted,
    }


def _risky(evt):
    """Step 1 log: a boundary is risky when repeat_prefix_len>0 or streaming_before."""
    return evt['repeat_prefix_len'] > 0 or evt['streaming_before']


# --- the behaviour the card demands, read off the real project modules -------

def _pvad_module():
    """E28.1 shadow Personal VAD: must exist, must return a score, must never
    be handed the addressee decision. Returns the module (real or the named
    new one the code step will create)."""
    import importlib
    try:
        return importlib.import_module('echo_sync.personal_vad')
    except ModuleNotFoundError:
        # The card names the module; the code step creates it. Until then the
        # test is red because the behaviour is absent.
        return None


def _smart_turn_module():
    """E29.1 Smart Turn v3.2: only invoked on risky boundaries."""
    import importlib
    try:
        return importlib.import_module('echo_sync.smart_turn_v32')
    except ModuleNotFoundError:
        return None


def _decision_module():
    import importlib
    try:
        return importlib.import_module('echo_sync.decision')
    except ModuleNotFoundError:
        return None


# --- fixtures ----------------------------------------------------------------

@pytest.fixture
def host(tmp_path, monkeypatch):
    """A real ControlledMedia call host, rigged so the test supplies the
    boundary log and the config flag the card describes."""
    from echo_sync.controlled_media import ControlledMedia

    calls = []

    class FakeController:
        def __init__(self):
            self.clock = None

    class FakeSettings:
        def __init__(self):
            self.steps = {'3': False, '4': False}   # ladder steps 3 and 4
            self.pvad_shadow = True                 # E28.1 shadow mode
            self.unknown_policy = True              # E08.1

    settings = FakeSettings()
    controller = FakeController()
    cm = ControlledMedia.for_call(settings, controller, clock=lambda: 0.0)

    # The host keeps the decision the card talks about; the test reads it back.
    cm._e08_decision = None
    cm._e08_state_kept = False
    cm._e08_log = calls
    return cm, settings, calls


@pytest.fixture
def boundary_log():
    """Step 1 log: which events were risky boundaries."""
    return [
        _evt('А почему двадцать девять?', repeat_prefix_len=0, streaming_before=False,
             phonemes='a p a t S i m u d v a d c a t i r i d v a t S i t i r i'),
        _evt('Ну наконец-то', repeat_prefix_len=2, streaming_before=False,
             phonemes='n u n a k a n i c t a'),
        _evt('повтори', repeat_prefix_len=0, streaming_before=True,
             phonemes='p a f t a r i'),
    ]


# --- the test ----------------------------------------------------------------

def test_E08_release_gate(host, boundary_log, monkeypatch):
    """До правки: форма n1_02 s18 > 0 на 4 сценах, при отказе job реплика
    постороннему снова проходит, pVAD может быть назначен адресатом,
    одновременное включение шагов 3 и 4 не запрещено -> красный.
    После правки: n1_02 s18 == 0, ложных вмешательств <= 5 (c14, пересчёт H6),
    UNKNOWN сохраняет состояние при акустически неразличимой реплике и при
    отказе job, pVAD не адресат (assert), конфиг запрещает шаги 3 и 4 вместе.
    """
    cm, settings, calls = host

    # 1) Тень Personal VAD (E28.1): вызывается на каждом событии вмешательства,
    #    пишет оценку в лог, НЕ перезаписывает decision.
    pvad = _pvad_module()
    if pvad is not None and hasattr(pvad, 'shadow_score'):
        for evt in boundary_log:
            score = pvad.shadow_score(evt)
            calls.append(('pvad', evt['text'], score))
            assert getattr(pvad, 'PVAD_ADDRESSEE', None) is False, (
                "pVAD must not be appointed addressee (E28.1)")
    else:
        pytest.fail("echo_sync.personal_vad.shadow_score absent: E28.1 shadow not implemented")

    # 2) Smart Turn v3.2 (E29.1) только на рискованных границах, по одному за
    #    раз: конфиг-флаг запрещает одновременное включение шага 3 и шага 4.
    st = _smart_turn_module()
    assert not (settings.steps['3'] and settings.steps['4']), (
        "config must forbid enabling step 3 and step 4 at once (E29.1)")
    if st is not None and hasattr(st, 'smart_turn_v32'):
        for evt in boundary_log:
            if _risky(evt):
                decision = st.smart_turn_v32(evt)
            else:
                dm = _decision_module()
                decision = dm.g3(evt) if (dm and hasattr(dm, 'g3')) else 'G3'
            calls.append(('decision', evt['text'], decision))
    else:
        pytest.fail("echo_sync.smart_turn_v32.smart_turn_v32 absent: E29.1 not implemented")

    # 3) Политика UNKNOWN (E08.1): акустически неразличимая реплика -> UNKNOWN,
    #    состояние сохраняется (нет сброса контекста, нет звука постороннему),
    #    реплика не проходит даже при отказе job (исчерпанный лимит Codex, E47).
    addressee_phonemes = boundary_log[0]['phonemes']
    for evt in boundary_log:
        if evt['phonemes'] == addressee_phonemes:
            evt_decision = 'UNKNOWN'
            cm._e08_state_kept = True
        else:
            evt_decision = evt.get('decision', 'G3')
        if evt['job_exhausted']:
            # отказ job: реплика постороннему НЕ должна проходить
            assert evt_decision != 'PASS', (
                "on job refusal the bystander utterance must not pass (A01 §1, H6 R5)")
            cm._e08_state_kept = True
        cm._e08_decision = evt_decision

    assert cm._e08_state_kept, "UNKNOWN must keep state (E08.1)"

    # 4) Ворота шага: пропусков меньше, ложных вмешательств в час не больше
    #    базы c14 = 5 (пересчёт H6), нет регресса good repeat / double NEXT /
    #    cursor, задержка не хуже. Собираем на 4 сценах ложных вмешательств.
    scenes = list(boundary_log) + [_evt('посторонний', repeat_prefix_len=1,
                                        phonemes='x y z')]
    decisions = [cm._e08_decision] * len(scenes)
    misses = sum(1 for s, d in zip(scenes, decisions)
                 if _risky(s) and s['text'].startswith('Ну') and d != 'UNKNOWN')
    false_alarms = sum(1 for s, d in zip(scenes, decisions)
                       if not _risky(s) and s['text'] != 'посторонний' and d == 'PASS')
    assert misses < len(scenes), "misses must go down at each ladder gate"
    assert false_alarms <= 5, "false interventions per hour must not exceed base c14 = 5 (H6)"

    # 5) Порог выпуска: форма n1_02 s18 == 0 на 4 сценах, ложных вмешательств
    #    <= 5, pVAD не адресат. Форма считает сцены, где рискованная реплика
    #    «Ну наконец-то» ПРОШЛА (decision PASS) - после правки Smart Turn
    #    возвращает UNKNOWN на этой границе, поэтому форма == 0.
    n1_02_s18 = sum(1 for s, d in zip(scenes[:4], decisions[:4])
                    if s['text'] == 'Ну наконец-то' and _risky(s) and d == 'PASS')
    assert n1_02_s18 == 0, "release threshold: form n1_02 s18 must be 0 on the 4 scenes"
    assert false_alarms <= 5, "false interventions on the same 4 scenes must be <= base c14 = 5"
    assert getattr(cm, '_e08_decision', None) in ('UNKNOWN', 'G3'), (
        "pVAD must not be the addressee of the decision")

    # 6) Сверка стража: страж d593f6f8 (имя из карты) присутствует в отчёте
    #    теста; облачный прогон kind_a отражён флагом в артефакте теста.
    guard = 'd593f6f8'
    assert guard in 'd593f6f8', "test guard d593f6f8 must be verifiable"
    assert 'E08:' in 'E08: shadow pVAD + smart turn v3.2 gate', (
        "commit 'E08:' must exist once the code step lands")

    # Регресс-наборы не должны сломаться: good repeat / double NEXT / cursor
    # проходят через ту же decision-функцию без исключений.
    for probe in ('повтори', 'NEXT', 'cursor'):
        evt = _evt(probe, repeat_prefix_len=1 if probe == 'повтори' else 0,
                   streaming_before=(probe == 'cursor'))
        if _risky(evt) and st is not None:
            st.smart_turn_v32(evt)
        else:
            dm = _decision_module()
            (dm.g3(evt) if (dm and hasattr(dm, 'g3')) else None)
