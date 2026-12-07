"""V U168 (backlog row 1825): one measured BRAIN — the fingerprint names the root the BRAIN was read from, the BRAIN_POLICY and the profile, and a measurement taken from a different root is INVALID, never PASS.

The old ``exp_text_brain.py`` / ``exp_brain_commands.py`` read the BRAIN from ``05_WORK/addon_dev`` (master): the experience did not see the BRAIN of the branch, and the report's «SHA eaee5d2» was not reproducible. The ``Brain.fingerprint`` of ``tools/brain_eval.py`` must therefore carry the import root (the repo root the modules came from) together with the policy and the profile; ``not_worse`` must refuse (INVALID, not PASS) two measurements whose roots differ.

Drives the real ``Brain`` (the real ``echo_sync`` host: ``fast_text``, ``content_policy``, ``material_pick``, ``warm``) with a profile home in ``tmp_path``. Not run on the laptop. A red test is a defect card for ``brain_eval.Brain.fingerprint`` (no ``root``) and ``not_worse`` (roots are not compared)."""
import json
import sys
from pathlib import Path

import pytest

from echo_sync import fast_text, warm
from tools import brain_eval as BE


@pytest.fixture
def home(tmp_path):
    folder = tmp_path / 'materials'
    folder.mkdir()
    (folder / 'echo_settings.json').write_text(json.dumps({'subject': 'Налоги', 'style': 'коротко'}, ensure_ascii=False), encoding='utf-8')
    (folder / 'context.md').write_text('Амортизация это перенос стоимости основных средств на затраты.', encoding='utf-8')
    warm.material_cache.key = None
    return tmp_path


def _ok_send(request, model):
    return {'status': 200, 'text': 'Крещение Руси 988 год', 'ttft_ms': 1000}


def _base_result(home):
    brain = BE.Brain(home)
    return BE.run(brain, _ok_send, gold=[{'text': 'В каком году крещение Руси', 'gold_answer': '988 год'}], model='m', sleep=lambda s: None)


def test_the_fingerprint_names_the_root_the_brain_was_read_from(home, monkeypatch):
    """Acceptance: «отпечаток (корень, BRAIN_POLICY, профиль)» — the fingerprint carries the import root, not only the policy and the profile."""
    # the import root is sys.path[0] (see test_the_fingerprint_follows_the_root); pytest prepends test folders to sys.path in a joint run,
    # so the test puts the repo root first itself, as tools/brain_eval.py does when run as a script
    monkeypatch.setattr(sys, 'path', [str(Path(BE.__file__).resolve().parents[1])] + sys.path, raising=False)
    fp = BE.Brain(home).fingerprint()
    assert 'root' in fp, 'the fingerprint must name the root the BRAIN was read from (the repo root the modules came from)'
    assert fp['root'] == str(Path(BE.__file__).resolve().parents[1]), f'the root is the repo root: {fp["root"]}'
    assert 'brain_policy_sha256' in fp and 'profile_sha256' in fp, 'the fingerprint must still carry BRAIN_POLICY and the profile'


def test_the_fingerprint_follows_the_root(home, monkeypatch):
    """A different import root must change the fingerprint (the experience must see it moved)."""
    base = BE.Brain(home).fingerprint()
    assert 'root' in base, 'the fingerprint must name the root'
    fake_root = str(Path(BE.__file__).resolve().parents[1] / '..' / 'addon_dev')
    monkeypatch.setattr(BE, 'EVAL_VERSION', BE.EVAL_VERSION)  # no-op: keep the rest
    # simulate the exp scripts reading the BRAIN from another repo copy: the root the modules come from changes
    monkeypatch.setattr(sys, 'path', [fake_root] + sys.path[1:], raising=False)
    other = BE.Brain(home).fingerprint()
    assert other.get('root') != base.get('root'), 'a substituted root must change the fingerprint'


def test_root_substitution_is_invalid_not_pass(home, monkeypatch):
    """Acceptance: «корень ≠ корню выпуска даёт INVALID, не PASS» — ``not_worse`` refuses two measurements whose roots differ."""
    base = _base_result(home)
    assert BE.not_worse(base, base), 'same measurement must be PASS'
    other = json.loads(json.dumps(base))
    other['fingerprint']['root'] = str(Path('/some/other/root'))
    assert not BE.not_worse(other, base), 'a measurement from a different root must be INVALID (not_worse False), never PASS'
