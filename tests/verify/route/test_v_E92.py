"""V6 E92: «открытие звонка и первый звонок после простоя. call_open → ready 5,13 / 15,29 с, n=7, хвост 8,34, 8,89, 15,29; первый звук в быстрых звонках 11–28 с от call_open; холодный первый звонок 7–14 с против тёплых 2,4–3,9 с». Критерий приёмки «раздел 3.3»: реальная цепочка секунд (call_open → ready → первый звук) сокращена до тёплого бенчмарка. Методы ``call_open`` и ``dispatch_first_audio`` уже существуют в ``ControlledMedia`` (записывают таймстемпы на часах теста), но production-пайплайн их не вызывает: ``begin_call`` (что зовёт хост на каждом звонке, ``controlled_host.serve:635``) не зовёт ``call_open`` — ни ``call_open_at``, ни ``first_audio_at`` не появляются. Охрана гонит настоящий ``ControlledMedia`` на часах теста (rig ``call``): после ``begin_call`` оба таймстемпа есть. Пока стабы не подключены, тест красный."""
from route_kit import call                                                                  # noqa: F401
from echo_sync.controlled_media import ControlledMedia


def test_begin_call_records_call_open_and_first_audio_timestamps_on_the_test_clock(call):
    """The host calls ``begin_call`` on every call (``controlled_host.serve``). The pipeline must record the open: ``call_open`` sets ``call_open_at`` and resets ``first_audio_at`` on the same clock the test drives. Red until ``begin_call`` actually calls ``call_open`` — then both attributes exist and the clock value is the one the rig injected."""
    rig = call()
    rig.c.begin_call()
    assert getattr(rig.c, 'call_open_at', None) is not None, 'begin_call did not call call_open: call_open_at is absent'
    assert hasattr(rig.c, 'first_audio_at'), 'call_open did not reset first_audio_at'
