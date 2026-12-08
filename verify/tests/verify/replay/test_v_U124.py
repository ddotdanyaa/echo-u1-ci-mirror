"""U124: собрать уже пойманные ошибки в инструкции голосового режима и подключить правила к коду реплея.

Строка бэклога: «Собрать уже пойманные ошибки в инструкции голосового режима («как GPT-Live, только с настроенными инструкциями, дособрать воедино», 13.11 вечером). Дополняет U66, Р-59».

Приёмка («Готово, когда»):
1) файл 30 инструкций готов (rows_0612/U124_voice_instructions.md);
2) реплей до/после ничего не измерит, пока правила не подключены к коду (U66/Р-59);
3) файл из 30 инструкций с привязкой к ID или звонку готов (rows_0612/U124.md);
4) реплей без подключения правил к коду ничего не покажет: сначала карточки правил.

Тест гонит НАСТОЯЩИЙ стенд (``tools.replay.stand.run`` — настоящий ControlledMedia) и проверяет
ПОВЕДЕНИЕ из приёмки:

1) когда ``ECHO_VOICE_INSTRUCTIONS`` указывает на файл инструкций (каждая строка — правило с привязкой
   к ID или звонку), стенд после прогона должен сообщить нарушения этих инструкций — тег ``'VI'`` в
   ``out.violations``. Красный: стенд не читает переменную и не проверяет правила — 'VI' нет;
2) каждое нарушение VI должно нести в тексте id инструкции, которую оно нарушило (привязка к ID —
   «каждая строка привязана к пойманной ошибке (ID или звонок)»). Красный: без проверки правил
   нет ни одного VI-нарушения с привязкой;
3) у стенда есть точка входа, принимающая список инструкций напрямую: ``S.check`` должен принимать
   ``voice_instructions`` — список строк-правил — и сообщать нарушения 'VI' в результате.
   Красный: ``check`` не принимает ``voice_instructions`` (нет такого параметра в сигнатуре)
   или не возвращает VI-нарушений — assert падает на AssertionError.

Все assert'ы падают на AssertionError.
"""
import inspect
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tests'))
sys.path.insert(0, str(ROOT))

from tools.replay import stand as S                                           # noqa: E402


def test_the_stand_loads_voice_instructions_from_env_and_reports_violations(tmp_path, monkeypatch):
    """'готово, когда': реплей подключает правила голосового режима к коду.
    Когда ``ECHO_VOICE_INSTRUCTIONS`` указывает на файл инструкций (каждая строка — правило с привязкой
    к ID или звонку), стенд после прогона должен сообщить нарушения этих инструкций (тег ``'VI'``)
    в ``out.violations``. Красный: стенд не читает переменную и не проверяет правила — 'VI' нет."""
    instructions = tmp_path / "U124_voice_instructions.md"
    instructions.write_text(
        "U124: не говори 'мм' после вопроса\n"
        "U124: отвечай на последний вопрос, не на прошлый\n"
        "U124: не повторяй вопрос пользователя вслух\n"
        "U66: не перебивай пользователя\n"
        "P59: держи паузу после вопроса\n",
        encoding='utf-8'
    )
    monkeypatch.setenv('ECHO_VOICE_INSTRUCTIONS', str(instructions))
    out = S.run(0, length=0.3)
    try:
        vi = [v for v in out.violations if v[0] == 'VI']
        assert vi, (
            f'стенд не сообщил ни одного нарушения голосовых инструкций (VI), '
            f'хотя ECHO_VOICE_INSTRUCTIONS={instructions}: violations={out.violations}'
        )
    finally:
        if hasattr(out, 'close'):
            out.close()


def test_each_voice_instruction_violation_names_the_bound_id(tmp_path, monkeypatch):
    """'готово, когда': каждая строка инструкций привязана к пойманной ошибке (ID или звонок).
    Нарушение VI должно нести в тексте id инструкции, которую оно нарушило (например 'U124', 'U66').
    Красный: без проверки правил в стенде нет ни одного VI-нарушения с привязкой к ID."""
    instructions = tmp_path / "U124.md"
    instructions.write_text(
        "U124: не говори 'мм' после вопроса\n"
        "U66: не перебивай пользователя\n"
        "P59: держи паузу после вопроса\n",
        encoding='utf-8'
    )
    monkeypatch.setenv('ECHO_VOICE_INSTRUCTIONS', str(instructions))
    out = S.run(1, length=0.3)
    try:
        vi_with_id = [v for v in out.violations if v[0] == 'VI' and ('U124' in v[2] or 'U66' in v[2] or 'P59' in v[2])]
        assert vi_with_id, (
            f'нет нарушения VI с привязкой к ID (U124/U66/P59), хотя инструкции с этими ID были заданы: '
            f'violations={out.violations}'
        )
    finally:
        if hasattr(out, 'close'):
            out.close()


def test_the_stand_accepts_voice_instructions_as_argument_not_only_env(tmp_path):
    """'готово, когда': у стенда есть точка входа, принимающая список инструкций напрямую.
    ``S.check`` должен принимать ``voice_instructions`` — список строк-правил —
    и сообщать нарушения 'VI' в результате. Красный: ``check`` не имеет параметра ``voice_instructions``
    в сигнатуре или не возвращает VI-нарушений — assert падает на AssertionError."""
    rules = ["U124: не говори 'мм' после вопроса", "U66: не перебивай пользователя"]
    out = S.run(2, length=0.3)
    try:
        params = inspect.signature(S.check).parameters
        assert 'voice_instructions' in params, (
            f'S.check не принимает voice_instructions как аргумент: параметры {list(params)}'
        )
        extra = S.check(out, voice_instructions=rules)
        vi = [v for v in extra if v[0] == 'VI']
        assert vi, (
            f'S.check не вернул VI-нарушений при явно переданных voice_instructions={rules}: got {extra}'
        )
    finally:
        if hasattr(out, 'close'):
            out.close()
