"""V E7-04 (backlog row 1943): the 31 Windows SAPI tests run green in the Linux cloud through a fake child process, without powershell.

The SAPI worker manager (``echo_sync.sapi_worker.SapiWorkerManager``) refuses to start on any OS but Windows (``os.name != 'nt'``
raises ``windows_only``) before it ever calls the ``popen_factory``. The test classes ``tests/test_sapi_resident.py``,
``tests/test_sapi_worker.py`` and ``tests/test_echo_sapi_provider.py`` inject a fake child that speaks the worker's JSON-lines
protocol through ``popen_factory`` — on Linux that fake never gets a chance: the manager dies with ``windows_only`` and the 31 tests
are red.

Acceptance: «подставной дочерний процесс вместо powershell для 31 теста SAPI» — when a ``popen_factory`` is supplied the manager
must use it and start the worker on any OS; the real ``powershell.exe`` command must not be required. Drives the real
``SapiWorkerManager`` with a fake child that writes a valid WAV. Not run on the laptop. A red test is a defect card for
``sapi_worker._start_locked`` (the ``os.name`` gate ignores the injected factory).
"""
import json
import queue
import tempfile
import wave
from pathlib import Path

import pytest

from echo_sync.sapi_worker import SapiWorkerManager, SapiWorkerError


class _FakeLines:
    """Stand-in for the child's stdout: iterating yields lines until EOF (None)."""

    def __init__(self):
        self._queue = queue.Queue()

    def put(self, line):
        self._queue.put(line)

    def __iter__(self):
        return self

    def __next__(self):
        line = self._queue.get()
        if line is None:
            raise StopIteration
        return line


class _FakeChild:
    """The PowerShell worker minus PowerShell: same JSON-lines protocol, records the request, answers at once with a valid WAV."""

    def __init__(self):
        self.requests = []
        self.returncode = None
        self.stdout = _FakeLines()
        self.stdin = self
        self.stdout.put(json.dumps({'type': 'ready', 'voice': 'Microsoft Irina Desktop', 'culture': 'ru-RU'}) + '\n')

    def poll(self):
        return self.returncode

    def terminate(self):
        self.returncode = -15

    def kill(self):
        self.returncode = -9

    def wait(self, timeout=None):
        return self.returncode

    def flush(self):
        pass

    def close(self):
        if self.returncode is None:
            self.returncode = 0
        self.stdout.put(None)

    def write(self, line):
        request = json.loads(line)
        self.requests.append(request)
        output = Path(request['output_path'])
        with wave.open(str(output), 'wb') as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(24000)
            wav.writeframes(b'\x10\x00' * 240)
        self.stdout.put(json.dumps({'type': 'result', 'id': request['id'], 'ok': True,
                                    'voice': 'Microsoft Irina Desktop', 'culture': 'ru-RU'}) + '\n')


def _make_manager(tmp_path):
    """A manager that uses the fake child — the real product code, the real protocol, no powershell."""
    child = _FakeChild()

    def popen(*args, **kwargs):
        return child

    manager = SapiWorkerManager(str(tmp_path), popen_factory=popen, startup_timeout=5, request_timeout=5)
    return manager, child


def test_sapi_worker_starts_on_linux_through_a_fake_child(tmp_path):
    """Acceptance: «подставной дочерний процесс вместо powershell» — SapiWorkerManager.synthesize must work on Linux when a
    popen_factory is injected: the fake child is started, the request reaches it, and a valid WAV is produced."""
    manager, child = _make_manager(tmp_path)
    output = str(tmp_path / 'cue.wav')
    error = None
    result = None
    try:
        result = manager.synthesize('Верно.', output)
    except Exception as exc:
        error = exc
    assert error is None, f'the SAPI worker did not start on Linux with a fake child process: {error}'
    assert result == output, f'synthesize must return the output path, got {result!r}'
    assert child.requests, 'the fake child received no request: the worker was never started through the factory'
    assert Path(output).exists(), f'the output WAV was not created: {output}'
    with wave.open(output, 'rb') as wav:
        assert (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) == (24000, 1, 2), 'the WAV is not a valid 24 kHz mono 16-bit file'


def test_sapi_worker_warm_primes_through_the_fake_child_on_linux(tmp_path):
    """Acceptance: the priming request (PRIME_TEXT) reaches the fake child on Linux — warm() must not be gated by os.name."""
    manager, child = _make_manager(tmp_path)
    error = None
    try:
        manager.warm()
    except Exception as exc:
        error = exc
    assert error is None, f'warm() refused to start the worker on Linux with a fake child: {error}'
    texts = [r['text'] for r in child.requests]
    assert SapiWorkerManager.PRIME_TEXT in texts, f'the priming text {SapiWorkerManager.PRIME_TEXT!r} never reached the fake child: {texts}'


def test_sapi_worker_does_not_require_powershell_when_a_factory_is_given(tmp_path):
    """Acceptance: «без powershell» — the manager must never build the powershell.exe command when a popen_factory is supplied."""
    manager, child = _make_manager(tmp_path)
    output = str(tmp_path / 'cue.wav')
    error = None
    try:
        manager.synthesize('Тест.', output)
    except Exception as exc:
        error = exc
    assert error is None, f'the manager refused the fake child on Linux: {error}'
    assert child.requests, 'the factory was never called: the powershell.exe command was required instead of the fake child'
