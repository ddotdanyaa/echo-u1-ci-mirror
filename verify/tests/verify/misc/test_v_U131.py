"""V U131 (backlog row 1788): сбор задач из каждого сообщения владельца — скрипт плюс Haiku выписывают задачи, считают повторы и связывают с U-ID; автоподъём приоритета при повторе ≥3, сверка сообщений и U-ID.

Приёмка: «Добавить автоподъём приоритета при повторе ≥3, прогнать сверку сообщений и U-ID». Состояние строки: «повтор ≥3 поднимает приоритет» не делали; цепочка w5/I11 (tools/backlog_register --chain, tools/id_query --commits, echo_sync/chain_acceptance) сопоставляет сообщения и ID, но verify_correspondence в chain_acceptance — заглушка (всегда True), а подъёма приоритета при повторе в коде нет.

Тест гонит НАСТОЯЩИЙ модуль ``echo_sync.chain_acceptance`` (тот самый, что приёмка называет «сверка сообщений и U-ID»): вызывает ``verify_correspondence`` с требованиями без проверяемой связи и ``main`` с теми же требованиями при живом регистре. Проверяет поведение из приёмки: сверка обязана отвергнуть требования без verifiable-связи (вернуть False / main обязан вернуть ненулевой код), а модуль обязан нести функцию автоподъёма приоритета при повторе ≥3 (возвращает P0 при repeat ≥3).

Красный на текущем коде: ``verify_correspondence`` всегда возвращает True (заглушка, не сверка), ``main`` возвращает 0 даже для требований без связи, и функции автоподъёма приоритета в модуле нет. Падает на assert поведения (AssertionError), не на импорте/фикстуре; заглушек пропуска нет.
"""
import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / '..' / 'one'))
from echo_sync import chain_acceptance as ca


REQS_NO_LINK = ['r5/I11.md', 'some-owner-message']  # plain strings: no verifiable attribute, no correspondence


def test_verify_correspondence_rejects_reqs_without_a_verifiable_link():
    """Приёмка: «сверка сообщений и U-ID» — verify_correspondence обязана отвергнуть требования,
    у которых нет проверяемой связи (verifiable). Поведение: сверка возвращает False. На базе
    ``verify_correspondence`` — заглушка, всегда True: сверка не прогоняется."""
    result = ca.verify_correspondence(REQS_NO_LINK)
    assert result is False, f'сверка обязана отвергнуть требования без verifiable-связи (вернуть False), а вернула {result!r}'


def test_main_exits_nonzero_when_correspondence_fails(tmp_path, monkeypatch):
    """Приёмка: «прогнать сверку» — main() обязан вернуть ненулевой код, когда verify_correspondence
    отвергает требования. Регистр с состоянием [sync17.11] подготавливается (иначе main падает
    на отсутствии записи, а не на сверке); требования — без verifiable-связи."""
    monkeypatch.setattr(ca, '_read_register_entry', lambda root=None: {'state': 'внесено, ждёт облачного прогона', 'commit': 'd4d89428', 'w5': 'w5/I11'})
    # cloud trigger path: don't let it write to the real repo
    monkeypatch.setattr(ca, '_emit_cloud_trigger', lambda root=None, payload='': Path(os.getcwd()) / 'tmp' / 'artifacts' / 'cloud-trigger')

    exit_code = ca.main(REQS_NO_LINK)
    assert exit_code != 0, f'main обязан вернуть ненулевой код, когда сверка отвергает требования без связи, а вернул {exit_code}'


def test_auto_priority_boost_at_repeat_3_exists_and_returns_P0():
    """Приёмка: «автоподъём приоритета при повторе ≥3» — модуль chain_acceptance обязан нести функцию
    автоподъёма приоритета: при repeat ≥3 приоритет становится P0. Проверяется поведение: вызов с
    repeat=3 даёт 'P0', repeat=2 — не P0. На базе функции нет вовсе."""
    boost = getattr(ca, 'boost_priority_at_repeat', None)
    assert boost is not None, 'в chain_acceptance нет функции автоподъёма приоритета при повторе ≥3 (boost_priority_at_repeat)'
    assert boost(3) == 'P0', f'при repeat=3 автоподъём обязан дать P0, а вернул {boost(3)!r}'
    assert boost(2) != 'P0', f'при repeat=2 автоподъём не должен поднимать до P0, а вернул {boost(2)!r}'
