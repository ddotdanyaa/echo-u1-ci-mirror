"""Карточка ROW-W03.1: in-process loaded-module fingerprint from /proc, not deploy.log.

Red before: ``fingerprint`` module (or its ``process_fingerprint``) does not exist yet,
or it reads deploy.log / returns empty -> the module-hash assertion fails.
Green after: the hash matches the real mapped file and deploy.log is never opened.
"""
import hashlib
import os
import subprocess
import sys
import time
from unittest import mock

import pytest


KNOWN_MODULE = 'hashlib'


def _known_module_path():
    import hashlib
    return hashlib.__file__


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 16), b''):
            h.update(chunk)
    return h.hexdigest()


def test_fingerprint_uses_proc_not_deploy_log(tmp_path, monkeypatch):
    fingerprint = pytest.importorskip('fingerprint')

    # Spy on builtin open() for 'deploy.log' across the whole process.
    opens = []

    real_open = open

    def _spy_open(file, *args, **kwargs):
        if isinstance(file, (str, os.PathLike)) and os.path.basename(str(file)) == 'deploy.log':
            opens.append(str(file))
        return real_open(file, *args, **kwargs)

    monkeypatch.setattr('builtins.open', _spy_open)

    # Live test process: a python that imports a known module and idles.
    proc = subprocess.Popen(
        [sys.executable, '-c',
         'import hashlib, time; time.sleep(30)'],
    )
    try:
        time.sleep(0.5)
        pid = proc.pid

        report = fingerprint.process_fingerprint(pid)

        assert isinstance(report, dict)
        assert report.get('pid') == pid
        assert 'exe_sha256' in report and report['exe_sha256']
        assert isinstance(report.get('modules'), dict)

        known_path = _known_module_path()
        known_hash = _sha256_file(known_path)
        assert known_path in report['modules'], (
            f'known module {known_path} not found in fingerprint modules '
            f'{list(report["modules"])}')
        assert report['modules'][known_path] == known_hash, (
            f'hash mismatch for {known_path}: '
            f'{report["modules"][known_path]} != {known_hash}')

        assert report.get('profile') is not None
        assert report.get('ts') is not None

        # deploy.log must not be opened anywhere while fingerprinting.
        assert opens == [], f'deploy.log was opened: {opens}'
    finally:
        proc.terminate()
        proc.wait(timeout=5)
"""Карточка ROW-W03.1: in-process loaded-module fingerprint from /proc, not deploy.log.

Red before: the ``fingerprint`` module (or ``process_fingerprint``) does not exist yet,
or it reads deploy.log / returns empty -> the module-hash assertion fails.
Green after: the hash matches the real mapped file and deploy.log is never opened.
"""
import hashlib
import os
import subprocess
import sys
import time

import pytest


KNOWN_MODULE = 'hashlib'


def _known_module_path():
    import hashlib
    return hashlib.__file__


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 16), b''):
            h.update(chunk)
    return h.hexdigest()


def test_fingerprint_uses_proc_not_deploy_log(tmp_path, monkeypatch):
    try:
        import fingerprint
    except ImportError:
        pytest.fail('fingerprint module is not available yet (ROW-W03.1)')

    # Spy on builtin open() for 'deploy.log' across the whole test process.
    opens = []
    real_open = open

    def _spy_open(file, *args, **kwargs):
        if isinstance(file, (str, os.PathLike)) and os.path.basename(str(file)) == 'deploy.log':
            opens.append(str(file))
        return real_open(file, *args, **kwargs)

    monkeypatch.setattr('builtins.open', _spy_open)

    # Live test process: a python that imports a known module and idles.
    proc = subprocess.Popen(
        [sys.executable, '-c', 'import hashlib, time; time.sleep(30)'],
    )
    try:
        time.sleep(0.5)
        pid = proc.pid

        report = fingerprint.process_fingerprint(pid)

        assert isinstance(report, dict)
        assert report.get('pid') == pid
        assert report.get('exe_sha256'), 'exe_sha256 missing from fingerprint'
        assert isinstance(report.get('modules'), dict), 'modules missing from fingerprint'

        known_path = _known_module_path()
        known_hash = _sha256_file(known_path)
        assert known_path in report['modules'], (
            f'known module {known_path} not found in fingerprint modules '
            f'{list(report["modules"])}')
        assert report['modules'][known_path] == known_hash, (
            f'hash mismatch for {known_path}: '
            f'{report["modules"][known_path]} != {known_hash}')

        assert report.get('profile') is not None, 'profile tag missing from fingerprint'
        assert report.get('ts') is not None, 'timestamp missing from fingerprint'

        # deploy.log must not be opened anywhere while fingerprinting.
        assert opens == [], f'deploy.log was opened: {opens}'
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
