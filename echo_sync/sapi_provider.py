"""TTSProvider adapter for the existing profile-local Windows SAPI command."""
from __future__ import annotations

import os
import logging
import threading
import time
from pathlib import Path
from typing import Any, Optional

from agent.tts_provider import TTSProvider

logger = logging.getLogger('echo-sync')


class EchoWindowsSapiProvider(TTSProvider):
    """Expose the installed Echo SAPI command through Hermes' native TTS registry."""

    @property
    def name(self) -> str:
        return 'windows_sapi'

    @property
    def display_name(self) -> str:
        return 'ECHO — Ирина (Windows SAPI)'

    @staticmethod
    def _is_windows() -> bool:
        return os.name == 'nt'

    @staticmethod
    def _tts_section() -> dict[str, Any]:
        from hermes_cli.config import load_config_readonly

        config = load_config_readonly()
        section = config.get('tts') if isinstance(config, dict) else None
        return section if isinstance(section, dict) else {}

    @classmethod
    def _command_config(cls) -> tuple[dict[str, Any], dict[str, Any]]:
        from tools.tts_command_provider import _resolve_command_provider_config

        section = cls._tts_section()
        command = _resolve_command_provider_config('windows_sapi', section)
        if not isinstance(command, dict):
            raise RuntimeError('Echo Windows SAPI command provider is not configured for this profile')
        return section, command

    def get_setup_schema(self) -> dict[str, Any]:
        return {
            'name': self.display_name,
            'badge': 'local',
            'tag': 'Test Russian speech with a voice sample before relying on it.',
            'env_vars': [],
        }

    def is_available(self) -> bool:
        if not self._is_windows():
            return False
        try:
            self._command_config()
            return True
        except Exception:
            return False

    def synthesize(
        self, text: str, output_path: str, *, voice: Optional[str] = None,
        model: Optional[str] = None, speed: Optional[float] = None,
        format: str = 'wav', **extra: Any,
    ) -> str:
        if not self._is_windows():
            raise RuntimeError('Echo Windows SAPI is available only on Windows')
        tts_config, command_config = self._command_config()
        from tools.tts_command_provider import _generate_command_tts

        # The configured SAPI command emits WAV; never let a caller request an
        # extension/format that mislabels those bytes or selects another engine.
        wav_path = str(Path(output_path).expanduser().with_suffix('.wav'))
        return _generate_command_tts(text, wav_path, self.name, command_config, tts_config)


class EchoSapiProvider(TTSProvider):
    """Native Echo provider backed by one profile-owned reusable SAPI child."""

    def __init__(self, manager=None):
        self._manager_override = manager

    @property
    def name(self) -> str:
        return 'echo_sapi'

    @property
    def display_name(self) -> str:
        return 'ECHO — Ирина (быстрый локальный голос)'

    @classmethod
    def _command_config(cls) -> tuple[dict[str, Any], dict[str, Any]]:
        # Read the same profile-local command config as the rollback provider.
        return EchoWindowsSapiProvider._command_config()

    @staticmethod
    def _is_windows() -> bool:
        return os.name == 'nt'

    def _manager(self):
        if self._manager_override is not None:
            return self._manager_override
        from hermes_constants import get_hermes_home
        from .sapi_worker import profile_sapi_worker

        return profile_sapi_worker(get_hermes_home())

    def get_setup_schema(self) -> dict[str, Any]:
        return {
            'name': self.display_name,
            'badge': 'local',
            'tag': 'Offline Russian speech using the installed Microsoft Irina voice.',
            'env_vars': [],
        }

    def is_available(self) -> bool:
        if not self._is_windows():
            return False
        try:
            self._command_config()
            from .sapi_worker import SapiWorkerManager
            return SapiWorkerManager.VOICE == 'Microsoft Irina Desktop'
        except Exception:
            return False

    def warm(self) -> None:
        if not self._is_windows():
            return
        try:
            self._command_config()
            manager = self._manager()
        except Exception:
            logger.warning('Echo reusable SAPI worker could not be prepared for warm-up')
            return
        # Hermes calls provider warm hooks inline from the lease path. Start in
        # the background so toggling speech never waits for PowerShell startup.
        def start_worker() -> None:
            try:
                manager.warm()
            except Exception:
                logger.warning('Echo reusable SAPI worker could not be warmed')

        thread = threading.Thread(target=start_worker, name='echo-sapi-warm', daemon=True)
        thread.start()

    def release(self) -> None:
        try:
            self._manager().release()
        except Exception:
            pass

    def synthesize(
        self, text: str, output_path: str, *, voice: Optional[str] = None,
        model: Optional[str] = None, speed: Optional[float] = None,
        format: str = 'wav', **extra: Any,
    ) -> str:
        if not self._is_windows():
            raise RuntimeError('Echo reusable SAPI is available only on Windows')
        tts_config, command_config = self._command_config()
        wav_path = str(Path(output_path).expanduser().with_suffix('.wav'))
        trace = None
        token = None
        if self._manager_override is None:
            try:
                from hermes_constants import get_hermes_home
                from .tts_telemetry import TtsLatencyCollector, TtsLatencyTrace, use_trace, safe_trace_finish, safe_trace_set
                trace = TtsLatencyTrace(TtsLatencyCollector(Path(get_hermes_home()) / 'echo-sync' / 'tts-latency.jsonl'))
                token = use_trace(trace)
            except Exception:
                trace = None
        try:
            result = self._manager().synthesize(text, wav_path)
            try:
                from .tts_telemetry import safe_trace_finish
                safe_trace_finish(trace, 'success')
            except Exception:
                pass
            return result
        except Exception as exc:
            # Recovery remains within the same configured, offline Windows SAPI path.
            from .diagnostics import reason_of
            # The cause: the exception type and, for the worker's own errors, its fixed code (never free text).
            cause = reason_of(exc) + (':' + reason_of(exc.args[0]) if type(exc).__name__ == 'SapiWorkerError' and exc.args else '')
            logger.warning('Echo reusable SAPI worker failed (%s); retrying with the profile command provider', cause)
            from tools.tts_command_provider import _generate_command_tts
            try:
                from .tts_telemetry import safe_trace_set
                safe_trace_set(trace, 'fallback', True)
                safe_trace_set(trace, 'error_code', exc.args[0] if exc.args else None)
            except Exception:
                pass
            fallback_started = time.monotonic()
            try:
                result = _generate_command_tts(text, wav_path, 'windows_sapi', command_config, tts_config)
                try:
                    from .tts_telemetry import safe_trace_finish, safe_trace_set
                    safe_trace_set(trace, 'fallback_ms', (time.monotonic() - fallback_started) * 1000)
                    safe_trace_finish(trace, 'success')
                except Exception:
                    pass
                return result
            except Exception:
                try:
                    from .tts_telemetry import safe_trace_finish, safe_trace_set
                    safe_trace_set(trace, 'fallback_ms', (time.monotonic() - fallback_started) * 1000)
                    safe_trace_finish(trace, 'fallback_error', exc.args[0] if exc.args else None)
                except Exception:
                    pass
                raise
        finally:
            if token is not None:
                try:
                    from .tts_telemetry import reset_trace
                    reset_trace(token)
                except Exception:
                    # Restore the neutral context after a token/reset mismatch or hot reload.
                    try:
                        from .tts_telemetry import use_trace
                        use_trace(None)
                    except Exception:
                        # Context cleanup is diagnostic bookkeeping; never replace a TTS result.
                        pass
