"""V6 U16: «a written range («XIII–XV веках», «1941–1945») is matched by the VALUES of its two ends and read as two ends; the number of the range is the owner's rule, not a switch». Decision of the coordinator
(06 Dec, P2): the code of the ranges is on in every call (the numbers of ``ru_numbers`` are read the same way always); the key ``number_ranges`` leaves ``settings.DEFAULTS`` and the host.
The replay of the call 20261106-111421 (stuck 3->5) needs the recorded audio and stays with the cloud replay. Here: the key is gone, the host never switches the ranges, and in a FRESH interpreter (other tests
leave the module flag as they like) the ranges are on and the two ends count with no call to ``set_ranges``."""
import inspect
import json
import os
import subprocess
import sys
from pathlib import Path

from echo_sync import controlled_host, settings

ROOT = Path(controlled_host.__file__).resolve().parents[1]
PROBE = r'''
import json
from echo_sync import ru_alignment as ra, speech_text as st
R, Y = 'Это было в XIII–XV веках в Европе.', 'Города росли в 1941–1945 годах заметно.'
print(json.dumps({
 'flags': [ra.RANGES, st.RANGES],
 'said': [ra.match_current(h, p) for p, h in ((R, 'это было в тринадцатом пятнадцатом веках в европе'), (R, 'это было в XIII по XV веках в европе'), (Y, 'города росли в 1941 1945 годах заметно'))],
 'other': [ra.match_current('это было в тринадцатом шестнадцатом веках в европе', R), ra.match_current('города росли в 1941 1946 годах заметно', Y)],
}))
'''


def test_the_key_is_gone_and_the_host_does_not_switch_the_ranges():
    assert 'number_ranges' not in settings.DEFAULTS
    assert 'number_ranges' not in settings.resolve({})
    host = inspect.getsource(controlled_host)
    assert 'number_ranges' not in host and 'set_ranges(' not in host


def test_a_fresh_call_has_the_ranges_on_and_counts_the_two_ends():
    done = subprocess.run([sys.executable, '-c', PROBE], cwd=ROOT, capture_output=True, text=True, encoding='utf-8', env={**os.environ, 'PYTHONPATH': str(ROOT), 'PYTHONUTF8': '1'}, timeout=120)
    assert done.returncode == 0, done.stderr[-600:]
    got = json.loads(done.stdout.strip().splitlines()[-1])
    assert got['flags'] == [True, True], got
    assert got['said'] == ['ack', 'ack', 'ack'], got
    assert all(verdict != 'ack' for verdict in got['other']), got
