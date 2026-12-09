"""Independent sample-domain scheduler for observed single-held-input behavior.

Distinct pitches and positive velocities only. Overlapping inputs and random-mode pitch selection are not
yet modeled.
"""
from fractions import Fraction
from math import ceil, floor

BEATS = tuple(Fraction(a,b) for a,b in (
    (4,1),(2,1),(4,3),(1,1),(2,3),(1,2),(1,3),(1,4),
    (1,6),(1,8),(1,12),(1,16),(0,1)))

def _validate(rate,bpm,hold):
    if not isinstance(rate,int) or rate <= 0 or bpm <= 0 or not isinstance(hold,int) or hold <= 0:
        raise ValueError('invalid transport')

def _voices(pitches,velocities):
    if not pitches or len(pitches)!=len(velocities) or len(set(pitches))!=len(pitches):
        raise ValueError('distinct pitch/velocity pairs required')
    if any(not isinstance(p,int) or not 0<=p<=127 for p in pitches) or any(not isinstance(v,int) or not 1<=v<=127 for v in velocities):
        raise ValueError('invalid MIDI voice')

def delayed_chord_events(pitches,velocities,mode,timing,rate,bpm,hold):
    _validate(rate,bpm,hold)
    _voices(pitches,velocities)
    limit = {1:127,2:12}.get(mode)
    if limit is None or len(timing)!=len(pitches) or any(not isinstance(t,int) or not 0<=t<=limit for t in timing):
        raise ValueError('invalid delay settings')
    frames = [rate*t//254 if mode==1 else floor(Fraction(rate*60)/Fraction(str(bpm))*BEATS[t]) for t in timing]
    events = sorted([[t,144,p,v] for t,p,v in zip(frames,pitches,velocities) if t<hold],key=lambda e:e[0])
    return events + [[hold,128,p,0] for p,t in zip(pitches,frames) if t<hold]

def arp_step_frames(length,rate,bpm,hold,swing=0):
    _validate(rate,bpm,hold)
    if not isinstance(length,int) or not 0<=length<12:
        raise ValueError('invalid arp length')
    if not isinstance(swing,int) or not 0<=swing<=127:
        raise ValueError("invalid swing")
    period=Fraction(rate*60)/Fraction(str(bpm))*BEATS[length]
    times=(ceil((n+Fraction(swing,254)*(n%2))*period) for n in range(ceil(Fraction(hold,1)/period)))
    return [t for t in times if t<hold]

def arp_events(pitches,velocities,mode,length,rate,bpm,hold,swing=0):
    _voices(pitches,velocities)
    if mode not in (1,2,3,4,5):
        raise ValueError('random/unknown mode not deterministic')
    frames=arp_step_frames(length,rate,bpm,hold,swing)
    order=list(range(len(pitches)))
    if mode in (2,4): order.reverse()
    if mode in (3,4): order+=order[-2:0:-1]
    result=[]
    active=[]
    for i,t in enumerate(frames):
        result.extend([t,128,pitches[k],0] for k in active)
        active=order if mode==5 else [order[i%len(order)]]
        result.extend([t,144,pitches[k],velocities[k]] for k in active)
    result.extend([hold,128,pitches[k],0] for k in active)
    return result
