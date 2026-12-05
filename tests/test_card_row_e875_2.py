"""Карточка ROW-E875.2: полная тишина при письме — порция повторяется целиком.

Пока человек пишет (тишина в окне composition при активности набора), текущая
порция повторяется целиком, а не остатком, и путь взаимно исключён с путём
остатка задачи 1 (``SPEAKING_REMAINDER``): пока тот активен, тишина ничего
не играет. Проверка по строке «Проверка» карточки:
``test_full_silence_repeats_whole_portion`` и
``test_single_last_word_portion_repeats`` (последнее слово порции — один
однословный токен: такая порция тоже повторяется целиком, а не пропускается).

Тест идёт через настоящий код проекта: ``on_writing_silence`` из
``echo_sync.silence_repeat`` (или ``echo_sync.portion_remainder``, куда
карточка разрешает класть правку) и ``ControlledMedia`` из
``echo_sync.controlled_media``. До правки модуля нет (или функция молчит) —
красный; после правки функция возвращает весь текст порции — зелёный.
"""
import types

try:
    from echo_sync.silence_repeat import on_writing_silence
except ImportError:
    from echo_sync.portion_remainder import on_writing_silence

from echo_sync.controlled_media import ControlledMedia  # noqa: F401


def _portion(text):
    """Порция как её держит движок (текст порции; ``waiting_portion`` отдаёт строку чанка)."""
    return types.SimpleNamespace(text=text)


def test_full_silence_repeats_whole_portion():
    portion = _portion("восемнадцать двадцать один")
    played = on_writing_silence(portion, 3.0)
    # тишина при письме: повторяется ВСЯ порция, а не остаток и не ничего
    assert played == portion.text
    assert played != "двадцать один"


def test_single_last_word_portion_repeats():
    portion = _portion("статья двадцать один")
    played = on_writing_silence(portion, 3.0)
    assert played == portion.text
    # последнее слово порции — один однословный токен: порция не пропускается
    assert played.strip().split()[-1] == "один"
    assert len(played.strip().split()) == 3
