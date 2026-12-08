"""fac-174: PR Fix и CI Doctor (githubnext/agentics) на бесплатных ключах: движок агента через штатный engine.env gh-aw на GigaChat AI Studio (api.aistudio.giga.chat/v1, формат OpenAI) или LiteLLM-мост /v1/responses (Pi/Codex ходят только Responses API; Copilot BYOK — completions). Сейчас PR Fix отключён с 06.12 (Gemini: суточный предел 20), красный PR Trunk закрывается и карточка …

Приёмка: движок читает ключ GigaChat из штатного engine.env (ECHO_RESERVE_ENV) и дорога GigaChat AI Studio (api.aistudio.giga.chat/v1, формат OpenAI) есть в порядке дорог резервного текста; когда верхние дороги отказывают, ReserveStream достаёт ответ через дорогу GigaChat.

Тест гонит НАСТОЯЩИЙ ReserveStream (echo_sync.reserve_text) с подменённым post (сеть не нужна) и настоящий ControlledMedia через rig call: вопрос, который база не решает сама, доходит до дороги GigaChat. Красный: read_keys не видит GIGACHAT_API_KEY (знает только GROQ|GEMINI|TAVILY), в ROADS нет дороги с api.aistudio.giga.chat, и движок не может взять ответ с GigaChat.
"""
import io
import os
import tempfile
import threading

from echo_sync import reserve_text, fast_text
from route_kit import call                       # noqa: F401 - call is the fixture

GIGACHAT_AISTUDIO = 'api.aistudio.giga.chat'


def test_read_keys_picks_up_a_gigachat_key_from_the_engine_env():
    """Acceptance: «движок читает ключ GigaChat из штатного engine.env» — read_keys() returns the GIGACHAT_API_KEY entry
    from the providers.env file. RED: the pattern only matches GROQ|GEMINI|TAVILY, so a GIGACHAT key is invisible."""
    content = 'GIGACHAT_API_KEY=abc123\nGROQ_API_KEY=def456\n'
    path = os.path.join(tempfile.mkdtemp(), 'providers.env')
    with io.open(path, 'w', encoding='utf-8') as fh:
        fh.write(content)
    keys = reserve_text.read_keys(path)
    assert 'GIGACHAT_API_KEY' in keys, f'read_keys did not pick up the GigaChat key from the engine.env: {sorted(keys)}'
    assert keys['GIGACHAT_API_KEY'] == 'abc123'


def test_the_gigachat_aistudio_road_is_in_the_text_roads():
    """Acceptance: «дорога GigaChat AI Studio (api.aistudio.giga.chat/v1, формат OpenAI) есть в порядке дорог» —
    reserve_text.ROADS contains a road whose api_base is the GigaChat AI Studio endpoint."""
    bases = [r[1] for r in reserve_text.ROADS]
    assert any(GIGACHAT_AISTUDIO in str(base).lower() for base in bases), (
        f'no GigaChat AI Studio road (api.aistudio.giga.chat) in ROADS: {bases}'
    )


def test_reserve_stream_answers_through_the_gigachat_road():
    """Acceptance: «когда верхние дороги отказывают, ReserveStream достаёт ответ через дорогу GigaChat» — drive the REAL
    ReserveStream: every road that is not GigaChat refuses at once; the GigaChat road (api.aistudio.giga.chat/v1, OpenAI format)
    answers. The engine must return the GigaChat road's answer. RED: there is no GigaChat road in ROADS, so the stream
    raises 'no_road' before ever calling the GigaChat post."""
    errors = []

    def post(url, headers, body, timeout):
        if GIGACHAT_AISTUDIO not in str(url).lower():
            raise reserve_text.ReserveError('refused')
        return iter(['data: ' + '{"choices": [{"delta": {"content": "Ответ с дороги GigaChat."}}]}' + '\n', 'data: [DONE]\n'])

    stream = reserve_text.ReserveStream({'GIGACHAT_API_KEY': 'k', 'GROQ_API_KEY': 'g'}, post=post, clock=lambda: 100.0)
    request = fast_text.build_request('Когда была Полтавская битва?', instructions='Ты суфлёр.')
    try:
        got = list(stream(request, threading.Event()))
    except reserve_text.ReserveError as exc:
        got = []
        errors.append(str(exc))
    said = ''.join(p for p in got if isinstance(p, str))
    assert 'Ответ с дороги GigaChat' in said and not errors, (
        f'the answer did not come from the GigaChat road (no such road in ROADS): {errors}'
    )


def test_the_engine_can_ask_a_question_that_the_base_cannot_answer_on_the_real_call(call):
    """Acceptance: «движок агента … на GigaChat AI Studio» — on the REAL ControlledMedia (rig ``call``) a question the base
    cannot answer (no quick_math) reaches the job stream, and the job's answer comes back through the call. The engine
    must not keep the question unanswered. RED: the GigaChat road is absent from the engine's roads, so the job has no
    GigaChat road to take."""
    rig = call(fast_text='on')
    import helpers_s6_state as S
    rig.w.feed(S.turn_created('u1', 'user', ''))
    rig.w.feed(S.turn_done('u1', 'user', 'Что ты думаешь о погоде сегодня?'))
    rig.pump(0.5)
    assert rig.fake.runs, f'the question did not reach the engine (no job was asked): {len(rig.fake.runs)} runs'
    rig.job_says(0, 'Сегодня солнечно.')
    rig.job_ends(0)
    rig.pump(1.0)
    said = ' '.join(rig.said())
    assert 'солнечно' in said, f'the engine did not bring the answer back through the call: {said!r}'
    giga_roads = [r for r in reserve_text.ROADS if GIGACHAT_AISTUDIO in str(r[1]).lower()]
    assert giga_roads, f'the GigaChat AI Studio road is absent from the engine roads: {reserve_text.ROADS}'
