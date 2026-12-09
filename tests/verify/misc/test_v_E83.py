
from echo_sync.materials import load_folder
from echo_sync.content_policy import load_call_context


def test_previous_lecture_remains_available_after_loading_new_folder(tmp_path):
    """
    Acceptance: 'подтягивание прошлой лекции' (pulling the previous lecture).
    Loading a new knowledge folder must not erase the previous lecture: the call
    context should still present the earlier material together with the new one.
    """
    home = tmp_path / 'profile'
    home.mkdir()

    folder_a = tmp_path / 'folder_a'
    folder_a.mkdir()
    (folder_a / 'ТЕМА.txt').write_text('Предмет: Физика', encoding='utf-8')
    (folder_a / 'лекция1.txt').write_text('Первая лекция: механика. Скорость и ускорение.', encoding='utf-8')

    load_folder(folder_a, home)
    ctx_a = load_call_context(home)
    assert 'Первая лекция' in ctx_a.excerpt, f'первая лекция не видна после загрузки: {ctx_a.excerpt!r}'

    folder_b = tmp_path / 'folder_b'
    folder_b.mkdir()
    (folder_b / 'ТЕМА.txt').write_text('Предмет: Химия', encoding='utf-8')
    (folder_b / 'лекция2.txt').write_text('Вторая лекция: реакции. Окисление и восстановление.', encoding='utf-8')

    load_folder(folder_b, home)
    ctx_b = load_call_context(home)

    # The current call must still be able to pull the previous lecture.
    assert 'Первая лекция' in ctx_b.excerpt, (
        f'прошлая лекция потеряна после загрузки новой папки: {ctx_b.excerpt!r}'
    )
    assert 'Вторая лекция' in ctx_b.excerpt, (
        f'новая лекция не видна после загрузки: {ctx_b.excerpt!r}'
    )
