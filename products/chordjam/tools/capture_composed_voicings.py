"""Reproduce the musical-only multi-note trial matrix in an external workspace."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from mutate_musical_state import mutate

def cases(matrix):
    if matrix=='axis':
        return ([(f'scale-{s}',dict(scale=s)) for s in range(42)]
                +[(f'root-{r}',dict(root=r)) for r in range(1,12)]
                +[(f'invert-{c}-{i}',dict(chord=c,invertChord=1,chordInversion=i))
                  for c in (0,2,3) for i in range(9)])
    return ([(f'combined-{s}',dict(scale=s,root=(s*7)%12,chord=(s*11)%52,
                                 invertChord=1,chordInversion=s%9)) for s in range(42)]
            +[(f'chord-{c}',dict(scale=(c*3+1)%42,root=(c*5)%12,chord=c,
                               invertChord=1,chordInversion=(c+3)%9)) for c in range(52)])

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('host','plugin','prefix','base','out'):
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--matrix',choices=('axis','combined'),required=True)
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=False)
    base=args.base.read_bytes()
    env=dict(os.environ,WINEPREFIX=str(args.prefix.resolve()),WINEDEBUG='-all')
    rows=[]
    for name,fields in cases(args.matrix):
        chunk=args.out/(name+'.bin');chunk.write_bytes(mutate(base,fields))
        log=args.out/(name+'.log')
        with log.open('wb') as f:
            p=subprocess.run(['timeout','--kill-after=2s','10s',str(args.host.resolve()),
                              str(args.plugin.resolve()),'all','100',str(chunk.resolve())],
                             env=env,stdout=f,stderr=subprocess.STDOUT)
        raw=log.read_bytes();s=raw.decode(errors='replace');notes={}
        for n,body in re.findall(r'NOTE_BEGIN (\d+)\n(.*?)NOTE_END \1',s,re.S):
            events=[list(bytes.fromhex(m)) for m in re.findall(
                r'MIDI_OUT delta=\d+ bytes=([0-9A-F]{2} [0-9A-F]{2} [0-9A-F]{2})',body)]
            notes[n]=[e for e in events if e[0]&240 in (128,144)]
        rows.append(dict(name=name,fields=fields,exit=p.returncode,notes=notes,
                         sha256=hashlib.sha256(raw).hexdigest()))
        print(name,p.returncode,len(notes),flush=True)
        (args.out/'matrix.json').write_text(json.dumps(rows,indent=2)+'\n')
        if p.returncode!=0 or len(notes)!=12:return 1
    return 0
if __name__=='__main__':raise SystemExit(main())
