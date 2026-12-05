import shutil
import subprocess
from pathlib import Path
import pytest


@pytest.fixture
def powershell_bin():
    ps = shutil.which("pwsh") or shutil.which("powershell")
    if not ps:
        pytest.skip("PowerShell (pwsh or powershell) executable not found")
    return ps


@pytest.fixture
def test_fixtures(tmp_path):
    red_file = tmp_path / "test_red.py"
    red_file.write_text("def test_always_fails():\n    assert False\n", encoding="utf-8")

    green_file = tmp_path / "test_green.py"
    green_file.write_text("def test_always_passes():\n    assert True\n", encoding="utf-8")

    return red_file, green_file


def test_wrapper_exits_nonzero_on_red_run(powershell_bin, test_fixtures):
    red_file, _ = test_fixtures
    script = (Path(__file__).parents[1] / "scripts" / "lowpri_pytest.ps1").resolve()
    cmd = [powershell_bin, "-ExecutionPolicy", "Bypass", "-File", str(script), str(red_file)]
    res = subprocess.run(cmd, capture_output=True)
    assert res.returncode != 0


def test_wrapper_exits_zero_on_green_run(powershell_bin, test_fixtures):
    _, green_file = test_fixtures
    script = (Path(__file__).parents[1] / "scripts" / "lowpri_pytest.ps1").resolve()
    cmd = [powershell_bin, "-ExecutionPolicy", "Bypass", "-File", str(script), str(green_file)]
    res = subprocess.run(cmd, capture_output=True)
    assert res.returncode == 0
