"""Probe the ordinary musical controls of a user-supplied VST2 trial."""
import argparse,hashlib,json,os,re,subprocess
from pathlib import Path
from mutate_musical_state import mutate

def cases():
    common=dict(chord=3,invertChord=1,chordInversion=2,absoluteVelocity=1,velocities='20;40;60;80;100')
    for mode in range(1,6):
        yield f'inverted-arp-{mode}',dict(common,chordMode=0,arpeggiatorMode=mode,arpeggiatorNoteLength=7,arpeggiatorSwing=0),128,48000,117
    for v in (0,25,50,75,100):
        yield f'swing-{v}',dict(common,chordMode=0,arpeggiatorMode=1,arpeggiatorNoteLength=7,arpeggiatorSwing=v),128,44100,120
    for mode in (1,2):
        for hold in (1,8,128):
            yield f'release-{mode}-{hold}',dict(common,chordMode=mode,timings='0;32;64;96;127',syncTimings='12;11;10;9;8'),hold,44100,120
    yield 'ties',dict(common,chordMode=1,timings='25;25;0;0;25'),128,48000,120

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('host','plugin','prefix','base','out'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=False)
    base=a.base.read_bytes()
    rows=[]
    for name,fields,hold,rate,bpm in cases():
        chunk=a.out/(name+'.bin');chunk.write_bytes(mutate(base,fields))
        log=a.out/(name+'.log')
        with log.open('wb') as f:
            r=subprocess.run(['timeout','--kill-after=2s','12s',str(a.host.resolve()),str(a.plugin.resolve()),'60','100',str(chunk.resolve()),str(hold),str(rate),str(bpm)],env=dict(os.environ,WINEPREFIX=str(a.prefix.resolve()),WINEDEBUG='-all'),stdout=f,stderr=subprocess.STDOUT)
        raw=log.read_bytes()
        ev=[]
        for t,delta,b in re.findall(rb'MIDI_OUT frame=(\d+) delta=(\d+) bytes=([0-9A-F]{2} [0-9A-F]{2} [0-9A-F]{2})',raw):
            x=list(bytes.fromhex(b.decode()))
            if x[0]&240 in (128,144):ev.append([int(t)+int(delta),*x])
        rows.append(dict(name=name,fields=fields,hold=hold,rate=rate,bpm=bpm,exit=r.returncode,events=ev,sha256=hashlib.sha256(raw).hexdigest()))
        print(name,r.returncode,len(ev),ev[:8],flush=True)
        (a.out/'matrix.json').write_text(json.dumps(rows,indent=2)+'\n')
        if r.returncode not in (0,6):return 1
    return 0
if __name__=='__main__':raise SystemExit(main())
