"""Run each product's stdlib test suite in its own interpreter.

Supply the external evidence root explicitly for a reproducible full replay.
No external dependencies, binary execution or proprietary artifacts are added.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PRODUCTS = ('riffer', 'chordjam', 'soundbox', 'gatelab', 'playbeat', 'freezr', 'loopmix', 'suite')
CHILD = '''import sys, unittest
suite = unittest.defaultTestLoader.discover(sys.argv[1])
result = unittest.TextTestRunner(verbosity=2).run(suite)
raise SystemExit(0 if result.wasSuccessful() and (sys.argv[2] != 'strict' or not result.skipped) and result.testsRun else 1)
'''


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lab-root', type=Path, help='external audiomodern-re research workspace')
    parser.add_argument('--reference-bin', type=Path, help='pristine Riffer 4.1.0 ELF')
    parser.add_argument('--strict', action='store_true', help='fail if any product skips a test')
    args = parser.parse_args()
    env = os.environ.copy()
    if args.lab_root:
        lab = args.lab_root.resolve()
        soundbox = lab / 'products/soundbox'
        spectra = soundbox / 'free-packs/range-probe/spectra'
        paths = {
            'CHORDJAM_AUDIT_DIR': lab / 'products/chordjam/runtime/audit-20261208',
            'CHORDJAM_HOST_V3_DIR': lab / 'products/chordjam/runtime/host-v3-20261208',
            'CHORDJAM_HOST_V2_DIR': lab / 'products/chordjam/runtime/host-v2-20261208',
            'CHORDJAM_MATRIX_TSV': lab / 'products/chordjam/vst2_harness/matrix.tsv',
            'CHORDJAM_HOST_V4_DIR': lab / 'products/chordjam/runtime/host-v4-20261209',
            'CHORDJAM_HOST_V5_DIR': lab / 'products/chordjam/runtime/host-v5-20261209',
            'CHORDJAM_HOST_V6_DIR': lab / 'products/chordjam/runtime/host-v6-20261209',
            'CHORDJAM_HOST_V7_DIR': lab / 'products/chordjam/runtime/host-v7-20261209',
            'CHORDJAM_HOST_V8_DIR': lab / 'products/chordjam/runtime/host-v8-20261209',
            'FREE_EFFECT_AUDIO_DIR': lab / 'suite-audio-free-20261209',
            'FILTERSTEP_AUDIO_AXIS_DIR': lab / 'suite-audio-filter-axis-20261209',
            'FILTERSTEP_AUDIO_GRID_DIR': lab / 'suite-audio-filter-grid-20261209',
            'FREE_EFFECT_AXIS_DIR': lab / 'suite-audit-bridge-home/axis-free-20261209',
            'SUITE_AUDIO_V2_DIR': lab / 'suite-audio-v2',
            'SUITE_VST3_EVIDENCE_DIR': lab / 'suite-audit-bridge-home',
            'GATELAB_AUDIO_EVIDENCE_DIR': lab / 'suite-audio-runtime',
            'GATELAB_STEP_DIR': lab / 'suite-gatelab-step-20261209',
            'GATELAB_STEREO_DIR': lab / 'suite-gatelab-stereo-20261209',
            'GATELAB_EVIDENCE_DIR': lab / 'products/gatelab/runtime-audit-bridge-home',
            'RIFFER_NATIVE_RUNTIME_DIR': lab / 'riffer-4.1.0/runtime-20261208-pristine',
            'LOOPMIX_SAMPLE_DIR': lab / 'suite-audit-wineprefix/drive_c/users/kruzi/Documents/Audiomodern/Loopmix_Trial',
            'LOOPMIX_NATIVE_DIR': lab / 'suite-audit-bridge-home/Loopmix_Trial-evidence',
            'LOOPMIX_PRESET_DIR': lab / 'suite-audit-wineprefix/drive_c/users/kruzi/AppData/Roaming/Audiomodern/Loopmix_Trial/Presets/Factory',
            'RIFFER_EVIDENCE_DIR': lab / 'riffer-4.1.0/evidence',
            'SOUNDBOX_AUDIO_EVIDENCE_DIR': soundbox / 'evidence/spectra-nonzero-audio-2026-12-05',
            'SOUNDBOX_PACK_AMX': spectra / 'inspect/pack.amx',
            'SOUNDBOX_GROUP_FIXTURE': soundbox / 'evidence/spectra-import-2026-12-05/SOL_Aqua.sbgrp',
            'SOUNDBOX_SPECTRA_PACK': spectra / 'Spectra.sbpack',
        }
        missing = [f'{key}: {path}' for key, path in paths.items() if not path.exists()]
        if missing:
            parser.error('missing explicit lab inputs: ' + '; '.join(missing))
        env.update({key: str(path) for key, path in paths.items()})
    if args.reference_bin:
        if not args.reference_bin.is_file():
            parser.error('reference binary does not exist')
        env['RIFFER_REFERENCE_BIN'] = str(args.reference_bin.resolve())
    failed = []
    for product in PRODUCTS:
        print(f'\n=== {product} ===', flush=True)
        status = subprocess.run([sys.executable, '-c', CHILD, str(ROOT / 'tests' if product == 'suite' else ROOT / 'products' / product / 'tests'), 'strict' if args.strict else 'normal'], cwd=ROOT, env=env, check=False)
        if status.returncode:
            failed.append(product)
    print('\nSUITE: ' + ('FAILED: ' + ', '.join(failed) if failed else 'PASS'), flush=True)
    return int(bool(failed))


if __name__ == '__main__':
    raise SystemExit(main())
