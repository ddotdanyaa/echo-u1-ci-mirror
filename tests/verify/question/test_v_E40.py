"""V2 E40 (backlog 1129): the prepared speech is one scenario of the product, not a key. Acceptance of the row: no key (rule of the owner always on); «начинаем» + the material = the plan is the
material, portions, a question in the middle gets its answer and the speech goes on (H6 item 10). Real ControlledMedia through the rig ``call``. Lock: no key in settings.DEFAULTS and the host
gives the call's speech to the controller whatever the profile says. Not run on the laptop. A red test is a defect card for the family K (the judge)."""
from pathlib import Path

import echo_sync
from echo_sync import settings as st

from question_kit import LIVE_RULES, call, user_turn      # noqa: F401 - call is the fixture
from test_h6 import SPEECH, speech


def test_the_prepared_speech_is_no_key():
    assert 'prepared_speech' not in st.DEFAULTS, 'the prepared speech is a rule of the owner of the call, not a switch (no behavioural key in settings.DEFAULTS)'
    assert 'prepared_speech' not in st.resolve({'prepared_speech': 'on'}), 'a profile cannot carry the key any more'


def test_the_host_gives_the_speech_to_the_controller_with_no_condition():
    source = (Path(echo_sync.__file__).parent / 'controlled_host.py').read_text(encoding='utf-8')
    assert "profile_settings['prepared_speech']" not in source, 'the host must not read the key'
    assert 'prepare_speech(context.excerpt)' in source, 'the host gives the material to the controller as the speech of the call'


def test_a_command_with_the_material_leads_the_speech_by_portions_with_no_job(call):
    rig = speech(call(**LIVE_RULES))
    user_turn(rig, 'u1', 'Начинаем')
    rig.pump(2.0)
    assert rig.said(), 'the first portion of the speech is said'
    assert rig.said()[0].startswith('Добрый день') and rig.said()[0].rstrip('.,') in SPEECH, rig.said()
    assert not rig.fake.runs, 'the speech goes with no question to the model'
