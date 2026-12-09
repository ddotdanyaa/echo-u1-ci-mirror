"""V U115: микрофон 24/7 вне звонков.
Приёмка: «ответить да/нет и назвать границы записи микрофона вне звонков».
"""
import pytest
from test_h3_tempo import call

def test_controller_can_answer_about_background_recording(call):
    """Приёмка: контроллер отвечает да/нет, возможна ли запись вне звонка."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'can_record_outside_calls'), "U115: controller lacks can_record_outside_calls"
    answer = rig.c.can_record_outside_calls()
    assert isinstance(answer, bool), "U115: can_record_outside_calls must return a bool"
    rig.close()
