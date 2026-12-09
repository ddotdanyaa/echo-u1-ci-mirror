"""V2 E40 (backlog 1129): the prepared speech is one scenario of the product, not a key (rule of the owner, always on). Acceptance of the row: with no behavioural key in settings.DEFAULTS and no way for a profile to carry it, the host gives the call its speech from the material on every call; «начинаем» (or the first words) cuts the material into portions said with ACK as usual, and a question asked in the middle is answered and the speech resumes where it stopped (H6 item 10). Real ControlledMedia through the rig ``call``. A red test is a defect card for the family K (the judge)."""
from echo_sync import settings as st

from question_kit import LIVE_RULES, call      # noqa: F401 - call is the fixture
from test_h6 import PRICE, MARGIN, SPEECH, TICK, repeats_current, said_final, speech, waiting_portion


def test_the_prepared_speech_is_no_key_in_defaults_or_in_a_profile():
    assert 'prepared_speech' not in st.DEFAULTS, 'the prepared speech is a rule of the owner of the call, not a switch (no behavioural key in settings.DEFAULTS)'
    assert 'prepared_speech' not in st.resolve({'prepared_speech': 'on'}), 'a profile cannot carry the key any more, whatever it says'
    assert st.resolve({}).get('prepared_speech') is None, 'the resolved profile is clean of the key'


def test_the_host_gives_the_call_its_speech_without_a_key(call):
    """(а)(б) the material is the plan on every call, no key needed: «начинаем» cuts it into portions said with ACK as usual."""
    rig = speech(call(**LIVE_RULES))
    said_final(rig, 'u1', 'Начинаем')
    count = len(rig.c.state()['chunks'])
    for at in range(count):
        assert rig.c.state()['chunk_index'] == at, f'portion {at} is the current one'
        rig.pump(1.0)
        repeats_current(rig, f'r{at}')
    assert rig.c.state()['completed'] is True and len(set(rig.said())) == count, 'the whole material was said, each portion once'


def test_a_question_in_the_middle_is_answered_and_the_speech_resumes(call):
    """(б) вопрос в середине получает ответ и речь продолжается с того места, где остановилась."""
    rig = speech(call(**LIVE_RULES))
    said_final(rig, 'u1', 'Начинаем')
    rig.pump(1.0)
    repeats_current(rig, 'r1')
    rig.pump(1.0)
    waiting = waiting_portion(rig.c.state())
    said_final(rig, 'u2', PRICE)
    rig.job_says(0, MARGIN)
    rig.job_ends(0)
    assert rig.said()[-1] == MARGIN, 'the question in the middle got its answer'
    rig.pump(1.0)
    repeats_current(rig, 'r2')
    rig.pump(TICK * 2)
    assert rig.said()[-1] == waiting and rig.c.question_id is None, 'the speech resumes where it stopped'
