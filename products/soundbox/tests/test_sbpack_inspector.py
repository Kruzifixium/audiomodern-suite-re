"""Synthetic and external-corpus tests for the clean-room pack inspector."""
import os
import struct
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1] / 'models'))
from sbpack_inspector import inspect_sbpack, validate_pack_graph


PACK = os.environ.get('SOUNDBOX_SPECTRA_PACK')


def make_pack(path, *, group_reference='Group A', sample_index=0, include_sample=True):
    pack_xml = f'<Audiomodern.Soundbox_Pack name="Synthetic"><Presets><P name="Preset A"/></Presets><Groups><Audiomodern.Soundbox_Group name="Group A"><S f="{sample_index}">synthetic</S></Audiomodern.Soundbox_Group></Groups><Sounds><S>a.wav</S></Sounds></Audiomodern.Soundbox_Pack>'
    preset_xml = f'<Audiomodern.Soundbox_Preset g0="{group_reference}" g1="" g2="" g3=""/>'
    wav = b'RIFF' + struct.pack('<I', 36) + b'WAVEfmt ' + struct.pack('<IHHIIHH', 16, 1, 2, 48000, 288000, 6, 24) + b'data' + struct.pack('<I', 0)
    with zipfile.ZipFile(path, 'w') as archive:
        archive.writestr('pack.amx', pack_xml)
        archive.writestr('_presets/p0.sbset', preset_xml)
        if include_sample:
            archive.writestr('_samples/s0', wav)


class SoundboxPackInspectorTests(unittest.TestCase):
    def test_synthetic_preset_group_sample_graph(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'synthetic.sbpack'
            make_pack(path)
            result = inspect_sbpack(path)
        self.assertEqual(validate_pack_graph(result), [])
        self.assertEqual(result['presets'][0]['groups'][0], 'Group A')
        self.assertEqual(result['groups'][0]['sound_name'], 'a.wav')
        self.assertEqual(result['sample_metadata'][0]['format'], 'WAV/PCM')
        self.assertEqual(result['sample_metadata'][0]['sample_rate'], 48000)
        self.assertEqual(result['sample_metadata'][0]['bits_per_sample'], 24)

    def test_broken_graph_reports_dangling_group_and_missing_sample(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'synthetic.sbpack'
            make_pack(path, group_reference='Missing', sample_index=3, include_sample=False)
            errors = validate_pack_graph(inspect_sbpack(path))
        self.assertTrue(any('Missing' in error for error in errors), errors)
        self.assertTrue(any('sample index 3' in error for error in errors), errors)
        self.assertTrue(any('sample container 0' in error for error in errors), errors)

    def test_missing_or_unreadable_declared_preset_is_not_a_valid_graph(self):
        for malformed in (False, True):
            with self.subTest(malformed=malformed), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / 'broken.sbpack'
                with zipfile.ZipFile(path, 'w') as archive:
                    archive.writestr('pack.amx', '<Audiomodern.Soundbox_Pack name="Synthetic"><Presets><P name="Preset A"/></Presets><Groups/><Sounds/></Audiomodern.Soundbox_Pack>')
                    if malformed:
                        archive.writestr('_presets/p0.sbset', '<broken')
                errors = validate_pack_graph(inspect_sbpack(path))
                self.assertTrue(any('preset' in error for error in errors), errors)

    def test_sample_metadata_reads_only_bounded_header(self):
        original = zipfile.ZipFile.read
        def no_full_sample_read(archive, name, *args, **kwargs):
            if str(name).startswith('_samples/'):
                raise AssertionError('sample contents must not be read in full')
            return original(archive, name, *args, **kwargs)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'synthetic.sbpack'
            make_pack(path)
            with patch.object(zipfile.ZipFile, 'read', no_full_sample_read):
                result = inspect_sbpack(path)
        self.assertEqual(result['sample_metadata'][0]['format'], 'WAV/PCM')

    @unittest.skipUnless(PACK, 'set SOUNDBOX_SPECTRA_PACK to an external official pack')
    def test_official_pack_graph_and_pcm_headers(self):
        result = inspect_sbpack(PACK)
        self.assertEqual(validate_pack_graph(result), [])
        self.assertEqual([len(result[key]) for key in ('presets','groups','sounds','sample_containers')], [30,58,55,55])
        self.assertEqual({item['format'] for item in result['sample_metadata']}, {'WAV/PCM'})
