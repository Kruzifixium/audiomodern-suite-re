"""Independent per-sample gain smoothing for measured Gatelab 2.0.5.

Verified at 48 kHz, simple mono sequencer, envelope/filter/density disabled.
Host transport phase and additional modulation are outside this model.
"""
from math import isfinite

def _unit(v):
    if not isfinite(v) or not 0<=v<=1:
        raise ValueError('expected finite normalized value')
    return float(v)

class GateEnvelope:
    def __init__(self,smooth,gain=0.):
        self.alpha=.1-.099*_unit(smooth)
        self.gain=_unit(gain)

    def advance(self,target):
        self.gain+=(_unit(target)-self.gain)*self.alpha
        return self.gain

    def process(self,sample,target,wet=1.):
        wet=_unit(wet)
        gain=self.advance(target)
        return sample*((1-wet)+wet*gain)

class StereoGate:
    """Two independent smoothing histories; mono mode shares the left target."""
    def __init__(self,smooth,gains=(0.,0.)):
        if len(gains)!=2:
            raise ValueError('two initial channel gains required')
        self.channels=tuple(GateEnvelope(smooth,g) for g in gains)

    def process(self,samples,targets,wet=1.,stereo=True):
        if len(samples)!=2 or len(targets)!=2:
            raise ValueError('two channel samples and targets required')
        wet=_unit(wet)
        targets=tuple(_unit(t) for t in targets)
        if not stereo:targets=(targets[0],targets[0])
        return tuple(g.process(x,t,wet) for g,x,t in zip(self.channels,samples,targets))
