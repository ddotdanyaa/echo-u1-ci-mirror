# Перенос U139: тесты из tests/test_one_u19_lang.py (коммит c3afb589 старой линии factory/night-20261119, 21.11); старые тесты файла не дублируются.
"""one-input U19: the language of the utterance is a probe (M7) whose verdict the answer owner (M3, the brain's language line) and the speech owner (M6, the voice) use. No mode key: defaults only."""

import pytest

import helpers_night_memory as M

from echo_sync.sapi_worker import lang_ssml

BASE = {'fast_text': 'on', 'conversation_ledger': 'off', 'topic_recap': 'off', 'v6_memory': 'off'}      # the defaults for everything about the language

EN_Q = 'What is the capital of Canada, please?'

EN_A = 'The capital of Canada is Ottawa. It stands on the Ottawa river.'

RU_Q = 'Какая столица у Канады, подскажите?'

@pytest.fixture
def make(tmp_path):
    calls = []

    def build(mind=lambda request: 'Первая часть ответа. Вторая часть ответа.', **over):
        call = M.Call(tmp_path / f'c{len(calls)}', mind=mind, **{**BASE, **over})
        calls.append(call)
        return call
    yield build
    for call in calls:
        call.close()

def test_a_russian_question_after_an_english_one_is_back_to_the_policy_without_the_english_line(make):
    call = make()
    call.say(EN_Q)
    call.say(RU_Q)
    instructions = call.requests[-1][2]['instructions']
    assert instructions.startswith(M.POLICY) and 'Answer in English' not in instructions      # M9: the memory card follows the policy, it is no setting
