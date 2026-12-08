"""fac-170: Правка узла станка принимается только после того, как застрявшая партия задач реально прошла этот узел до закрытия строки (не по зелёным тестам).

Узел станка — сторож ``echo_sync.tail_guard.TailGuard.decide``: он обязан снять зависший запуск (cancel),
даже когда полных успешных прогонов ещё нет и медиана не посчитана (``first_at`` пуст — ни одного слова
от облачного канала), иначе «застрявшая партия задач» висит в очереди до закрытия строки и узел её не
пропускает. Приёмка: зависший in_progress/queued запуск при пустой медиане всё равно получает действие
cancel (и refuse при повторе — честный отказ «Ответа пока нет»), а не молча игнорируется.
Тест гоняет НАСТОЯЩУЮ чистую функцию ``TailGuard.decide`` (тот самый узел станка), проверяет ПОВЕДЕНИЕ:
зависший запуск снимается с узла, а не «тест зелёный». КРАСНЫЙ сейчас: ``first_at`` пуст -> действия
пустые (только hedge, без cancel), застрявшая партия не проходит узел."""
from echo_sync.tail_guard import TailGuard, Seen


def _hung(number=1, started_ago=5.0, twin=False):
    now = 1000.0
    return Seen(number, now - started_ago, None, None, twin)


def test_a_hung_run_with_no_median_is_still_cancelled_when_the_twin_is_dispatched():
    """Приёмка: «застрявшая партия задач реально прошла этот узел». Зависший запуск (first_at пуст, медианы нет)
    при запуске близнеца (hedge) обязан получить и cancel — иначе оригинал висит, партия застревает.
    КРАСНЫЙ сейчас: decide возвращает только ('hedge', n), cancel нет, застрявшая партия не проходит узел."""
    now = 1000.0
    jobs = [_hung(1, started_ago=5.0)]
    guard = TailGuard()
    out = guard.decide(now, jobs)
    hedges = [a for a in out if a[0] == 'hedge']
    cancels = [a for a in out if a[0] == 'cancel' and a[1] == 1]
    assert hedges, f'precondition: the twin must be dispatched for a hung run; got {out}'
    assert cancels, (
        f'a hung run with no median must still be cancelled when the twin is dispatched (the stuck batch must pass the node); '
        f'got actions={out}'
    )


def test_a_hung_run_with_no_median_gets_refuse_on_repeat():
    """Приёмка: при повторе (близнец не ответил) зависший запуск получает refuse — честный отказ, партия прошла узел."""
    now = 1000.0
    guard = TailGuard()
    # первый вызов: запускаем близнеца
    guard.decide(now, [_hung(1, started_ago=5.0)])
    # повтор через 9 с: близнец так и не ответил (first_at пуст), облачный канал молчит
    out = guard.decide(now + 9.0, [_hung(1, started_ago=14.0)])
    refuses = [a for a in out if a[0] == 'refuse']
    assert refuses, (
        f'a hung run with no median must get refuse on repeat (the stuck batch must pass the node as an honest refusal); '
        f'got actions={out}'
    )


def test_a_hung_run_with_no_median_is_not_ignored_when_a_twin_is_already_present():
    """Приёмка: не только первый запуск, но и повторный вызов с уже существующим близнецом должен дать действие
    (cancel для оригинала или expire), а не пустой список — иначе партия стоит в очереди узла."""
    now = 1000.0
    guard = TailGuard()
    guard.decide(now, [_hung(1, started_ago=5.0)])  # первый вызов: близнец запущен
    # второй вызов: близнец есть (twin=True), оба без текста
    jobs = [Seen(1, now - 6.0, None, None, False), Seen(2, now - 1.0, None, None, True)]
    out = guard.decide(now + 1.0, jobs)
    assert out, (
        f'a repeat call with a present twin must still act on the hung batch (cancel/expire the original); got actions={out}'
    )


def test_a_run_that_is_not_hung_with_no_median_gets_no_cancel():
    """Контроль: короткий запуск (0.1 с) без медианы не должен сниматься — иначе сторож убивает здоровые прогоны."""
    now = 1000.0
    jobs = [Seen(1, now - 0.1, None, None, False)]
    guard = TailGuard()
    out = guard.decide(now, jobs)
    cancels = [a for a in out if a[0] == 'cancel']
    assert not cancels, f'a run that is not hung must not be cancelled; got actions={out}'
