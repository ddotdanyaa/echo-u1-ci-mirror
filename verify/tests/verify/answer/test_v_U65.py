"""V5 U65: the DEFAULT task for the model is short (SHORT_POLICY)."""
from answer_kit import call      # noqa: F401 - call is the fixture
from echo_sync import fast_text as FT
from echo_sync import settings as ST
from echo_sync import brain_short as BS

def test_the_default_task_is_short_policy(call):
    """The default profile (no brain_short key) must produce the SHORT_POLICY, not the BRAIN_POLICY."""
    rig = call()
    channel = FT.for_call(ST.resolve({'fast_text': 'on'}), rig.c, stream=lambda request, cancelled: iter(()), wake=lambda: None, clock=rig.w.clock.now)
    assert channel is not None, 'precondition: the channel is built with the default profile'
    instructions = channel.instructions()
    instructions = instructions if isinstance(instructions, str) else str(instructions)
    # Behavior: the default instructions must be the short policy
    assert BS.SHORT_POLICY in instructions, 'U65: default instructions do not contain SHORT_POLICY'
    assert FT.BRAIN_POLICY not in instructions, 'U65: default instructions contain the long BRAIN_POLICY'
    channel.close()
