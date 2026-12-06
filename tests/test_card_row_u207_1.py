import importlib
from pathlib import Path
import pytest


def test_universal_scenario_class_count():
    scenario_path = Path("tests/test_universal_scenario.py")
    assert scenario_path.exists(), "tests/test_universal_scenario.py does not exist"

    try:
        mod = importlib.import_module("tests.test_universal_scenario")
    except Exception as exc:
        pytest.fail(f"Failed to import tests.test_universal_scenario: {exc}")

    catalog = getattr(mod, "STEP_CATALOG", None)
    assert catalog is not None, "STEP_CATALOG is not defined in tests.test_universal_scenario"

    distinct_classes = set()
    for step in catalog:
        if isinstance(step, dict) and "problem_class" in step:
            distinct_classes.add(step["problem_class"])
        elif hasattr(step, "problem_class"):
            distinct_classes.add(getattr(step, "problem_class"))

    assert len(distinct_classes) >= 15, (
        f"Expected at least 15 distinct problem classes, but found {len(distinct_classes)}: {distinct_classes}"
    )
