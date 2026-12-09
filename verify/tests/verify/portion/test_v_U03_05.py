"""V U03-05 (строка бэклога 1904, этап «А учёт»): замер схем агентов 1-6-6 и 2-3-2 против одного вызова.

Приёмка: «исход в карте, проверка по таблице U04». То, что из приёмки реально проверяется кодом: профиль, называющий схему
агента (``agent_schema``), обязан сохранить её в разрешённой карте настроек (``settings.resolve``), а не выбросить как
неизвестный ключ; значение проверяется по таблице допускаемых значений (пустая строка, ``1-6-6``, ``2-3-2``).
Тест гоняет настоящий ``resolve`` из ``echo_sync/settings.py`` — функцию, которой хост обрабатывает профиль звонка.
Красный на assert поведения: сейчас ``resolve`` не знает ключа ``agent_schema`` и предупреждает «unknown key 'agent_schema' ignored».
Не гоняется на ноутбуке.
"""
from echo_sync.settings import resolve


def test_v_U03_05_agent_schema_survives_resolve_and_is_checked_against_the_table():
    """A profile naming an agent_schema keeps it in the resolved settings map (исход в карте); a value outside the table
    falls back to the default (проверка по таблице)."""
    assert resolve({'agent_schema': '1-6-6'}).get('agent_schema') == '1-6-6', (
        'resolve must keep agent_schema in the settings map, not drop it: ' + repr(resolve({'agent_schema': '1-6-6'}).get('agent_schema'))
    )
    assert resolve({'agent_schema': '2-3-2'}).get('agent_schema') == '2-3-2', (
        'resolve must keep the second schema 2-3-2: ' + repr(resolve({'agent_schema': '2-3-2'}).get('agent_schema'))
    )
    assert resolve({'agent_schema': '9-9-9'}).get('agent_schema') != '9-9-9', (
        'a schema outside the table must fall back to the default, not be kept'
    )
