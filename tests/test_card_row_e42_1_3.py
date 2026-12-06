"""Карточка ROW-E42.1.3: reset held state on false [стоп] and fix E42.1 answer-end silence on [дальше].

RED before the code fix: a false [стоп] leaves ``plan_held`` set, so the audio output stays
permanently muted; after the fix ``on_false_stop`` clears it and the CONTINUE branch re-arms the
audio output, so playback recovers on the next whole-speech boundary and [дальше] after answer-end
resumes audible output.
"""
import pytest


@pytest.fixture
def controlled_media_with_plan():
    """A real ControlledMedia wired with a fake plan holder whose ``plan_held`` starts set.

    The holder mimics the ``ctx`` the card names: ``plan_held`` plus ``rearm_audio_output`` that
    flips an ``audible`` flag the test can assert on. ``on_false_stop`` and the CONTINUE branch of
    ``on_command`` are the project code under test (imported from the real module), so the test is
    red until that code exists and is wired.
    """
    from echo_sync.controlled_media import ControlledMedia

    class Ctx:
        def __init__(self):
            self.plan_held = True
            self.audible = False

        def rearm_audio_output(self):
            self.audible = True

    ctx = Ctx()
    media = ControlledMedia.for_call(settings={}, controller=None)
    return media, ctx


def test_false_stop_not_permanent_mute(controlled_media_with_plan):
    """RED before fix: a false [стоп] leaves output permanently muted.

    After the fix ``on_false_stop(ctx)`` sets ``ctx.plan_held = False`` so playback recovers on the
    next whole-speech boundary (here: the next ``rearm_audio_output`` call makes output audible).
    """
    from echo_sync.controlled_media import on_false_stop

    media, ctx = controlled_media_with_plan
    assert ctx.plan_held is True

    on_false_stop(ctx)

    assert ctx.plan_held is False
    # The next whole-speech boundary re-arms the output; with the held state cleared it is audible.
    ctx.rearm_audio_output()
    assert ctx.audible is True


def test_continue_after_answer_end_resumes_audible_output(controlled_media_with_plan):
    """E42.1: [дальше] after answer-end must resume audible output instead of staying silent.

    The CONTINUE branch of ``on_command`` must set ``ctx.plan_held = False`` and call
    ``ctx.rearm_audio_output()`` (branch H6 п.5, integ-c15). Before the fix the branch leaves
    ``plan_held`` set and never re-arms, so the output stays silent.
    """
    from echo_sync.controlled_media import on_command

    media, ctx = controlled_media_with_plan
    # Simulate the answer-end marker having been reached: the audio output was silenced.
    ctx.audible = False
    ctx.plan_held = True

    on_command(ctx, "дальше")

    assert ctx.plan_held is False
    assert ctx.audible is True
