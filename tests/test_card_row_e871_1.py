"""ROW-E871.1: the stand assembles the controller with settings=controller_settings(...).

Before the one-line fix in tools/replay/stand.py the controller assembly omits the
settings argument (ear_job is dead in call replays, the draft opens only on cloud
final). After the fix the call site passes settings=controller_settings(...) and the
module imports controller_settings. This test reads the real module source, so it is
red before the fix and green after it, with no stubs and no data files.
"""
import inspect
from pathlib import Path

import pytest


def _stand_source():
    import tools.replay.stand as stand

    return inspect.getsource(stand), stand


def test_controller_assembly_passes_settings():
    source, stand = _stand_source()
    assert 'settings=controller_settings(' in source, (
        'the controller assembly in tools/replay/stand.py must pass '
        'settings=controller_settings(...)'
    )


def test_controller_settings_is_imported_in_stand():
    source, stand = _stand_source()
    assert hasattr(stand, 'controller_settings') or 'controller_settings' in stand.__dict__ or 'from echo_sync.settings import' in source and 'controller_settings' in source, (
        'tools/replay/stand.py must import controller_settings (echo_sync.settings)'
    )


def test_stand_module_is_the_real_one():
    import tools.replay.stand as stand

    assert Path(stand.__file__).resolve().parts[-3:] == ('tools', 'replay', 'stand.py')
    assert 'class Stand' in inspect.getsource(stand)
