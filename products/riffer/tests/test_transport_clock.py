"""Recompute start/stop, repeat and clock evidence from pristine VST3 captures."""
from collections import Counter
import csv
import hashlib
import json
import os
from pathlib import Path
import unittest

ROOT=os.environ.get('RIFFER_NATIVE_RUNTIME_DIR')
def read(path,digest):
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=digest:raise AssertionError('capture identity changed')
    return [(int(r['frame']),int(r['status'],16),int(r['data1'],16),int(r['data2'],16))
            for r in csv.DictReader(raw.decode().splitlines())]

def notes(rows):
    return [r for r in rows if r[1]&240==144 and r[3]>0]

def active_after(rows):
    active=Counter()
    for _,s,n,v in rows:
        key=(s&15,n)
        if s&240==144 and v:active[key]+=1
        elif s&240==128 or (s&240==144 and not v):
            active[key]=max(0,active[key]-1)
        elif s&240==176 and n in (120,123):
            for k in active:
                if k[0]==s&15:active[k]=0
    return +active

@unittest.skipUnless(ROOT,'external Riffer native evidence required')
class RifferTransportClock(unittest.TestCase):
    def test_multi_tempo_with_anomaly_retention(self):
        p=Path(ROOT)/'midi-transport-20261209'
        digests=('662b944316bba241bc9c21ed14e1e2d2335a3387568363948e0e2f9084c0b921',
                 'a8c19bab2b8e32e9a58eb44dc723cdd19b6ba0b87053798f3b229c712dc986e7',
                 '789a290d34a6ddc43cca1f56930bf56849b203d3439d3b4ad28a645ac75f398a',
                 '7cc9ebe558f34666f0df347061762b1f9bfee3afca1dead3f57ab056a3d6c929')
        for j,bpm in enumerate((60,90,120,180)):
            rows=read(p/f'{j}.csv',digests[j])
            self.assertEqual(len(rows),(431,265,405,611)[j])
            self.assertFalse(active_after(rows))
            self.assertGreater(rows[0][0],24000)
            self.assertLess(rows[-1][0],480000)
            a=json.loads((p/f'{j}.ack').read_text())
            self.assertEqual(a['bpm'],bpm)
            self.assertTrue(a['before_stop']['playing'])
            self.assertFalse(a['after_stop']['playing'])
            ns=notes(rows);first=ns[0][0];step=720000/bpm
            early=[(round((t-first)/step),s&15,n,v) for t,s,n,v in ns
                   if abs(t-first-round((t-first)/step)*step)<=2 and t-first<24*step]
            # Same first 9 musical events, despite extra observed retriggers.
            if j==0:reference=early
            else:self.assertEqual(early,reference)
            self.assertTrue(any(abs(t-first-round((t-first)/step)*step)>2 for t,*_ in ns))
    def test_clock_repeat_exact_and_releases(self):
        p=Path(ROOT)/'midi-clock-20261209'
        digests=('86fbfc48373bc4a4c70f6470092a8671634fcce79ceb8a9324265098c8cda4c8',
                 '0b722c3b7933f8d78b6846e24c5819794b48f6dba5e42aa73737734bf512f916')
        normalized=[]
        for j,d in enumerate(digests):
            r=read(p/f'{j}.csv',d);self.assertEqual(len(r),413)
            self.assertIn('EVENTS 413 DROPPED 0 XRUNS 0 GAPS 0',(p/f'{j}.log').read_text())
            self.assertFalse(active_after(r))
            first=r[0][0]
            rr=[(t-first,s,n,v) for t,s,n,v in r]
            normalized.append(rr)
            ns=notes(rr);self.assertEqual(len(ns),42)
            self.assertTrue(all(abs(t-round(t/6000)*6000)<=1 for t,*_ in ns))
            # The captured pattern has 32 sixteenth steps and 18 positive notes.
            self.assertEqual([(t+192000,s,n,v) for t,s,n,v in ns[:18]],ns[18:36])
            self.assertEqual([(t+384000,s,n,v) for t,s,n,v in ns[:6]],ns[36:])
        self.assertEqual(*normalized)
        self.assertIn('CLOSE True',(p/'host.log').read_text())
