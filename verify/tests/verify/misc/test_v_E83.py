"""V E83 (backlog row 1274): лекции → папка знаний как материал для подготовки: запись, расшифровка, подтягивание прошлой лекции.

Acceptance: «Лекции → папка знаний как материал для подготовки: запись, расшифровка, подтягивание прошлой лекции».
Что уже построено: папка МАТЕРИАЛЫ с ТЕМА.txt и файлами (echo_sync/materials.py load_folder) — текстовые файлы импортируются как материал звонка, поле «Стиль:» из ТЕМА.txt парсится и доходит до инструкций звонка как «Пожелание к стилю» (content_policy.build_instructions). Чего нет: записи лекций (аудиозапись), расшифровки аудио в текст папки знаний, подтягивания прошлой лекции (load_folder заменяет материал, не хранит и не подтягивает предыдущий), отдельного понятия «преподаватель» (стиль — свободный текст, не привязан к роли учителя).

Drives the REAL load_folder / load_call_context on temporary folders. Not run on the laptop. A red test is a defect card for the missing "pulling the previous lecture" behaviour (the previous material is overwritten and lost).
"""
from pathlib import Path

from echo_sync.materials import load_folder
from echo_sync.content_policy import load_call_context


def test_previous_lecture_is_still_retrievable_after_loading_a_new_one(tmp_path):
    """Acceptance: «подтягивание прошлой лекции» — after a new lecture folder is loaded, the previous
    lecture must still be retrievable as material for preparation (the row: load_folder replaces the
    material, it does not store and does not pull the previous one)."""
    home = tmp_path / 'profile'
    home.mkdir()

    folder = tmp_path / 'A'
    folder.mkdir()
    (folder / 'ТЕМА.txt').write_text('Предмет: Физика\nСтиль: просто', encoding='utf-8')
    (folder / 'лекция1.txt').write_text('Лекция 1: Механика. Сила равна массе на ускорение.', encoding='utf-8')

    load_folder(folder, home)
    ctx_a = load_call_context(home)
    assert 'Механика' in ctx_a.excerpt, f'precondition: the first lecture is loaded as material: {ctx_a.excerpt!r}'

    folder_b = tmp_path / 'B'
    folder_b.mkdir()
    (folder_b / 'ТЕМА.txt').write_text('Предмет: Химия', encoding='utf-8')
    (folder_b / 'лекция2.txt').write_text('Лекция 2: Реакции. Окисление и восстановление.', encoding='utf-8')

    load_folder(folder_b, home)
    ctx_b = load_call_context(home)

    # The current call must still be able to pull the previous lecture (подтягивание прошлой лекции).
    # The product overwrites the material and loses the previous one — the assertion fails on behaviour.
    assert 'Механика' in ctx_b.excerpt, (
        f'the previous lecture (Механика) is lost after loading a new folder; '
        f'подтягивание прошлой лекции не работает: the current excerpt is {ctx_b.excerpt!r}'
    )


def test_style_is_tied_to_a_teacher_role_not_just_free_text(tmp_path):
    """Acceptance: «подстройка под стиль преподавателя» — the style from ТЕМА.txt must be tied to a teacher
    role (a «Преподаватель:» label), not be just free text. The product has no teacher concept: the style
    is a free-text field with no link to a teacher."""
    home = tmp_path / 'profile'
    home.mkdir()

    folder = tmp_path / 'A'
    folder.mkdir()
    (folder / 'ТЕМА.txt').write_text('Предмет: Физика\nПреподаватель: Иванов\nСтиль: просто', encoding='utf-8')
    (folder / 'лекция1.txt').write_text('Лекция 1: Механика.', encoding='utf-8')

    load_folder(folder, home)
    ctx = load_call_context(home)

    # The call context must carry the teacher's name alongside the style (a teacher concept exists).
    # Currently «Преподаватель:» is treated as a plain line, not a labelled field, and is lost.
    assert ctx.subject == 'Физика' and getattr(ctx, 'teacher', '') == 'Иванов', (
        f'the "Преподаватель" label is not parsed as a teacher role: subject={ctx.subject!r}'
    )
