"""fac-133: корень зависания test_roads_lock — цепочка finish() → settle() ждёт 30 с на тест (settle(limit=30.0) по умолчанию).
Когда нить дороги не паркуется (зависла в сети или в цикле), settle() обязан сообщить об этом за секунды, а не через 30 с:
3 из 15 прогонов стояли 960–1560 с при обычных 18 с, и каждый зависший тест платил 30 с ожидания."""
import threading
import time

import pytest

from test_roads_lock import Scene


def test_settle_default_does_not_wait_30_seconds_when_a_road_thread_hangs():
    """Acceptance: «цепочка finish() → settle() ждёт 30 с на тест» — settle() called without a limit on a Scene whose
    echo-fast-text thread never parks must raise (a road thread neither parked nor ended) in well under 30 s.
    RED: the default limit is 30.0 s, so a hung thread keeps the test waiting the full 30 seconds."""
    scene = Scene()

    def hang():
        while True:
            time.sleep(0.1)

    t = threading.Thread(target=hang, name='echo-fast-text', daemon=True)
    t.start()

    outcome = {}

    def run():
        try:
            scene.settle()
            outcome['result'] = 'ok'
        except AssertionError:
            outcome['result'] = 'error'

    worker = threading.Thread(target=run)
    worker.start()
    worker.join(10)
    assert not worker.is_alive(), 'settle() with the default limit did not raise within 10 s: the 30 s default is still there'
    assert outcome.get('result') != 'ok', 'settle() returned ok despite a hung echo-fast-text thread'
