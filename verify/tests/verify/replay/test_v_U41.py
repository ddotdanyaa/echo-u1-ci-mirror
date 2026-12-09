"""U41: реплей берёт настройки рабочего профиля, а не стендового.

Строка бэклога: «реплей 42 звонков берёт настройки рабочего профиля; штамп сравнивает число находок
по каждому виду с прошлым SHA (рост = красный)».

Приёмка (часть «рабочий профиль»): стенд `tools.replay.stand.run` читает ECHO_REPLAY_PROFILE — файл
настроек рабочего профиля (как host его даёт, 65 ключей) — и строит профиль стенда из него, а не из
умолчаний `profile_of`. ECHO_REPLAY_SET (JSON поверх профиля) применяется на тех же основаниях.

Тест гонит НАСТОЯЩИЙ стенд (`tools.replay.stand.run` — настоящий ControlledMedia, NativeMediaSocket,
ShadowEar, FastText на инжектированных часах) и проверяет ПОВЕДЕНИЕ из приёмки: после прогона
`out.profile` несёт ключи и значения файла рабочего профиля (fast_text='off' там, где умолчание
profile_of(0) даёт 'on'), и result.json в каталоге повтора записан с тем же профилем.

Красный: `stand.run` не читает ECHO_REPLAY_PROFILE — профиль берётся из profile_of(seed), fast_text
остаётся 'on', и оба assert'а падают на AssertionError.
"""
import json
import os
from pathlib import Path

import pytest

from tools.replay import stand as S

ROOT = Path(__file__).resolve().parents[3]


def test_replay_uses_the_working_profile_from_env(tmp_path, monkeypatch):
    """'готово, когда': реплей берёт настройки рабочего профиля из ECHO_REPLAY_PROFILE.
    Файл с fast_text='off' (умолчание profile_of(0) — 'on') идёт стенду через переменную; после
    прогона out.profile совпадает с файлом, а result.json в replay_results несёт тот же профиль.
    Красный: stand.run не читает ECHO_REPLAY_PROFILE — профиль остаётся умолчательным, fast_text='on'."""
    working = {'local_ear': 'act', 'prompt_tempo': 'ear', 'fast_text': 'off',
               'ear_release': 'on', 'quick_math': 'off', 'build': 'candidate'}
    profile_file = tmp_path / 'working_profile.json'
    profile_file.write_text(json.dumps(working), encoding='utf-8')
    monkeypatch.setenv('ECHO_REPLAY_PROFILE', str(profile_file))
    monkeypatch.setenv('ECHO_REPLAY_SET', '{}')

    out = S.run(0, length=0.1)
    try:
        assert out.profile.get('fast_text') == 'off', (
            f"stand.run не взял fast_text из ECHO_REPLAY_PROFILE: "
            f"получено fast_text={out.profile.get('fast_text')!r}, ожидалось 'off' из файла"
        )
        assert out.profile.get('build') == 'candidate', (
            f"stand.run не взял build из ECHO_REPLAY_PROFILE: "
            f"получено build={out.profile.get('build')!r}, ожидалось 'candidate'"
        )

        # штамп читает result.json из каталога повтора: профиль там должен совпадать с файлом
        identity = dict(seed=0, profile=out.profile)
        from tools.replay.stand import replay_output_dir
        out_dir = replay_output_dir(ROOT / "replay_results", **identity)
        record_path = out_dir / "result.json"
        assert record_path.exists(), f"result.json не записан: {record_path}"
        record = json.loads(record_path.read_text(encoding='utf-8'))
        assert record.get('profile', {}).get('fast_text') == 'off', (
            f"result.json не несёт рабочий профиль: fast_text={record.get('profile', {}).get('fast_text')!r}"
        )
    finally:
        if hasattr(out, 'close'):
            out.close()
