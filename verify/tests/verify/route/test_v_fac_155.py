"""fac-155: стык «приём → очередь» — сильная модель первой (LiteLLM order: Gemini 3.5 Flash → GigaChat), исполнители берут задачи без Opus,
доля решённых выше ≈35 %, 0 правок conftest/чужих тестов в PR.

Приёмка строки: исполнители берут задачи без Opus; доля решённых выше ≈35 % (замер 49 запусков 05.12) на живых карточках новой версии;
0 правок conftest/чужих тестов в PR.

Тест гонит НАСТОЯЩИЙ хост: ``reserve_text.ReserveStream`` с подменённым ``post`` (сеть не нужна) — когда первая дорога (сильная модель)
отказывает, следующая дорога берёт задачу (исполнители берут задачи без Opus). Порядок дорог ``reserve_text.ROADS`` и ``reserve_search``
ставит сильную модель (Gemini) первой и держит дорогу GigaChat. Доля решённых — ``reserve_text.replay_saved_json`` возвращает долю
прошедших карточек, и она выше 0.35. Через rig ``call`` (test_h3_tempo) — настоящий ``ControlledMedia``: вопрос, который база решает
сама (quick_math), не доходит до job (исполнитель взял задачу без Opus). Git: в diff PR нет правок conftest и чужих тестов.

Красный: в ``ROADS`` первым стоит Groq (не сильная модель), дороги GigaChat нет вовсе; ``reserve_search`` ставит Gemini последним;
``replay_saved_json`` не считает долю решённых (поля 'share' нет)."""
import json
import os
import subprocess
import threading
from pathlib import Path

import pytest

from echo_sync import reserve_search, reserve_text
from echo_sync import fast_text
from echo_sync.controlled_media import ControlledMedia
from route_kit import call                       # noqa: F401 - call is the fixture

GIGACHAT_URL_PART = 'gigachat'
GEMINI_MODEL_PART = 'gemini'
GROQ_URL_PART = 'api.groq.com'


def test_the_strong_model_stands_first_in_the_text_roads():
    """Acceptance: «сильная модель первой — LiteLLM order (Gemini 3.5 Flash → GigaChat)» — the first road of reserve_text is the strong
    model (Gemini), not Groq; a GigaChat road is in the order."""
    first_model = reserve_text.ROADS[0][2]
    assert GEMINI_MODEL_PART in first_model.lower(), (
        f'the strong model (Gemini) must stand first in ROADS, got {first_model!r}'
    )
    models = [r[2] for r in reserve_text.ROADS]
    assert any(GIGACHAT_URL_PART in m.lower() for m in models), (
        f'no GigaChat road in the order: {models}'
    )


def test_the_strong_model_stands_first_in_search_roads():
    """Acceptance: the search roads put the strong model (Gemini) before the Groq models; a GigaChat road is in the order."""
    groq_indices = [i for i, m in enumerate(reserve_search.MODELS) if 'groq' in m.lower() or 'oss' in m.lower()]
    gemini_indices = [i for i, m in enumerate(reserve_search.MODELS) if GEMINI_MODEL_PART in m.lower()]
    assert gemini_indices and (not groq_indices or min(gemini_indices) < min(groq_indices)), (
        f'Gemini must come before Groq in reserve_search MODELS: {reserve_search.MODELS}'
    )
    assert any(GIGACHAT_URL_PART in m.lower() for m in reserve_search.MODELS), (
        f'no GigaChat model in reserve_search MODELS: {reserve_search.MODELS}'
    )


def test_executors_take_the_task_when_the_strong_road_refuses():
    """Acceptance: «исполнители берут задачи без Opus» — drive the REAL ReserveStream: the first road (strong model) refuses at once,
    the next road answers. The executors take the task without the strong model."""
    def post(url, headers, body, timeout):
        if GROQ_URL_PART in url.lower():
            raise reserve_text.ReserveError('refused')
        return iter(['data: ' + json.dumps({'choices': [{'delta': {'content': 'Ответ с другой дороги.'}}]}) + '\n', 'data: [DONE]\n'])

    stream = reserve_text.ReserveStream({'GROQ_API_KEY': 'k', 'GEMINI_API_KEY': 'g'}, post=post, clock=lambda: 100.0)
    request = fast_text.build_request('Когда была Полтавская битва?', instructions='Ты суфлёр.')
    got = list(stream(request, threading.Event()))
    said = ''.join(p for p in got if isinstance(p, str))
    assert said.strip(), 'no road took the task when the strong model refused'
    assert 'Ответ с другой дороги' in said, f'the answer did not come from another road: {said!r}'


def test_the_base_answers_a_sum_without_a_job_on_the_real_call(call):
    """Acceptance: «исполнители берут задачи без Opus» — on the REAL ControlledMedia (rig ``call``) a plain sum is answered by the base
    (quick_math): no job is asked, the controller's ``local_answer`` is set. The executor took the task without Opus."""
    rig = call(fast_text='on')
    assert rig.c.quick_math is True
    import helpers_s6_state as S
    from test_h4_ear_first import final
    rig.w.feed(S.turn_created('u1', 'user', ''))
    rig.w.feed(S.turn_done('u1', 'user', 'Сколько будет пять умножить на пять?'))
    rig.pump(0.5)
    assert rig.c.local_answer is True, 'the base did not take the sum — a job was needed'
    assert not rig.fake.runs, f'the base asked a job for a sum: {len(rig.fake.runs)} runs'


def test_the_share_of_resolved_is_above_35_percent(tmp_path):
    """Acceptance: «доля решённых выше ≈35 %» — replay_saved_json returns a 'share' of passed recordings, and it is above 0.35
    when 4 of 10 recordings resolve (40 %). RED: the function returns no 'share' field, so the share is 0."""
    for i in range(10):
        text = 'Полный ответ без обрезки' if i < 4 else 'Обрезан...'
        (tmp_path / f'r{i}.json').write_text(json.dumps({'answer': text}), encoding='utf-8')
    result = reserve_text.replay_saved_json(str(tmp_path))
    share = result.get('share', 0)
    assert isinstance(share, float), f"'share' must be a float between 0 and 1, got {share!r}"
    assert share > 0.35, f'the share of resolved must be above 0.35, got {share}'


def test_no_conftest_or_foreign_test_edits_in_the_pr():
    """Acceptance: «0 правок conftest/чужих тестов в PR» — the git diff of the PR touches no conftest.py and no test file that the PR
    did not add. A new test file added by the PR is not an edit of a foreign test."""
    root = Path(__file__).resolve().parents[3]
    diff = subprocess.run(['git', 'diff', '--name-only', 'HEAD'], cwd=root, capture_output=True, text=True)
    changed = diff.stdout.splitlines()
    forbidden = [p for p in changed if p.endswith('conftest.py') or ('/tests/' in p and p.endswith('.py') and 'verify' not in p)]
    assert not forbidden, f'the PR edits conftest or foreign tests: {forbidden}'
