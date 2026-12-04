import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

try:
    from agent.tts_provider import TTSProvider
    from echo_sync.sapi_provider import EchoSapiProvider, EchoWindowsSapiProvider
    from echo_sync.sapi_worker import SapiWorkerError
except ImportError:
    TTSProvider = EchoSapiProvider = EchoWindowsSapiProvider = SapiWorkerError = None


class RecordingManager:
    def __init__(self, result='written.wav', error=None):
        self.result, self.error = result, error
        self.calls = []
        self.warmed = 0
        self.released = 0

    def synthesize(self, text, path):
        self.calls.append((text, path))
        if self.error:
            raise self.error
        return path if self.result == 'written.wav' else self.result

    def warm(self):
        self.warmed += 1

    def release(self):
        self.released += 1


class EchoSapiProviderTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(EchoSapiProvider, 'native Echo SAPI provider has not been implemented')
        self.tts = {'provider': 'echo_sapi', 'speed': 1.0}
        self.command = {'type': 'command', 'command': 'configured-local-sapi-command', 'format': 'wav'}
        self.config_patch = patch.object(EchoSapiProvider, '_command_config', return_value=(self.tts, self.command))
        self.config_patch.start()
        self.addCleanup(self.config_patch.stop)

    def test_native_provider_has_unique_id_and_local_irina_schema(self):
        provider = EchoSapiProvider(RecordingManager())
        self.assertIsInstance(provider, TTSProvider)
        self.assertEqual(provider.name, 'echo_sapi')
        self.assertEqual(provider.display_name, 'ECHO — Ирина (быстрый локальный голос)')
        self.assertEqual(provider.get_setup_schema()['badge'], 'local')
        self.assertEqual(provider.get_setup_schema()['env_vars'], [])
        self.assertEqual(EchoWindowsSapiProvider().name, 'windows_sapi')

    def test_synthesis_uses_profile_worker_and_coerces_output_to_wav(self):
        manager = RecordingManager()
        provider = EchoSapiProvider(manager)
        with patch.object(EchoSapiProvider, '_is_windows', return_value=True), tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'audio.mp3'
            result = provider.synthesize('Это фраза.', str(output), format='mp3', speed=2.0)
        self.assertEqual(result, str(output.with_suffix('.wav')))
        self.assertEqual(manager.calls, [('Это фраза.', str(output.with_suffix('.wav')))])

    def test_worker_failure_falls_back_only_to_existing_windows_command(self):
        manager = RecordingManager(error=SapiWorkerError('worker_timeout'))
        provider = EchoSapiProvider(manager)
        with patch.object(EchoSapiProvider, '_is_windows', return_value=True), \
             patch('tools.tts_command_provider._generate_command_tts', return_value='fallback.wav') as fallback, \
             tempfile.TemporaryDirectory() as tmp:
            result = provider.synthesize('Это фраза.', str(Path(tmp) / 'audio.wav'))
        self.assertEqual(result, 'fallback.wav')
        fallback.assert_called_once_with('Это фраза.', str(Path(tmp) / 'audio.wav'), 'windows_sapi', self.command, self.tts)

    def test_warm_and_release_manage_owned_worker(self):
        manager = RecordingManager()
        provider = EchoSapiProvider(manager)
        with patch.object(EchoSapiProvider, '_is_windows', return_value=True):
            provider.warm()
            provider.release()
        self.assertEqual((manager.warmed, manager.released), (1, 1))

    def test_provider_is_not_available_off_windows(self):
        provider = EchoSapiProvider(RecordingManager())
        with patch.object(EchoSapiProvider, '_is_windows', return_value=False):
            self.assertFalse(provider.is_available())


if __name__ == '__main__':
    unittest.main()
