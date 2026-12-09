"""Native audio captures at 48 kHz, excluding host transport latency and warmup."""
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import unittest

from common.vst3_state import decode_host_component
from common.free_effect_parameters import decode
from products.filterstep.models.biquad import Biquad

ROOT = os.environ.get('FREE_EFFECT_AUDIO_DIR')
DIGESTS = {
    'Panflow': (
        '67dffb5e56e2f3fe42d889213bad68b4df361831581d9e92d8a93601e6c15205',
        '67dffb5e56e2f3fe42d889213bad68b4df361831581d9e92d8a93601e6c15205',
        '37b2c19722169657c11fe74991d6fd197bf6de5ed5d79708525136c8a37ceb68',
    ),
    'Filterstep_64': (
        '9013074eb2a69a0dc4c6396b95acfd766290e03a0bcf881b03b231ae8cd9bae8',
        'd5e266c717d20de6d253915d56e36c70cafdf1880f08ea00749e2d05b10d5fdf',
        '89c712750c2e416a285a0827da7555b459f04d251416f27559c0f4901a08d864',
    ),
}

@unittest.skipUnless(ROOT, 'external native audio evidence required')
class NativeFreeAudio(unittest.TestCase):
    def test_default_dsp_and_mix(self):
        for name, hashes in DIGESTS.items():
            p = Path(ROOT) / name
            self.assertIn('CLOSE True', (p/'host.log').read_text())
            for j, wet in enumerate((0., 1., .5)):
                with self.subTest(product=name, wet=wet):
                    raw = (p/f'{j}.f32').read_bytes()
                    self.assertEqual(hashlib.sha256(raw).hexdigest(), hashes[j])
                    self.assertEqual(len(raw), 192000 * 3 * 4)
                    ack = json.loads((p/f'{j}.ack').read_text())
                    idx = 0 if name == 'Panflow' else 9
                    self.assertEqual(ack['request'], [[idx, wet]])
                    self.assertEqual(ack['readback'][0][:2], [idx, wet])
                    self.assertEqual(ack['native_wet'], wet)
                    self.assertTrue(ack['transport']['playing'])
                    self.assertEqual(ack['transport']['bpm'], 120.)
                    native = decode(name, decode_host_component((p/f'{j}.chunk').read_text()))
                    self.assertEqual(native['dryWetAtt' if name == 'Panflow' else 'dryWet'], wet)
                    frames = list(struct.iter_unpack('<fff', raw))
                    self.assertTrue(all(math.isfinite(x) for f in frames for x in f))
                    self.assertTrue(all(f[1] == f[2] for f in frames))
                    lag = 1024
                    f = Biquad(48000, 3000, 8, 'lowpass')
                    errors = []
                    for i in range(len(frames) - lag):
                        x = frames[i][0]
                        y = frames[i + lag][1]
                        z = x if name == 'Panflow' else f.process(x, wet)
                        if i >= 8192:
                            errors.append(z - y)
                    rms = math.sqrt(math.fsum(e*e for e in errors)/len(errors))
                    if name == 'Panflow' or not wet:
                        self.assertEqual(rms, 0)
                    else:
                        self.assertLess(rms, 3e-7)
                        self.assertLess(max(map(abs, errors)), 2e-6)

class BiquadUnit(unittest.TestCase):
    def test_dc_and_dry(self):
        f = Biquad(48000, 3000, 8, 'lowpass')
        self.assertEqual(f.process(.123, 0), .123)
        for _ in range(4096):
            v = f.process(.5)
        self.assertAlmostEqual(v, .5, places=10)
    def test_invalid(self):
        for freq, q, mode in ((0,8,'lowpass'), (24000,8,'lowpass'), (3000,0,'lowpass'), (3000,8,'invalid')):
            with self.assertRaises(ValueError):
                Biquad(48000,freq,q,mode)
        with self.assertRaises(ValueError):
            Biquad(48000,3000,8,'lowpass').process(1,1.1)

AXIS = os.environ.get('FILTERSTEP_AUDIO_AXIS_DIR')
GRID = os.environ.get('FILTERSTEP_AUDIO_GRID_DIR')

