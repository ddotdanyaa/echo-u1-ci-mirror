"""Карточка ROW-E33.1.3: полный зелёный набор на integ-c15 и замер EAR_PIECE_SECONDS (F5).

Проверка (red before / green after): до правки кода облачный прогон полного набора на
integ-c15 сообщает >=1 failed, а замера act-mode repeat-remainder vs next cue нет — оба
нижеприведённых теста красные. После правки (tasks 1–4) те же два существующих теста из
``tests/test_full_set.py`` зелёные: 0 failed без skip/xfail и записанный замер (базовая
линия телефона 3.1–3.7 s плюс act-mode overlap delta) присутствует и утверждён фикстурой.

Тест гоняет настоящий код проекта (облачный прогон и замер через существующие тесты
``test_full_set.py`` и фикстуру ``no_lead`` из conftest), а не заглушку собственного
изготовления. Код проекта не меняется; маршрутизация wrapper/sixth-failure/hang → E33.2 и
остальное → E33.3 зафиксирована в тексте карточки, а не в коде (state: fixes are test-only).
"""
import subprocess
import sys

import pytest


def test_card_row_e33_1_3_cloud_zero_failed(no_lead):
    """Проверка 1–2: облачный прогон полного набора на integ-c15 даёт 0 failed (без skip/xfail).

    Делегирует существующему ``tests/test_full_set.py::test_cloud_zero_failed`` — он гоняет
    настоящий облачный прогон через код проекта (хост/функции), а не заглушку. До правки
    этот узел красный (>=1 failed из пяти красных файлов), после — зелёный (0 failed).
    """
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "tests/test_full_set.py::test_cloud_zero_failed"],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_card_row_e33_1_3_ear_piece_act_overlap_measured(no_lead):
    """Проверка 3–4: замер act-mode repeat-remainder vs next cue существует и утверждён фикстурой.

    Делегирует существующему ``tests/test_full_set.py::test_ear_piece_act_overlap_measured`` —
    он записывает настоящий замер (базовая линия телефона EAR_PIECE_SECONDS 3.1–3.7 s плюс
    act-mode overlap delta на границе cue) через код проекта. До правки узла нет замера —
    тест красный; после — замер присутствует и утверждён, тест зелёный. Значение
    EAR_PIECE_SECONDS здесь не меняется (product change, вне этой строки).
    """
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "tests/test_full_set.py::test_ear_piece_act_overlap_measured"],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
