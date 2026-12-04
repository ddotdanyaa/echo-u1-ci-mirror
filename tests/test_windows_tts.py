"""Portable contract tests; WAV fixtures are not evidence of real speech."""
import importlib.util
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

MODULE = Path(__file__).resolve().parents[1] / 'windows_tts.py'

class WindowsTTSContractTests(unittest.TestCase):
    def module(self):
        self.assertTrue(MODULE.exists(), 'Windows offline adapter is missing')
        spec = importlib.util.spec_from_file_location('windows_tts', MODULE)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_accepts_mono_16bit_pcm_and_returns_rate(self):
        m = self.module()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'voice.wav'
            with wave.open(str(path), 'wb') as w:
                w.setparams((1, 2, 24000, 0, 'NONE', 'not compressed'))
                w.writeframes(b'\x01\x00' * 100)
            self.assertEqual(m.validate_wav(path), 24000)

    def test_rejects_empty_stereo_wrong_width_and_non_wave(self):
        m = self.module()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'bad.wav'
            for channels, width, frames in [(2,2,20),(1,1,20),(1,2,0)]:
                with self.subTest(channels=channels,width=width,frames=frames):
                    with wave.open(str(path),'wb') as w:
                        w.setparams((channels,width,24000,0,'NONE','not compressed'))
                        w.writeframes(b'\x01' * channels * width * frames)
                    with self.assertRaisesRegex(m.TTSError, 'mono|empty|16.bit'):
                        m.validate_wav(path)
            path.write_bytes(b'not a WAV')
            with self.assertRaises(m.TTSError): m.validate_wav(path)

    def test_synthesis_does_not_overwrite_destination_on_failure(self):
        m = self.module()
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)/'out.wav'
            output.write_bytes(b'existing')
            with patch.object(m, 'windows_stage', side_effect=m.TTSError('Russian voice missing')):
                with self.assertRaisesRegex(m.TTSError, 'Russian voice missing'):
                    m.synthesize('Три простых слова', output)
            self.assertEqual(output.read_bytes(), b'existing')

    def test_rejects_blank_and_unbounded_input_before_platform_access(self):
        m = self.module()
        with tempfile.TemporaryDirectory() as tmp:
            for text in ['', '   ', 'x' * 5001]:
                with self.subTest(length=len(text)):
                    with self.assertRaises(m.TTSError):
                        m.synthesize(text, Path(tmp)/'out.wav')

    def test_non_windows_is_actionable(self):
        m = self.module()
        with patch.object(m, 'platform_mode', return_value='unsupported'):
            with self.assertRaisesRegex(m.TTSError, 'Windows|WSL'):
                with m.windows_stage(): pass

    def test_cli_has_check_and_input_output_options(self):
        m = self.module()
        args = m.parser().parse_args(['--input','a','--output','b'])
        self.assertEqual((args.input,args.output),('a','b'))
        self.assertTrue(m.parser().parse_args(['--check']).check)

    def test_native_synthesis_passes_text_by_file_and_atomically_delivers_wav(self):
        m = self.module()
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)/'out.wav'
            supplied = "Три слова $([danger]) ` command"
            def execute(args):
                self.assertIn('-File', args)
                self.assertNotIn(supplied, args)
                source = Path(args[args.index('-InputPath')+1])
                self.assertEqual(source.read_text(encoding='utf-8'), supplied)
                target = Path(args[args.index('-OutputPath')+1])
                with wave.open(str(target),'wb') as w:
                    w.setparams((1,2,24000,0,'NONE','not compressed'))
                    w.writeframes(b'\x01\x00'*100)
                return '{"voice":"Russian test boundary","culture":"ru-RU"}'
            with patch.object(m, 'platform_mode', return_value='windows'), patch.object(m.shutil, 'which', return_value='powershell.exe'), patch.object(m, 'run', side_effect=execute):
                result = m.synthesize(supplied, output)
            self.assertEqual(result['culture'], 'ru-RU')
            self.assertEqual(m.validate_wav(output),24000)

    def test_wsl_stages_under_windows_temp_and_rejects_unc(self):
        m = self.module()
        with tempfile.TemporaryDirectory() as tmp:
            calls=[]
            def execute(args):
                calls.append(args)
                if '-Command' in args: return 'C:\\WindowsTemp\\'
                if args[1]=='-u': return tmp
                return 'C:\\WindowsTemp\\'+Path(args[-1]).name
            with patch.object(m, 'platform_mode', return_value='wsl'), patch.object(m.shutil, 'which', return_value='available'), patch.object(m, 'run', side_effect=execute):
                with m.windows_stage() as (stage, base, convert):
                    self.assertEqual(stage.parent,Path(tmp))
                    self.assertTrue(convert(stage/'input.txt').startswith('C:'))
            with patch.object(m, 'platform_mode', return_value='wsl'), patch.object(m.shutil, 'which', return_value='available'), patch.object(m, 'run', return_value=r'\\network\temp'):
                with self.assertRaisesRegex(m.TTSError,'local Windows drive'):
                    with m.windows_stage(): pass
