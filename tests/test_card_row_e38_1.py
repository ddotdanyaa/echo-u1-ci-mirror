"""Карточка ROW-E38.1: freeze checker_id и пересчёт c13/c14 одной версией.

Проверка из строки «Проверка» карточки:
- freeze_checker пишет marker (checker_id cdb5b6559b97a246 + tree_sha) в конце
  узла H0 и блокирует RAW_PATHS/SUMMARY_PATHS на запись;
- recalc_corpus(c13|c14, freeze_marker) считает оба корпуса одной версией
  (тот же checker_id в результатах) и не меняет raw numbers / old SUMMARY.

До правки кода красный (freeze_checker/recalc_corpus ещё нет в tools.replay.stand),
после правки зелёный.
"""
import hashlib
import json

import pytest

from tools.replay.stand import freeze_checker, recalc_corpus

CHECKER_ID = "cdb5b6559b97a246"


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def fixture_ws(tmp_path):
    """Рабочее пространство чекера: дерево scripts/scenario_engine.py, сырые числа,
    старый SUMMARY и место под маркер."""
    tree = tmp_path / "scripts" / "scenario_engine.py"
    tree.parent.mkdir(parents=True)
    tree.write_text("def node_h0():\n    pass\n")
    raws = tmp_path / "corpora" / "raw"
    raws.mkdir(parents=True)
    (raws / "c13.raw").write_text("19\n")
    (raws / "c14.raw").write_text("42\n")
    (tmp_path / "corpora" / "SUMMARY").write_text("old summary\n")
    return tmp_path


def test_freeze_writes_marker_and_locks_raws(fixture_ws):
    marker_path = fixture_ws / "checker.freeze.json"
    freeze_checker(fixture_ws, marker_path=marker_path)

    assert marker_path.exists(), "маркер не записан в конце узла H0"
    marker = json.loads(marker_path.read_text())
    assert marker["checker_id"] == CHECKER_ID, "checker_id не заморожен"
    tree_sha = hashlib.sha256(
        (fixture_ws / "scripts" / "scenario_engine.py").read_bytes()
    ).hexdigest()
    assert marker["tree_sha"] == tree_sha, "tree_sha не совпадает с деревом фикстуры"
    assert "OWNER_WORDS.md" in marker.get("owner_refs", ""), "ссылка владельца не сохранена литералом"

    locked = [
        fixture_ws / "corpora" / "raw" / "c13.raw",
        fixture_ws / "corpora" / "raw" / "c14.raw",
        fixture_ws / "corpora" / "SUMMARY",
    ]
    for path in locked:
        with pytest.raises(Exception):
            path.write_text("tamper")


def test_recalc_c13_c14_single_version(fixture_ws):
    marker_path = fixture_ws / "checker.freeze.json"
    freeze_checker(fixture_ws, marker_path=marker_path)
    marker = json.loads(marker_path.read_text())

    raw_c13 = fixture_ws / "corpora" / "raw" / "c13.raw"
    raw_c14 = fixture_ws / "corpora" / "raw" / "c14.raw"
    summary = fixture_ws / "corpora" / "SUMMARY"
    before = {p: _sha(p) for p in (raw_c13, raw_c14, summary)}

    res_c13 = recalc_corpus("c13", marker, workspace=fixture_ws)
    res_c14 = recalc_corpus("c14", marker, workspace=fixture_ws)

    assert res_c13["checker_id"] == CHECKER_ID, "c13 посчитан не замороженной версией"
    assert res_c14["checker_id"] == CHECKER_ID, "c14 посчитан не замороженной версией"
    assert res_c13["checker_id"] == res_c14["checker_id"], "корпуса посчитаны разными версиями"

    after = {p: _sha(p) for p in (raw_c13, raw_c14, summary)}
    assert before == after, "raw numbers или old SUMMARY изменились на диске"
    for p in (raw_c13, raw_c14, summary):
        assert p.exists(), "исходный файл был перезаписан/удалён"
