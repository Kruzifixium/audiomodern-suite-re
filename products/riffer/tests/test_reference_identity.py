"""The static address assertions must use the recorded pristine executable."""
import hashlib
import importlib
import os
import unittest
from pathlib import Path


PRISTINE_SHA256 = '56a0f649f4198304ec92bb603d24991a40480583c0ff24f727bf6956fc891f79'
REFERENCE = Path(os.environ.get('RIFFER_REFERENCE_BIN', Path.home() / '.local/opt/audiomodern/riffer4/Riffer 4.orig-20261205'))
STATIC_MODULES = (
    'test_amsequencer_virtual_slots', 'test_compact_event_boundary',
    'test_compact_event_materializer', 'test_compact_record_fields',
    'test_descriptor_lane_roles', 'test_root_fallback',
)


class ReferenceIdentityTests(unittest.TestCase):
    def test_static_tests_select_the_same_pristine_reference(self):
        for name in STATIC_MODULES:
            with self.subTest(module=name):
                self.assertEqual(importlib.import_module(name).BIN, REFERENCE)

    @unittest.skipUnless(REFERENCE.is_file(), 'pristine reference binary unavailable')
    def test_reference_digest_matches_recorded_pristine_artifact(self):
        with REFERENCE.open('rb') as stream:
            self.assertEqual(hashlib.file_digest(stream, 'sha256').hexdigest(), PRISTINE_SHA256)
