"""ROW-E29.2.1: scaffold tests/verify/kind_b/test_v_E29.py with three parametrized case stubs and docstring owner-word links.

Проверка: Run pytest tests/verify/kind_b/test_v_E29.py -v; expect three RED cases
(counter-examples wrongly held, live Russian not held, delay unbounded) before Task 1 lands.
"""
import importlib.util
import sys
from pathlib import Path

import pytest


def _load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _expected_module_path():
    return Path("tests/verify/kind_b/test_v_E29.py")


def _expected_docstring_links():
    return ["⟦OWNER_WORDS.md:N⟧"]


def _expected_function_names():
    return [
        "test_counterexamples_not_held",
        "test_live_russian_bounded_hold",
        "test_delay_max_hold_ms",
    ]


def test_v_E29_scaffold_has_docstring_owner_links_and_red_stubs(tmp_path, monkeypatch):
    """The scaffold module exists, keeps the owner-word links verbatim in its docstring,
    exposes the three parametrized stubs, and each stub currently fails (RED) before Task 1 lands."""
    root = Path.cwd()
    module_path = root / _expected_module_path()
    assert module_path.is_file(), f"scaffold missing: {module_path}"

    module = _load_module("test_v_E29_scaffold_under_check", module_path)

    doc = module.__doc__ or ""
    for link in _expected_docstring_links():
        assert link in doc, f"owner-word link missing from docstring: {link}"

    for name in _expected_function_names():
        assert hasattr(module, name), f"missing stub function: {name}"
        func = getattr(module, name)
        assert callable(func), f"stub is not callable: {name}"

    for name in _expected_function_names():
        func = getattr(module, name)
        with pytest.raises(AssertionError):
            func()
