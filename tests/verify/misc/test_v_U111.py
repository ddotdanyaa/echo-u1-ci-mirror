"""V U111: Registry integrity check correctly identifies duplicate IDs."""
import pytest
from tools.gate.registry import check_registry
import tempfile, os

def test_check_registry_finds_duplicate_id():
    """Acceptance: check_registry should identify duplicate IDs in the registry."""
    text = """# Реестр
## 1. Section
| № | ID | Состояние |
| 1.01 | E1 | РАБОТАЕТ |
| 1.02 | E1 | В ТЕНИ |
"""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False) as tmp:
        tmp.write(text)
        tmp_name = tmp.name
    try:
        problems = check_registry(tmp_name)
        duplicate_problems = [p for p in problems if p['kind'] == 'duplicate_id']
        assert len(duplicate_problems) > 0, "check_registry failed to find the duplicate ID 'E1'"
    finally:
        os.unlink(tmp_name)
