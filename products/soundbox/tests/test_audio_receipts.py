"""Recompute the original native Soundbox capture metrics; no audio assets in Git."""
import hashlib
import math
import os
from pathlib import Path
import struct
import unittest

EVIDENCE=os.environ.get('SOUNDBOX_AUDIO_EVIDENCE_DIR')


def measure_float_wave(raw):
    if raw[:4]!=b'RIFF' or raw[8:12]!=b'WAVE':
        raise ValueError('not RIFF/WAVE')
    if struct.unpack_from('<I',raw,4)[0]+8!=len(raw):
        raise ValueError('invalid RIFF size')
    pos=12
    chunks={}
    while pos+8<=len(raw):
        tag,size=struct.unpack_from('<4sI',raw,pos)
        start=pos+8
        if start+size>len(raw):
            raise ValueError('truncated chunk')
        if tag in (b'fmt ',b'data'):
            if tag in chunks:raise ValueError('duplicate format/data chunk')
            chunks[tag]=raw[start:start+size]
        pos=start+size+(size&1)
    if pos!=len(raw):raise ValueError('invalid chunk boundary')
    fmt,ch,sr,rate,align,bits=struct.unpack_from('<HHIIHH',chunks[b'fmt '])
    if (fmt,ch,sr,rate,align,bits)!=(3,2,48000,384000,8,32):
        raise ValueError('unexpected capture format')
    pcm=chunks[b'data']
    if len(pcm)%align or not pcm:raise ValueError('invalid PCM size')
    samples=[x[0] for x in struct.iter_unpack('<f',pcm)]
    if not all(map(math.isfinite,samples)):raise ValueError('non-finite sample')
    return len(samples), math.sqrt(math.fsum(x*x for x in samples)/len(samples)), max(map(abs,samples))


@unittest.skipUnless(EVIDENCE,'external native PCM receipt not configured')
class NativeAudioReceipt(unittest.TestCase):
    def test_native_spectra_audio_contrast(self):
        results={}
        for name,digest,count in [
            ('baseline.wav','74c9c5129bbcdc598f7dd04d1bdba4dd4c8edb42753dc20ef895fb20fdf5ea10',377856),
            ('note.wav','a17934236deec5f734e1fd08c81f80f6fed9d5a565243095668c7f1c6fa2650d',942080)]:
            raw=(Path(EVIDENCE)/name).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(),digest)
            n,rms,peak=measure_float_wave(raw)
            self.assertEqual(n,count)
            results[name]=(rms,peak)
        self.assertAlmostEqual(results['baseline.wav'][0],0.000247,places=6)
        self.assertAlmostEqual(results['note.wav'][0],0.025936,places=6)
        self.assertAlmostEqual(results['note.wav'][1],0.1196,places=4)
        self.assertGreater(results['note.wav'][0]/results['baseline.wav'][0],100)
