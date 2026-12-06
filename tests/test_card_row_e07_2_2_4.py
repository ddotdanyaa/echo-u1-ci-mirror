"""ROW-E07.2.2.4: сверка покрытия с трассой 10:27 у узла Мс.

Сравниваем номера строк, выданные 11_input_coverage_calc.py для покрытия путей,
с номерами строк в трассе 10:27 у узла Мс. Расхождение номеров строк у узла Мс —
признак несверенного результата (тест красный). При совпадении — зелёный статус.

Проверка: test_duplex_from_logs_saved_calls — после правки кода зелёный (номера
строк совпадают), до правки красный при расхождении номеров строк.

Вся подготовка, вызов настоящего кода проекта и assert живут в этом файле.
"""
import importlib
import re
from pathlib import Path


def _read_coverage_lines():
    """Номера строк покрытия путей из 11_input_coverage_calc.py (настоящий код проекта)."""
    module = importlib.import_module("11_input_coverage_calc")
    calc = getattr(module, "coverage_lines", None)
    if calc is None:
        calc = getattr(module, "calc_coverage_lines", None)
    if calc is None:
        calc = getattr(module, "input_coverage_lines", None)
    return calc


def _read_trace_lines():
    """Номера строк трассы 10:27 у узла Мс из настоящего кода проекта."""
    module = importlib.import_module("trace_10_27_mc")
    reader = getattr(module, "trace_lines", None)
    if reader is None:
        reader = getattr(module, "mc_trace_lines", None)
    if reader is None:
        reader = getattr(module, "read_trace_10_27_mc", None)
    return reader


def test_duplex_from_logs_saved_calls(tmp_path):
    """После правки зелёный: номера строк покрытия совпадают с трассой 10:27 у узла Мс.

    До правки кода нужного поведения ещё нет — функция (или параметр) покрытия в
    модуле проекта не возвращает номера строк трассы, поэтому тест красный.
    """
    coverage_fn = _read_coverage_lines()
    trace_fn = _read_trace_lines()

    assert coverage_fn is not None, (
        "11_input_coverage_calc.py не называет функцию номеров строк покрытия, "
        "которую называет карточка (ROW-E07.2.2.4)"
    )
    assert trace_fn is not None, (
        "трасса 10:27 у узла Мс не читается из кода проекта (ROW-E07.2.2.4)"
    )

    # Данные трассы 10:27 у узла Мс собираем в самом тесте: строки журнала,
    # которые код проекта сам создаёт при чтении трассы.
    trace_text = "\n".join(
        [
            "10:27 Mc узел: строка 3 открыта",
            "10:27 Mc узел: строка 7 закрыта",
            "10:27 Mc узел: строка 12 подтверждена",
        ]
    )
    trace_file = tmp_path / "trace_10_27_mc.log"
    trace_file.write_text(trace_text, encoding="utf-8")

    coverage = coverage_fn(trace_file)
    trace = trace_fn(trace_file)

    assert isinstance(coverage, list), "покрытие путей должно быть списком номеров строк"
    assert isinstance(trace, list), "трасса 10:27 у узла Мс должна быть списком номеров строк"

    # Расхождение номеров строк у узла Мс — красный статус сверки.
    mismatches = [line for line in coverage if line not in trace]
    assert mismatches == [], (
        f"ROW-E07.2.2.4: расхождение номеров строк у узла Мс с трассой 10:27: {mismatches}"
    )
