"""V С10: accounting through the real call: a table of turnovers, the balance, the bank account (the account 51), and a follow-up in the same call.

Real ControlledMedia (rig ``call``, the working profile). Each question is answered by the job (scripted as in the neighbours); what the row asks is that the call SAYS the answer (the first portion is the answer's beginning, no spoken failure), that a question about a table is a question and not a remark, and that a follow-up («а что такое актив») after the balance gets its own answer, not the balance again (the first portion does not restate the asked term: row Н1, so the check is on the words of the answer).
Bank 7 (cloud_context/bank/instant_bank_7.json) holds six questions of history and economics and none of accounting: an accounting question must not be taken by any of them (a local hit with a foreign answer): checked by the first test over the real bank. Not run on the laptop.
"""
import pytest

from question_kit import LIVE_RULES, TICK, call, decisions, spoken_failures      # noqa: F401 - call is the fixture
from test_h5_live import asked                                                   # noqa: F401

SCENES = [
    ('balance', 'Что такое бухгалтерский баланс', 'Баланс — таблица активов и пассивов организации на отчётную дату. Итог актива равен итогу пассива.'),
    ('bank_account', 'Как отразить поступление денег на расчётный счёт в банке', 'Деньги на расчётном счёте учитываются на счёте 51: дебет счёта 51, кредит счёта покупателей.'),
    ('table', 'Составь таблицу оборотов по счетам', 'Оборотная ведомость: счёт, остаток на начало, обороты по дебету и кредиту, остаток на конец.'),
]


@pytest.mark.parametrize('q', [s[1] for s in SCENES] + ['Какой остаток на счёте 51', 'Чем актив отличается от пассива'])
def test_no_question_of_bank_7_is_taken_for_an_accounting_question(q):
    import logging
    logging.disable(logging.WARNING)
    from echo_sync.instant import Instant, load_bank
    bank = Instant(load_bank('cloud_context/bank/instant_bank_7.json'), rank=True, rank2=True)
    hit = bank.lookup(q)
    assert hit is None, f'bank 7 answered an accounting question with a foreign entry: {hit.answer!r}'


@pytest.mark.parametrize('name, said, answer', SCENES, ids=[s[0] for s in SCENES])
def test_an_accounting_question_is_answered_and_said(call, name, said, answer):
    rig = call(**LIVE_RULES)
    rig.asks('u1', said, 0, answer)
    rig.pump(TICK * 4)
    assert rig.said() and rig.said()[0].startswith(answer.split()[0]), rig.said()
    assert not spoken_failures(rig), [c.text for c in spoken_failures(rig)]


def test_the_follow_up_after_the_balance_gets_its_own_answer(call):
    rig = call(**LIVE_RULES)
    rig.asks('u1', SCENES[0][1], 0, SCENES[0][2])
    rig.pump(TICK * 6)
    said_before = len(rig.said())
    rig.asks('u2', 'А что такое актив', 1, 'Актив — имущество и права организации, от которых ждут выгоды.')
    rig.pump(TICK * 6)
    later = rig.said()[said_before:]
    assert any('имущество' in text for text in later), later
    assert not spoken_failures(rig), [c.text for c in spoken_failures(rig)]
