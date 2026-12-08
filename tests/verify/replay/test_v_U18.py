"""U18: режим слушания/записи — реплей хвостов через ControlledMedia при record_mode=earned даёт 0 ложных подсказок.

Строка бэклога: «Режим слушания/записи: ⟦слова владельца⟧ без ложных подсказок». Закрывает хвосты, 589 отказов 20:29.
Приёмка («Готово, когда»): «реплей хвостов: ложных подсказок 0».

Сцена хвоста 20:29 (звонок владельца h29: длинный монолог, в котором открывается вопрос, и старый ответ
приходит снова) гоняется через настоящий ControlledMedia (риг ``repeat_scenes.make_rig`` — тот же настоящий
ControlledMedia/NativeMediaSocket/ShadowEar/FastText на инжектированных часах, что и остальные реплей-тесты)
с ``record_mode='earned'``: ложных подсказок должно быть 0.

Тест гонит НАСТОЯЩИЙ ControlledMedia (риг ``repeat_scenes.make_rig`` с ``record_mode='earned'``
и ``dictation_cycle='on'`` — настоящий ControlledMedia на инжектированных часах) и проверяет ПОВЕДЕНИЕ
из приёмки:

1) ``record_mode='earned'`` доходит до контроллера: ``rig.c.settings['record_mode'] == 'earned'``
   и ``record_engage_k`` разрешён (не None) — иначе запись не включается, кап не поднимается,
   и реплей хвостов не проверяет поведение earned-режима;
2) реплей хвостовой сцены R07 «stumble_silent» (спотыкание на слове → помощь с того же слова →
   молчание: система должна снова подсказать с того же слова, а не целое) при ``record_mode='earned'``
   не даёт ложных подсказок: ``silence_whole == 0`` (целое вместо хвоста после молчания — ложная
   подсказка: говорит владельцу слово, которое он не говорил);
3) у ``repeat_scenes`` есть точка входа ``replay_tails`` — функция, которая принимает флаги
   (включая ``record_mode='earned'``) и возвращает доску с ложными подсказками — чтобы реплей
   хвостов можно было гонять вне теста (контракт, мета-агент).

Красный: ``record_engage_k`` не доходит до контроллера (его нет в HOST_PASSES/CONTROLLER_KEYS,
в ``rig.c.settings`` он None — запись никогда не включается), ``silence_whole`` для stumble_silent
> 0 (система подсказывает целое вместо хвоста после молчания), и ``replay_tails`` в
``repeat_scenes`` отсутствует — все assert'ы падают на AssertionError.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tests'))
sys.path.insert(0, str(ROOT))

from tools.replay import repeat_scenes as R                               # noqa: E402


def test_record_mode_earned_reaches_the_controller():
    """'готово, когда': record_mode='earned' доходит до контроллера, и record_engage_k разрешён.
    Риг ``make_rig`` строит настоящий ControlledMedia; флаги профиля должны доходить до
    ``rig.c.settings`` — иначе запись не включается, кап не поднимается, и реплей хвостов
    не проверяет поведение earned-режима. Красный: ``record_engage_k`` не в HOST_PASSES —
    в контроллере None, запись никогда не включается."""
    rig = R.make_rig({'record_mode': 'earned', 'dictation_cycle': 'on', 'cycle_max_repeats': 15})
    try:
        assert rig.c.settings.get('record_mode') == 'earned', (
            f"record_mode не дошёл до контроллера: {rig.c.settings.get('record_mode')!r}"
        )
        engage_k = rig.c.settings.get('record_engage_k')
        assert engage_k is not None and engage_k >= 1, (
            f"record_engage_k не дошёл до контроллера (None — запись никогда не включится): {engage_k!r}"
        )
    finally:
        rig.close()
        rig._mp.undo()


def test_replay_tails_stumble_silent_has_zero_false_prompts():
    """'готово, когда': реплей хвостовой сцены stumble_silent при record_mode='earned' — ложных подсказок 0.
    Сцена R07 «спотыкание и молчание»: владелец споткнулся на слове → система подсказала хвост с того же
    слова → молчание → система должна снова подсказать с того же слова. Если после молчания звучит целое
    (silence_whole), это ложная подсказка: система говорит владельцу слово, которое он не говорил.
    Красный: record_engage_k не доходит до контроллера, кап не поднимается, silence_whole > 0."""
    flags = {'record_mode': 'earned', 'dictation_cycle': 'on', 'cycle_max_repeats': 15, 'max_auto_repeats': 3}
    board = R.scene(flags, ['stumble_silent'], rounds=2, name='tail_stumble_silent')
    false_prompts = board.n['silence_whole']
    assert false_prompts == 0, (
        f'реплей хвоста stumble_silent при record_mode=earned дал {false_prompts} ложных подсказок '
        f'(silence_whole={board.n["silence_whole"]} из {board.n["silences"]} молчаний): {board.episodes[:3]}'
    )


def test_repeat_scenes_has_a_replay_tails_entry_point():
    """'готово, когда': у repeat_scenes есть точка входа ``replay_tails`` — функция, которая принимает
    флаги (включая record_mode='earned') и возвращает доску с ложными подсказками, чтобы реплей
    хвостов можно было гонять вне теста (контракт, мета-агент). Красный: такой функции нет."""
    assert hasattr(R, 'replay_tails'), (
        'tools.replay.repeat_scenes не имеет replay_tails: реплей хвостов нельзя прогнать вне теста'
    )
    flags = {'record_mode': 'earned', 'dictation_cycle': 'on'}
    board = R.replay_tails(flags)
    false_prompts = board.n['silence_whole'] + board.n['false_steps'] + board.n['wrong_help']
    assert false_prompts == 0, (
        f'replay_tails дал {false_prompts} ложных подсказок: {board.episodes[:3]}'
    )
