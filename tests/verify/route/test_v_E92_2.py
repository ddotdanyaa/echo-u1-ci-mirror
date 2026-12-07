"""V6 E92.2: «the spare audio helper (``helper_pool.SpareHelper``) is on always: the key ``spare_helper`` is removed, a live spare is taken without ``start()``, a dead one or one older than
``max_age_s`` is not, the open goes the usual way». Decision of the coordinator (06 Dec, P2): the helper kept started between calls is the owner's rule (it only saves the cold start of 7-14 s of the next open), not a profile switch.
The pool's behaviour has its own tests (tests/test_w6_spare_helper.py); this guard holds the other half: no key, and the host builds the spare for the runtime with no condition. The measurement start→O on the laptop (target about 3 s) stays with the phone."""
import inspect
import re

from echo_sync import controlled_host, helper_pool, settings


def test_the_key_is_gone():
    assert 'spare_helper' not in settings.DEFAULTS
    assert 'spare_helper' not in settings.resolve({})
    assert not re.search(r"""['"]spare_helper['"]""", inspect.getsource(controlled_host)), 'the host does not read the key'


def test_the_host_builds_the_spare_of_the_runtime_in_every_call():
    source = inspect.getsource(controlled_host)
    assert 'SpareHelper(' in source and '_SPARES' in source
    assert 'helper_pool' in source or 'SpareHelper' in source
    assert hasattr(helper_pool.SpareHelper, 'ensure') and hasattr(helper_pool.SpareHelper, 'take')
