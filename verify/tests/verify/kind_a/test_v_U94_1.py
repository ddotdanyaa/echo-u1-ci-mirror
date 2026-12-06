"""V4 U94.1 (М1, решение 13.11): a LONG utterance of the owner whose tail is a question gets a FRESH answer to that question (not silence, not the old answer to the earlier
question, e.g. «Шестьдесят три.»); a long utterance with no question in its tail gets silence. Real serve + controller of the registry stand (_h3): the engine counts the
sums itself, the cloud, the phone and the clock are scripted."""
import os
import sys

_TESTS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for _p in (_TESTS, os.path.join(_TESTS, 'registry')):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import _h3 as H                                                          # noqa: E402

FIRST = 'Сколько будет девять умножить на семь?'
OLD = 'Шестьдесят три.'
TALK = ('Знаешь, вчера мы долго обсуждали, как устроена бухгалтерия на небольшом предприятии, где один человек ведёт учёт, считает зарплату и сдаёт отчётность, '
        'и мне кажется, что в таких местах главное не сложность правил, а порядок в бумагах и аккуратность в датах, ')
TAIL_QUESTION = 'а если подумать про цифры, сколько будет шесть умножить на восемь?'
TAIL_STATEMENT = 'а если подумать про цифры, то шесть умножить на восемь, наверное, как-то так и получится.'


def after_the_long_talk(tmp_path, monkeypatch, tail):
    model = H.Model(lambda question, request: 'Сорок восемь.' if 'шесть умножить' in question.casefold() else '—')

    async def body(host):
        await H.say(host, FIRST)
        await host.advance(6)
        before = host.spoken()
        await H.say(host, TALK + tail)
        await host.advance(8)
        return before, host.spoken()[len(before):], H.journal(host)
    before, after, rows = H.play(tmp_path, monkeypatch, body, model=model)
    if not before or before[0] != OLD:
        raise RuntimeError('precondition: the first sum was not answered by the engine: %s' % before)
    return after, rows


def test_a_long_talk_with_a_question_in_the_tail_gets_a_fresh_answer(tmp_path, monkeypatch):
    after, rows = after_the_long_talk(tmp_path, monkeypatch, TAIL_QUESTION)
    joined = ' '.join(after).casefold()
    assert 'сорок восемь' in joined, f'U94.1: the question of the tail got no fresh answer: {after} {H.decisions(rows)[-4:]}'
    assert OLD.casefold().rstrip('.') not in joined, f'U94.1: the old answer sounded again: {after}'


def test_a_long_talk_with_no_question_in_the_tail_is_silent(tmp_path, monkeypatch):
    after, rows = after_the_long_talk(tmp_path, monkeypatch, TAIL_STATEMENT)
    assert not after, f'U94.1: a long talk with no question in its tail was answered: {after} {H.decisions(rows)[-4:]}'
