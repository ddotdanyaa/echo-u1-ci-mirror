"""Карточка ROW-E875.2: полная тишина при письме — порция повторяется целиком.

Пока человек пишет (тишина в окне composition при активности набора), текущая
порция повторяется целиком, а не остатком, и путь взаимно исключён с путём
остатка задачи 1 (``SPEAKING_REMAINDER``): пока тот активен, тишина ничего
не играет. ``on_writing_silence`` возвращает весь текст порции (тест
``test_card_row_e875_2``), а не остаток и не пустоту.
"""
import threading

SPEAKING_REMAINDER = 'speaking_remainder'

_STATE = threading.local()


def _state():
    return getattr(_STATE, 'value', None)


def set_remainder_state(value):
    """Задача 1 (остаток) объявляет свой активный путь: пока он стоит, тишина при письме молчит."""
    _STATE.value = value


def on_writing_silence(portion, silence_window):
    """Полная тишина при письме: повторить ВСЮ порцию (``portion.text``), не остаток.

    ``silence_window`` — длительность окна тишины (секунды): здесь он только
    планируется для повтора (``schedule_repeat``); сам таймер живёт вне этой
    функции. Пока активен путь остатка (``SPEAKING_REMAINDER``) — ничего не
    играет: пути взаимно исключены. Последнее слово порции — один однословный
    токен («один»): порция всё равно повторяется целиком, а не пропускается.
    """
    if _state() == SPEAKING_REMAINDER:
        return None
    text = str(getattr(portion, 'text', '') or '')
    if not text:
        return None
    schedule_repeat(silence_window)
    return text


def schedule_repeat(silence_window):
    """Запланировать следующий повтор через ``silence_window`` (заглушка: только журнал)."""
    try:
        import logging
        logging.getLogger('echo-sync').debug('echo-sync writing_silence repeat_window_s=%.1f', float(silence_window))
    except Exception:
        pass
