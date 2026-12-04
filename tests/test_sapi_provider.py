"""Hermes native registry adapter for the profile's existing Windows SAPI command TTS."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SOURCE = os.environ.get('HERMES_SOURCE')
if SOURCE:
    sys.path.insert(0, SOURCE)
try:
    from echo_sync.sapi_provider import EchoWindowsSapiProvider
except ImportError:
    EchoWindowsSapiProvider = None


@unittest.skipUnless(SOURCE, 'HERMES_SOURCE required for native TTS provider integration')
class EchoSapiProviderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        self.config = {'tts': {'provider': 'windows_sapi', 'providers': {
            'windows_sapi': {'type': 'command', 'format': 'wav',
                             'command': 'python windows_tts.py --input {input_path} --output {output_path}'}}}}
        (self.home / 'config.yaml').write_text(__import__('json').dumps(self.config), encoding='utf-8')

    def with_home(self):
        return patch.dict(os.environ, {'HERMES_HOME': str(self.home)})

    def test_real_registry_interface_schema_and_active_selection(self):
        from agent.tts_provider import TTSProvider
        from hermes_cli.tools_config_providers import _is_provider_active, apply_provider_selection
        provider = EchoWindowsSapiProvider()
        self.assertIsInstance(provider, TTSProvider)
        self.assertEqual(provider.name, 'windows_sapi')
        self.assertEqual(provider.display_name, 'ECHO — Ирина (Windows SAPI)')
        schema = provider.get_setup_schema()
        self.assertEqual(schema, {'name': provider.display_name, 'badge': 'local',
                                 'tag': 'Test Russian speech with a voice sample before relying on it.', 'env_vars': []})
        with self.with_home(), patch.object(provider, '_is_windows', return_value=True):
            self.assertTrue(provider.is_available())
            from agent import tts_registry
            previous = tts_registry.snapshot_registration(provider.name)
            tts_registry.register_provider(provider)
            self.addCleanup(tts_registry.restore_registration, provider.name, provider, previous)
            row = {'name': provider.display_name, 'tts_provider': provider.name}
            self.assertTrue(_is_provider_active(row, self.config))
            self.config['tts']['provider'] = 'edge'
            self.assertFalse(_is_provider_active(row, self.config))
            apply_provider_selection('tts', provider.display_name, self.config)
            self.assertEqual(self.config['tts']['provider'], provider.name)
            self.assertTrue(_is_provider_active(row, self.config))

    def test_synthesize_delegates_only_to_existing_command_runtime_and_forces_wav(self):
        from tools import tts_command_provider
        provider = EchoWindowsSapiProvider()
        with self.with_home(), patch.object(provider, '_is_windows', return_value=True), \
             patch.object(tts_command_provider, '_generate_command_tts', return_value='out.wav') as delegate:
            result = provider.synthesize('Проверка.', str(self.home / 'out.mp3'), format='mp3')
        self.assertEqual(result, 'out.wav')
        args = delegate.call_args.args
        self.assertEqual(args[0], 'Проверка.')
        self.assertEqual(Path(args[1]).suffix.lower(), '.wav')
        self.assertEqual(args[2], 'windows_sapi')
        self.assertEqual(args[3]['type'], 'command')
        from tools.tts_command_provider import _resolve_command_provider_config
        self.assertEqual(_resolve_command_provider_config('windows_sapi', args[4]), args[3])
        self.assertEqual(args[4]['providers']['windows_sapi'], self.config['tts']['providers']['windows_sapi'])

    def test_telemetry_finish_failure_cannot_trigger_fallback_after_success(self):
        from echo_sync.sapi_provider import EchoSapiProvider
        from tools import tts_command_provider
        class Manager:
            calls = 0
            def synthesize(self, text, path):
                self.calls += 1
                return path
        manager = Manager()
        provider = EchoSapiProvider(manager=manager)
        with self.with_home(), patch.object(provider, '_is_windows', return_value=True), \
             patch('echo_sync.tts_telemetry.safe_trace_finish', side_effect=RuntimeError('private telemetry failure')), \
             patch.object(tts_command_provider, '_generate_command_tts') as fallback:
            result = provider.synthesize('Проверка', str(self.home / 'voice.wav'))
        self.assertEqual(result, str(self.home / 'voice.wav'))
        self.assertEqual(manager.calls, 1)
        fallback.assert_not_called()

    def test_trace_context_reset_failure_cannot_replace_successful_tts_result(self):
        from echo_sync.sapi_provider import EchoSapiProvider
        from tools import tts_command_provider
        class Manager:
            calls = 0
            def synthesize(self, text, path):
                self.calls += 1
                return path
        manager = Manager()
        provider = EchoSapiProvider()
        with self.with_home(), patch.object(provider, '_is_windows', return_value=True), \
             patch.object(provider, '_manager', return_value=manager), \
             patch('hermes_constants.get_hermes_home', return_value=self.home), \
             patch('echo_sync.tts_telemetry.reset_trace', side_effect=ValueError('context reset failed')), \
             patch.object(tts_command_provider, '_generate_command_tts') as fallback:
            result = provider.synthesize('Проверка', str(self.home / 'trace.wav'))
        from echo_sync.tts_telemetry import current_trace
        self.assertEqual(result, str(self.home / 'trace.wav'))
        self.assertEqual(manager.calls, 1)
        fallback.assert_not_called()
        self.assertIsNone(current_trace(), 'failed cleanup must clear the current trace before the next worker call')

    def test_missing_or_invalid_command_configuration_fails_closed(self):
        provider = EchoWindowsSapiProvider()
        from tools import tts_command_provider
        for bad in ({}, {'tts': {'providers': {'windows_sapi': {'type': 'command'}}}},
                    {'tts': {'providers': {'windows_sapi': {'type': 'other', 'command': 'x'}}}}):
            (self.home / 'config.yaml').write_text(__import__('json').dumps(bad), encoding='utf-8')
            with self.subTest(bad=bad), self.with_home(), \
                 patch.object(provider, '_is_windows', return_value=True), \
                 patch.object(tts_command_provider, '_generate_command_tts') as delegate:
                self.assertFalse(provider.is_available())
                with self.assertRaises(RuntimeError):
                    provider.synthesize('hello', str(self.home / 'out.mp3'))
                delegate.assert_not_called()

    def test_registration_is_profile_scoped_lazy_and_backwards_compatible(self):
        import json
        import echo_sync.plugin as plugin_module
        class Context:
            def __init__(self, has_tts=True):
                self.providers = []
                self.hooks = []
                self.cli = []
                if has_tts:
                    self.register_tts_provider = self.providers.append
            def get_config(self, key, default=None): return default
            def register_hook(self, *args): self.hooks.append(args)
            def register_middleware(self, *args): self.hooks.append(args)
            def register_cli_command(self, *args): self.cli.append(args)
        (self.home / 'config.yaml').write_text(json.dumps(self.config), encoding='utf-8')
        with self.with_home(), patch.object(EchoWindowsSapiProvider, '_is_windows', return_value=True):
            modern = Context()
            plugin_module.register(modern)
            self.assertEqual([provider.name for provider in modern.providers], ['windows_sapi', 'echo_sapi'])
            self.assertTrue(modern.hooks)
            legacy = Context(has_tts=False)
            plugin_module.register(legacy)
            self.assertEqual(legacy.providers, [])
            self.assertTrue(legacy.hooks)
        (self.home / 'config.yaml').write_text(json.dumps({'tts': {'providers': {}}}), encoding='utf-8')
        with self.with_home(), patch.object(EchoWindowsSapiProvider, '_is_windows', return_value=True):
            no_config = Context()
            import builtins
            real_import = builtins.__import__
            imported_provider = []
            def watch_import(name, *args, **kwargs):
                if name.endswith('.sapi_provider'):
                    imported_provider.append(name)
                return real_import(name, *args, **kwargs)
            with patch('builtins.__import__', side_effect=watch_import):
                plugin_module.register(no_config)
            self.assertEqual(no_config.providers, [])
            self.assertEqual(imported_provider, [])


if __name__ == '__main__':
    unittest.main()
