"""V4 U94.3 (М3, один решатель порции): a waiting portion never swallows a NEW question of the owner (registry 3.04/3.05 carry these scenes as strict xfail; here
they are plain tests). The portion waits for a repeat; the owner says something new on the same theme with no question word (or with one); the new utterance goes
to the model and gets its own answer, the old portion does not sound over it. Real serve + controller of the registry stand (_h3); the cloud, the phone and the clock are scripted."""
import os
import sys

_TESTS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for _p in (_TESTS, os.path.join(_TESTS, 'registry')):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pytest                                                            # noqa: E402

import _h3 as H                                                          # noqa: E402

QUESTION = 'Что такое солнечное затмение?'
PORTION = 'Солнечное затмение — это когда Луна закрывает Солнце от наблюдателя на Земле. Оно длится несколько минут. Такое случается несколько раз в год.'
NEW = {
    'Солнечное затмение длится несколько минут или дольше': 'Полная фаза длится от силы семь минут.',
    'Солнечное затмение видно из любой точки Земли': 'Нет, полоса полной тени узкая.',
}
CLEAR = ('Солнечное затмение в каком месяце бывает чаще', 'Чаще всего в апреле и в октябре.')

DELTA_QUESTION = 'Что такое дельта реки?'
DELTA_ANSWER = 'Дельта реки — это место, где река делится на рукава и впадает в море. Обычно она плоская и болотистая. Самая известная дельта лежит у Нила.'
DELTA_REMARK = 'Дельта реки видна из космоса'
DELTA_REMARK_ANSWER = 'Во Вьетнаме.'


def run(tmp_path, monkeypatch, new_question, new_answer, **own):
    model = H.Model(lambda question, request: PORTION if 'Что такое' in question else new_answer)

    async def body(host):
        await H.say(host, QUESTION)
        await host.advance(6)
        before = len(host.spoken())
        if not before:
            raise RuntimeError('precondition: the first portion never sounded')
        await H.say(host, new_question)
        await host.advance(3)
        return host.spoken()[before:], H.journal(host)
    spoken, rows = H.play(tmp_path, monkeypatch, body, model=model, **own)
    if [row['text'] for row in rows if row['ev'] == 'user_final'][-1] != new_question:
        raise RuntimeError('precondition: the new question did not reach the engine')
    return spoken, model.questions(), rows


@pytest.mark.parametrize('new_question', list(NEW))
def test_a_new_question_is_taken_while_a_portion_waits(tmp_path, monkeypatch, new_question):
    spoken, asked, rows = run(tmp_path, monkeypatch, new_question, NEW[new_question])
    assert new_question in asked, f'U94.3: the new question never reached the model: {asked} {H.decisions(rows)[-4:]}'
    assert NEW[new_question] in spoken, f'U94.3: the new answer was not spoken: {spoken[:2]} {H.decisions(rows)[-4:]}'


def test_control_a_clear_question_while_a_portion_waits_is_answered(tmp_path, monkeypatch):
    spoken, asked, rows = run(tmp_path, monkeypatch, CLEAR[0], CLEAR[1])
    assert CLEAR[0] in asked and spoken[:1] == [CLEAR[1]], (asked, spoken)


@pytest.mark.parametrize('guard', ['shadow', 'on'])
def test_the_waiting_portion_does_not_sound_over_a_new_question(tmp_path, monkeypatch, guard):
    model = H.Model(lambda question, request: DELTA_ANSWER if 'Что такое' in question else DELTA_REMARK_ANSWER)

    async def body(host):
        await H.say(host, DELTA_QUESTION)
        await host.advance(6)
        before = host.spoken()
        await H.say(host, DELTA_REMARK)
        await host.advance(8)
        return before, host.spoken()[len(before):], H.journal(host)
    before, after, rows = H.play(tmp_path, monkeypatch, body, model=model, stale_return_guard=guard)
    if not before or any(cue != before[0] for cue in before):
        raise RuntimeError('precondition: the portion did not wait for a repeat: %s' % before)
    assert before[0] not in after, f'U94.3: the waiting portion sounded over the new utterance: {after[:2]} {H.decisions(rows)[-4:]}'
