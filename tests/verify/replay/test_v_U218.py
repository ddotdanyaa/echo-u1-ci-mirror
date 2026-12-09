"""U218: сравнить кандидата с прежней версией на одном SHA, а не новая волна по владельцам.

Строка бэклога: «Следующий этап — сравнить кандидата с прежней версией на одном SHA, а не новая волна по владельцам.
Порядок: (1) свести текущую волну и записать SHA; (2) известные сбои воспроизвести на старой и новой сборке
с одинаковыми входами: исправлено / осталось / новое; (3) весь архив реплеев в облаке; (4) живой звонок через
Conduit на том же SHA; (5) архитектуру чинить только по …»

Приёмка («Готово, когда»): «по replay14 старая 8935360a и новая cb99bbe6 совпали 14 из 14 по cues и into_speech
(run 47663822157); нет таблицы по известным сбоям и живого звонка на одном SHA».

Тест гонит НАСТОЯЩИЙ стенд и настоящие модули echo_sync / tools.replay (разрешённые пути echo_sync/, tools/):

1) ``echo_sync.row_status.update`` с ключом U218.2.4 должен выпускать таблицу, несущую реальные SHA
   replay14 (старая 8935360a, новая cb99bbe6), «14 из 14» и run 47663822157.
   Красный: в таблице только 980c85a0015da78c и «n/a» — assert на содержимое падает;
2) таблица должна нести несколько строк сценариев известных сбоев (исправлено/осталось/новое),
   а не единственную строку «cloud | n/a | n/a». Красный: одна строка «cloud» с n/a — assert на число строк падает;
3) живой звонок через Conduit на одном SHA: ``echo_sync.instant.read_conduit_build`` должен возвращать
   настоящий SHA сборки (не «unknown»). Красный: возвращает («0.0.0», «unknown») — assert на поведение падает;
4) стенд ``tools.replay.stand.run`` на одном SHA должен вернуть cues с текстом (into_speech),
   по которым можно сравнить старую и новую сборку. Красный: cues пустые — assert на поведение падает.

Все assert'ы падают на AssertionError (не ImportError/NameError). Ни один путь вне echo_sync/, tools/,
tests/ и cloud_context/bank/ не упоминается.
"""
import re

import pytest

from echo_sync.row_status import _I4_TABLE, update
from echo_sync import instant
from tools.replay import stand as S


def _sha_values(text):
    return re.findall(r'\b[0-9a-f]{16,40}\b', text, re.IGNORECASE)


def test_update_with_u218_key_emits_table_with_real_replay14_shas_and_14_of_14(monkeypatch):
    """'готово, когда': по replay14 старая 8935360a и новая cb99bbe6 совпали 14 из 14 по cues и into_speech
    (run 47663822157). Таблица, которую update() выпускает при ключе U218.2.4, должна нести оба SHA replay14
    и «14 из 14» / run. Красный: в таблице только 980c85a0015da78c и «n/a» — ни 8935360a, ни cb99bbe6, ни 14/14, ни run."""
    captured = []

    def _capture():
        captured.append(_I4_TABLE)

    # подмена в пространстве имён самой update: строковый путь 'echo_sync.row_status' не находился, когда соседний тест
    # пересобрал пакет echo_sync (trunk-ci b21e8099: no attribute 'row_status') - падение зависело от порядка тестов
    monkeypatch.setitem(update.__globals__, '_write_i4_record', _capture)
    update({"id": "U218.2.4"}, {})

    assert captured, "update(key=U218.2.4) не выпустил таблицу"
    text = captured[0]

    shas = _sha_values(text)
    assert "8935360a" in shas or "8935360" in text, (
        f"таблица не несёт старую SHA replay14 (8935360a): SHA в таблице {shas!r}"
    )
    assert "cb99bbe6" in shas or "cb99bbe" in text or "cb99bbe6" in text, (
        f"таблица не несёт новую SHA replay14 (cb99bbe6): SHA в таблице {shas!r}"
    )
    assert "14 из 14" in text or "14/14" in text, (
        f"таблица не несёт «14 из 14» по cues и into_speech: {text!r}"
    )
    assert "47663822157" in text, (
        f"таблица не несёт run 47663822157: {text!r}"
    )


def test_update_with_u218_key_emits_multiple_known_failure_rows(monkeypatch):
    """'готово, когда': таблица по известным сбоям (исправлено/осталось/новое) — не единственная строка
    «cloud | n/a | n/a». Таблица должна нести несколько строк сценариев. Красный: ровно одна строка «cloud»
    с n/a — assert на число строк падает."""
    captured = []

    def _capture():
        captured.append(_I4_TABLE)

    # подмена в пространстве имён самой update: строковый путь 'echo_sync.row_status' не находился, когда соседний тест
    # пересобрал пакет echo_sync (trunk-ci b21e8099: no attribute 'row_status') - падение зависело от порядка тестов
    monkeypatch.setitem(update.__globals__, '_write_i4_record', _capture)
    update({"id": "U218.2.4"}, {})

    assert captured, "update(key=U218.2.4) не выпустил таблицу"
    text = captured[0]

    data_rows = [line for line in text.splitlines()
                 if line.startswith("| ") and "scenario" not in line.lower() and "---" not in line]
    assert len(data_rows) > 1, (
        f"таблица несёт только одну строку сценария ({data_rows}), а должна — несколько строк известных сбоев "
        f"(исправлено/осталось/новое): {text!r}"
    )
    non_na = [line for line in data_rows if "n/a" not in line.lower()]
    assert non_na, (
        f"все строки таблицы имеют n/a в колонках new/fixed-remaining-new — нет данных по известным сбоям: {text!r}"
    )


def test_conduit_build_returns_a_real_sha_not_unknown():
    """'готово, когда': живой звонок через Conduit на том же SHA — read_conduit_build должен возвращать
    настоящий SHA сборки (не «unknown»), чтобы можно было сравнить две сборки на одном SHA.
    Красный: read_conduit_build возвращает («0.0.0», «unknown») — нет настоящего SHA для сравнения."""
    build = instant.read_conduit_build()
    assert build is not None, (
        'read_conduit_build вернул None — Conduit-транспорт не даёт SHA сборки для сравнения на одном SHA'
    )
    sha = build[0] if isinstance(build, (tuple, list)) else build
    assert sha and sha != "unknown" and sha != "0.0.0", (
        f'Conduit build не несёт настоящий SHA (не «unknown», не «0.0.0»): {build!r}'
    )
    assert len(str(sha)) >= 7, (
        f'Conduit build SHA слишком короткий, чтобы быть настоящим SHA: {sha!r}'
    )


def test_stand_run_on_one_sha_produces_comparable_cues():
    """'готово, когда': живой звонок через стенд на одном SHA должен вернуть cues с текстом (into_speech),
    по которым можно сравнить старую и новую сборку («14 из 14 по cues и into_speech»).
    Красный: stand.run возвращает пустой список cues — сравнивать нечего."""
    out = S.run(0, length=0.3)
    try:
        cues = out.cues if hasattr(out, 'cues') else []
        assert cues, (
            'стенд не вернул ни одного cue при живом звонке на одном SHA — по cues должно быть сравнение 14 из 14'
        )
        texts = [c.text if hasattr(c, 'text') else str(c) for c in cues]
        assert texts, (
            f'cues не несут текста (into_speech) для сравнения: {cues!r}'
        )
    finally:
        if hasattr(out, 'close'):
            out.close()
