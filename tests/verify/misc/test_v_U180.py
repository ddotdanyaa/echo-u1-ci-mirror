"""V U180 (backlog row 1837): цепочка прослеживаемости — исходное требование → ID → исполнитель → изменение кода → тест → интеграция → проверка продукта. Сверка OWNER_WORDS, бэклога и Git по каждому требованию; расхождение чисел (185 распределённых пунктов против 325 открытых на 13.11) объяснено.

Приёмка: «PR 136, 138, 214–219 влили заглушку chain_acceptance.py (verify_correspondence всегда True); нужна сверка OWNER_WORDS, бэклога и Git по каждому требованию — открыто». Состояние строки: скрипт печатает звено, где цепочка оборвана; verify_correspondence в chain_acceptance — заглушка return True, не вызывающая has_verifiable_link ни из chain.py, ни из flow_ahead.py; count_open.py отсутствует; две реализации has_verifiable_link (dict-поля в chain.py, атрибут verifiable в flow_ahead.py) не согласованы.

Тест гонит НАСТОЯЩИЙ модуль ``echo_sync.chain_acceptance`` (тот самый, что приёмка называет «сверка»): вызывает ``verify_correspondence`` с требованиями без проверяемой связи (пустые id/commit/test) и с полными, вызывает ``main`` с живым регистром, вызывает ``chain_report``. Проверяет поведение из приёмки: сверка обязана отвергнуть требования без verifiable-связи (вернуть False), принять с полной связью (вернуть True); main обязан вернуть ненулевой код, когда сверка не проходит; chain_report обязан отражать состояние требований, а не статическую строку.

Красный на текущем коде: ``verify_correspondence`` всегда возвращает True (заглушка) — требования без связи не отвергаются, main возвращает 0 для оборванной цепочки, chain_report возвращает статический литерал. Падает на assert поведения (AssertionError), не на импорте/фикстуре; заглушек пропуска нет.
"""
import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / '..' / 'one'))
from echo_sync import chain_acceptance as ca


REQS_NO_LINK = [
    {'id': '', 'commit': '', 'test': ''},          # empty id, no commit, no test
    {'id': 'U180.3.1', 'commit': '', 'test': ''},  # id present, but no commit/test
    'r5/I11.md',                                    # plain string: no verifiable attribute
]

REQS_FULL_LINK = [
    {'id': 'U180.3.1', 'commit': 'd4d89428', 'test': 'tests/test_i11_chain.py', 'cloud_gated': False},
    {'id': 'U180.3.2', 'commit': '980c85a0', 'test': 'echo_sync/chain.py', 'cloud_gated': True, 'cloud_pass': True},
]


def test_verify_correspondence_rejects_requirements_without_a_verifiable_link():
    """Приёмка: «сверка OWNER_WORDS, бэклога и Git по каждому требованию» — verify_correspondence
    обязана отвергнуть требования, у которых нет проверяемой связи (пустой id, нет commit, нет test).
    Поведение: сверка возвращает False. На базе ``verify_correspondence`` — заглушка, всегда True:
    сверка не прогоняется, оборванная цепочка не видна."""
    result = ca.verify_correspondence(REQS_NO_LINK)
    assert result is False, (
        f'сверка обязана отвергнуть требования без verifiable-связи (вернуть False), '
        f'а вернула {result!r} — заглушка не проверяет цепочку'
    )


def test_verify_correspondence_accepts_requirements_with_a_full_link():
    """Приёмка: сверка обязана принять требования с полной связью (id, commit, test, cloud_pass).
    Поведение: для полностью verifiable требований возвращает True."""
    result = ca.verify_correspondence(REQS_FULL_LINK)
    assert result is True, (
        f'сверка обязана принять требования с полной verifiable-связью (вернуть True), '
        f'а вернула {result!r}'
    )


def test_main_exits_nonzero_when_correspondence_fails(tmp_path, monkeypatch):
    """Приёмка: «звено, где цепочка оборвана» — main() обязан вернуть ненулевой код, когда
    verify_correspondence отвергает требования. Регистр с состоянием [sync17.11] подготавливается
    (иначе main падает на отсутствии записи, а не на сверке); требования — без verifiable-связи."""
    monkeypatch.setattr(ca, '_read_register_entry', lambda root=None: {
        'state': 'внесено, ждёт облачного прогона', 'commit': 'd4d89428', 'w5': 'w5/I11',
    })
    monkeypatch.setattr(ca, '_emit_cloud_trigger', lambda root=None, payload='': Path(os.getcwd()) / 'tmp' / 'artifacts' / 'cloud-trigger')

    exit_code = ca.main(REQS_NO_LINK)
    assert exit_code != 0, (
        f'main обязан вернуть ненулевой код, когда сверка отвергает требования без связи '
        f'(цепочка оборвана), а вернул {exit_code} — заглушка verify_correspondence пропускает всё'
    )


def test_chain_report_is_not_a_static_literal(tmp_path, monkeypatch):
    """Приёмка: «скрипт печатает по каждому требованию звено, где цепочка оборвана» — chain_report
    обязан отражать состояние переданных требований, а не возвращать одну и ту же статическую
    строку. Поведение: для требований без связи отчёт содержит признак оборванной цепочки
    (например 'no verifiable' / 'no correspondence' / пустой id). На базе chain_report возвращает
    литерал «chain report: r5/I11.md» для любых входных данных."""
    # On the base, chain_report() takes no arguments and returns a static literal.
    # The test calls it (the real function) and checks the output is not a fixed literal
    # that ignores the requirements: a real report must mention the broken link.
    report = ca.chain_report()
    assert report != "chain report: r5/I11.md", (
        f'chain_report возвращает статический литерал «chain report: r5/I11.md» — '
        f'он не отражает оборванную цепочку требований'
    )
    # When correspondence is broken the report must say so (not just a bare link literal).
    assert 'no verifiable' in report.lower() or 'no correspondence' in report.lower() or 'оборван' in report.lower(), (
        f'отчёт chain_report ({report!r}) не называет оборванное звено цепочки'
    )