@unittest.skipUnless(AXIS and GRID, 'external Filterstep axis and grid captures required')
class FilterstepStaticAxis(unittest.TestCase):
    def test_native_static_filter_matrix(self):
        from products.filterstep.models.biquad import from_filterstep_state
        axis = [(0,.5,.5), (1,.5,.5), (2,.5,.5), (2,.5,0), (2,.5,.25), (2,.5,.75), (2,.5,1), (2,.25,.5), (2,.75,.5)]
        grid = [(t,v,.5) for t in (0,1,2) for v in (0,.13,1)]+[(2,.5,v) for v in (.01,.11,.33,.83)]
        hashes = (
            ('c624fd3bf958a5f0077c87dbc396c50c69196120aab80e7f2836f143177748cb',
             '5d5ab59f7f5c11fe7a95c7cdb99d296921b9a824e0a8211a44c8f83f80c59637',
             'd858931b5bc90aae2964db74009eb83b105fd0c80bacbc7d4ceeb8c7e15ca648',
             '03863e6873d100b990039f04695a6ae0cd27f2f25b5d7bbf0ffb849581e964db',
             '6fd119fd9bc48176b441f557b451f80fbd6297ccbb81b3a03e5e9e482a3d6dab',
             'aa133ae950c2ef2d8aa381180ec0125923589350cc9691248a312195a5309704',
             'bd0c371dcefc8231f426c17476604fcd26c1fd05d1e911b6862f6f9e8d16d9d4',
             'b43c4edac6d0a460f4f320ab1be8d76da07ea7694f9e0ae5a36ae51b1f1acf2d',
             'b011114060d9130387aafb67926af8a1f6ece0691d69b1c32dd8088a4a5ab0d8'),
            ('3a0f862e7b3d1ac05face2d144024af9c2ea8f00d7bad5526014563d4ed416f5',
             'c624fd3bf958a5f0077c87dbc396c50c69196120aab80e7f2836f143177748cb',
             'c624fd3bf958a5f0077c87dbc396c50c69196120aab80e7f2836f143177748cb',
             '5d5ab59f7f5c11fe7a95c7cdb99d296921b9a824e0a8211a44c8f83f80c59637',
             '5d5ab59f7f5c11fe7a95c7cdb99d296921b9a824e0a8211a44c8f83f80c59637',
             'b49e2704bd5be2253a3aee199c61b71273d2720531e65d947e5844deff1a1c2d',
             '8f35be659cadf72ff71670bfbf018211901ad4dc228dc7053646873f9e8bc4a5',
             '31fa06a0fa4617248c79bcfce9551bbb569bdf2c6630bfb2dfdcdc0cf199909c',
             '00991c44855f73f7123757113ba000cf80a53dae6bd77e187495f29281640ab4',
             '723de5739236cf9ed41be331ae205209d12ce234e2c9fd0ed5be16e40300c6c0',
             '27c9b04a368940722caed8fdfaaa6f44ac8086bb0c13d403e676892afc98bee0',
             'f3b813389afce4fe0ac0472b0b571c7a1ae037f41a5e45433929cb117e41daca',
             '0ba60ac5783e9e3c16ca8809ae2e057c439e68fcde36c14c502e3874213e8825'),
        )
        for directory,cases,digests in zip((AXIS,GRID),(axis,grid),hashes):
            p=Path(directory)/'Filterstep_64'
            self.assertIn('CLOSE True',(p/'host.log').read_text())
            self.assertEqual(len(cases),len(digests))
            for j,(mode,range_,res) in enumerate(cases):
                with self.subTest(directory=directory,case=j):
                    raw=(p/f'{j}.f32').read_bytes()
                    self.assertEqual(hashlib.sha256(raw).hexdigest(),digests[j])
                    self.assertEqual(len(raw),192000*3*4)
                    ack=json.loads((p/f'{j}.ack').read_text())
                    self.assertEqual(ack['request'],[[0,mode/2],[1,range_],[2,res],[9,1]])
                    self.assertTrue(ack['transport']['playing'])
                    self.assertEqual(ack['native_wet'],1.)
                    state=decode('Filterstep_64',decode_host_component((p/f'{j}.chunk').read_text()))
                    self.assertEqual(state['typeOfFilter'],mode)
                    self.assertAlmostEqual(state['filterRange'],range_,places=6)
                    self.assertAlmostEqual(state['resonance'],res,places=6)
                    f=from_filterstep_state(48000,state)
                    a=list(struct.iter_unpack('<fff',raw))
                    errors=[]
                    for i in range(len(a)-1024):
                        y=f.process(a[i][0])
                        if i>=8192:errors.append(y-a[i+1024][1])
                    rms=math.sqrt(math.fsum(e*e for e in errors)/len(errors))
                    self.assertLess(rms,1e-6)
                    self.assertLess(max(map(abs,errors)),1e-5)
