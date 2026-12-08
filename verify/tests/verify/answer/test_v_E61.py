"""V E61: «Параллельный дубль запроса против хвоста p90» (hedged request, «The Tail at Scale»): у 10% вопросов первый звук приходит после 10 с, поэтому заданию, которое молчит дольше HEDGE_AFTER_S, канал заводит второй дубль с тем же запросом («близнец»);
кто первый заговорил — выигрывает, второй отменяется; не больше HEDGE_LIMIT близнецов за звонок (близнец — запрос, который квота оплачивает).

Приёмка: «живая гонка, 30 пар» — гонка оригинала и дубля на живом канале и предел в 30 пар. Настоящий ControlledMedia (rig ``call`` из test_h3_tempo: ear, job stream и cloud events скриптовые, контроллер и провод — продуктовые; часы мировые).
Не гоняется на ноутбуке. Красный: ``tail_guard`` по умолчанию ``off`` (echo_sync/settings.py:54) — на живом канале ``fast.tail`` отсутствует, близнец не заводится, живая гонка не живёт без явного включения; 30 пар не доказаны."""
import time

import pytest

from echo_sync import tail_guard as TG

from answer_kit import call


def until(cond, timeout=3.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.005)
    return False


@pytest.fixture
def live(call):
    """A call with the fast channel on. The tail guard is NOT explicitly enabled: the acceptance says «живая гонка» — it must live by default."""
    def make(**profile):
        return call(**{'fast_text': 'on', **profile})
    return make


def test_the_hedge_is_live_on_the_channel_by_default(live):
    """Acceptance «живая гонка»: the twin must be started on the live channel without the caller passing ``tail_guard='on'``.
    A question silent for HEDGE_AFTER_S gets a twin with the same request."""
    rig = live()
    fast, fake = rig.fast, rig.fake
    assert fast is not None, 'precondition: the fast channel exists'
    result = fast.release(qid='q1', turn='t1', epoch=1, question='Что такое инерция?')
    assert result == 'started', f'release returned {result!r}'
    assert until(lambda: len(fake.runs) > 0, timeout=1.0), 'the job was not started'
    rig.pump(TG.HEDGE_AFTER_S + 0.1)
    fast.poll()
    assert until(lambda: len(fake.runs) >= 2, timeout=1.0), (
        'E61: no twin was started after the silence — the hedge is not live on the channel by default '
        '(tail_guard is off; the race does not live without an explicit opt-in)'
    )


def test_the_default_limit_is_thirty_pairs_not_two(live):
    """Acceptance «30 пар»: the per-call limit of twins is HEDGE_LIMIT (30), not a smaller number.
    The policy constant says 30; the test asks the guard on the live channel how many twins it would allow."""
    rig = live()
    fast = rig.fast
    assert fast is not None
    assert fast.tail is not None, (
        'E61: the tail guard is not on the live channel — the limit of 30 pairs cannot be checked live'
    )
    assert fast.tail.limit == TG.HEDGE_LIMIT == 30, f'the live limit is {fast.tail.limit}, expected 30'
