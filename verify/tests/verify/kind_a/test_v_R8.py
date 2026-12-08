"""V1a R8 (BACKLOG_ECHO.md:1622): язык — признак вопроса по облачному тексту; инструкция и голос по нему. Английский не поддержан на звонке: ухо только русское, ответы зашиты «Отвечай по-русски», голос SAPI Irina.

Приёмка: «набор проверки с долей английских вопросов; реплей с английскими репликами». Настоящий ControlledMedia через rig ``call`` (реальный провод, реальный контроллер, скриптованные ухо/джоб/облако на часах мира). Английский вопрос по облачному финалу: ``turn_lang`` видит 'en' — но ответная политика звонка (``content_policy.ANSWER_POLICY``, она же ``controlled_host.CONTENT_POLICY``) всё ещё зашита «Отвечай по-русски», и английское ухо (``ear_en``) не выпускает английскую реплику: ``ear_foreign`` гейтит её всё равно.

Красный: три утверждения падают на AssertionError — английский не проходит при ``ear_en='on'``, политика ответа звонка не зависит от языка поворота, и реплей не различает язык ответа."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

import helpers_s6_state as S
from echo_sync.content_policy import ANSWER_POLICY
from echo_sync.controlled_host import CONTENT_POLICY
from echo_sync.lang_hint import answer_instructions
from kind_a_kit import TICK      # noqa: F401
from test_h3_tempo import call      # noqa: F401


EN_QUESTION = 'What is the capital of Canada?'
RU_QUESTION = 'Какой сейчас НДС?'


def _en_rig(call, **kw):
    rig = call(fast_text='on', lang_turn='on', **kw)
    rig.c.settings = {**rig.c.settings, 'lang_turn': 'on', 'ear_en': kw.get('ear_en', 'off')}
    return rig


def test_the_cloud_final_of_an_english_question_marks_the_turn_as_english(call):
    """Acceptance: «язык — признак вопроса по облачному тексту». The cloud's final of an English question makes the controller's turn language English (the probe is always observed)."""
    rig = _en_rig(call)
    rig.w.feed(S.turn_done('u1', 'user', EN_QUESTION))
    rig.pump(TICK)
    assert rig.c.turn_lang.lang == 'en', f'the turn language of an English cloud final must be en, got {rig.c.turn_lang.lang!r}'


def test_the_ear_is_russian_an_english_utterance_is_gated_when_lang_turn_is_on(call):
    """Acceptance: «ухо только русское». With ``lang_turn='on'`` the ear's English text is gated: the ear is Russian, its text is no evidence for an English turn."""
    rig = _en_rig(call)
    before = rig.c.lang_gated
    uid = rig.onset()
    rig.pump(0.5)
    rig.offset()
    rig.pump(0.15)
    rig.worker.heard(uid, EN_QUESTION)
    rig.pump(TICK)
    assert rig.c.lang_gated > before, (
        f'the Russian ear must gate an English utterance (lang_gated did not move: before={before} after={rig.c.lang_gated})'
    )


def test_the_english_ear_on_lets_the_english_utterance_through(call):
    """Acceptance: «английское ухо — отдельное решение после замера». When the English ear is on (``ear_en='on'``), the same English utterance is NOT gated: the language of the turn is a feature of the question, and the English ear passes it to the cloud.
    RED: the gate's ``ear_foreign`` branch does not honour ``ear_en`` — the English text is still gated."""
    rig = _en_rig(call, ear_en='on')
    before = rig.c.lang_gated
    uid = rig.onset()
    rig.pump(0.5)
    rig.offset()
    rig.pump(0.15)
    rig.worker.heard(uid, EN_QUESTION)
    rig.pump(TICK)
    assert rig.c.lang_gated == before, (
        f'with the English ear on, an English utterance must pass through (lang_gated moved: before={before} after={rig.c.lang_gated})'
    )


def test_the_answer_policy_of_the_call_follows_the_turn_language(call):
    """Acceptance: «инструкция и голос по нему» — the call's answer policy follows the language of the turn. When the turn is English, the effective instructions must not carry the hardcoded «Отвечай по-русски».
    RED: ``content_policy.ANSWER_POLICY`` (the host's ``CONTENT_POLICY``) is a constant string that always says «Отвечай по-русски» — the assertion on the call's behavior fails: an English question still gets the Russian instruction."""
    rig = _en_rig(call)
    rig.w.feed(S.turn_done('u1', 'user', EN_QUESTION))
    rig.pump(TICK)
    assert rig.c.turn_lang.lang == 'en', 'precondition: the turn is English'
    # the channel's language line DID follow the turn (this part works) ...
    assert rig.fast.lang_line() == answer_instructions('en'), (
        f'the channel lang_line must be the English instruction for an English turn, got {rig.fast.lang_line()!r}'
    )
    # ... but the host's answer policy (what the cloud is told) still hardcodes Russian
    assert 'Отвечай по-русски' not in CONTENT_POLICY, (
        f'the call answer policy still hardcodes "Отвечай по-русски" for an English turn: {CONTENT_POLICY[:120]}'
    )


def test_a_share_of_the_questions_are_english_and_the_replay_says_what_the_call_did(call):
    """Acceptance: «набор проверки с долей английских вопросов; реплей с английскими репликами». A mixed set of questions (a share English) is replayed through the rig; for each, the turn language is detected and the lang_line follows it. The Russian questions keep a Russian lang_line (''); the English ones get the English instruction. The RED part: the answer policy is the same hardcoded Russian for both — the replay cannot tell the language of the answer."""
    questions = [EN_QUESTION, RU_QUESTION, 'How much does a ticket cost', 'Какой испытательный срок у главного бухгалтера']
    results = []
    for q in questions:
        rig = _en_rig(call)
        rig.w.feed(S.turn_done('u1', 'user', q))
        rig.pump(TICK)
        lang = rig.c.turn_lang.lang
        results.append((q, lang))
    english = [q for q, lang in results if lang == 'en']
    assert len(english) >= 2, f'the replay must detect at least two English questions, got {results}'
    # the lang_line follows the turn for the English ones (this works) ...
    for q, lang in results:
        if lang == 'en':
            rig = _en_rig(call)
            rig.w.feed(S.turn_done('u1', 'user', q))
            rig.pump(TICK)
            assert rig.fast.lang_line() == answer_instructions('en'), f'the lang_line for {q!r} must be the English instruction'
    # ... but the call's answer policy is one constant: it does not follow the language of the question
    ru_policy = 'Отвечай по-русски' in CONTENT_POLICY
    en_policy = 'Answer in English' in CONTENT_POLICY
    assert not ru_policy or en_policy, (
        f'the call answer policy must follow the language: ru_policy={ru_policy} en_policy={en_policy}'
    )
