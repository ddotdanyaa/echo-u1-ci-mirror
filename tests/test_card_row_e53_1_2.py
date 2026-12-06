"""ROW-E53.1.2: wire a real ControlledMedia instance (production config) into the portion-after-causal-ack test.

The test is RED until the code change lands the real ``send_next_portion_after_causal_ack`` measure on
``echo_sync.controlled_media.ControlledMedia``: the attribute is named here so the next code-edit step creates it.
"""
import pytest

from echo_sync.controlled_media import ControlledMedia


def test_v_E53_portion_after_causal_ack(tmp_path):
    """Construct a real ControlledMedia with production config, wired to the portion/act path, and call the measure.

    ``send_next_portion_after_causal_ack`` does not exist yet on ControlledMedia, so this errors/fails until
    Task 2 lands the real implementation (RED now, GREEN after the code edit).
    """
    cm = ControlledMedia.for_call(settings={}, controller=None, clock=None)
    result = cm.send_next_portion_after_causal_ack()
    assert result is not None
