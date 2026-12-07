"""V4 U65 (P1): a SHORT task for the model, a control set, the second road in parallel. The part that is open (sync17.11): «ключ brain_short остаётся поведенческим (CRITIC_R: нарушает «ключей нет», долг для H)»; «медиана токенов ниже 1500».

Backlog acceptance: «медиана токенов ниже 1500; контрольный набор … ключ убрать в правило хозяина (включает U50)». Owner's rule of the project: there are no behavioural keys, a switched-off function becomes the owner's rule and the key is deleted.
Two checks, nothing measured on a model: (1) the task the channel sends with the DEFAULT profile (nothing passed) is short: the product's own policy text under 1500 tokens (3 characters to a token, the Russian text's own rate: a bound from above); (2) ``brain_short`` is no key of ``settings.DEFAULTS`` and the profile resolves without it. Real ``fast_text.for_call`` over the controller of the rig ``call``. Not run on the laptop.
"""
from answer_kit import call      # noqa: F401 - call is the fixture
from echo_sync import fast_text as FT
from echo_sync import settings as ST

TOKENS = 1500
CHARS_PER_TOKEN = 3.0


def test_the_task_the_default_profile_sends_to_the_model_is_short(call):
    rig = call()
    channel = FT.for_call(ST.resolve({'fast_text': 'on'}), rig.c, stream=lambda request, cancelled: iter(()), wake=lambda: None, clock=rig.w.clock.now)
    assert channel is not None, 'precondition: the channel is built with the default profile'
    policy = channel.instructions()
    policy = policy if isinstance(policy, str) else str(policy)
    tokens = len(policy) / CHARS_PER_TOKEN
    channel.close()
    assert tokens < TOKENS, f'U65: the default task for the model is {tokens:.0f} tokens (>= {TOKENS}): the short task is behind a key'


def test_the_short_task_is_no_behavioural_key():
    assert 'brain_short' not in ST.DEFAULTS, 'U65: brain_short is a behavioural key: it becomes the owner\'s rule (no key)'
    assert 'brain_short' not in ST.resolve({'fast_text': 'on'}), 'U65: the resolved profile still carries brain_short'
