"""Independent static biquad model; native evidence at 48 kHz is tested separately.

The default Filterstep response identifies a lowpass at 3000 Hz, Q=8.
This does not model its sequencer, parameter interpolation or randomization.
"""
import math

class Biquad:
    def __init__(self, sample_rate, frequency, q, mode):
        if not all(math.isfinite(x) for x in (sample_rate, frequency, q)):
            raise ValueError('nonfinite filter parameter')
        if not 0 < frequency < sample_rate/2 or q <= 0:
            raise ValueError('frequency or Q outside range')
        w = 2*math.pi*frequency/sample_rate
        c, s = math.cos(w), math.sin(w)
        alpha = s/(2*q)
        if mode == 'lowpass':
            b = ((1-c)/2, 1-c, (1-c)/2)
        elif mode == 'highpass':
            b = ((1+c)/2, -(1+c), (1+c)/2)
        elif mode == 'bandpass':
            b = (s/2, 0, -s/2)  # constant skirt gain; peak gain = Q
        else:
            raise ValueError('unsupported filter mode')
        inv = 1/(1+alpha)
        self.b0,self.b1,self.b2 = (v*inv for v in b)
        self.a1,self.a2 = 2*c*inv, -(1-alpha)*inv
        self.x1=self.x2=self.y1=self.y2=0.

    def process(self, x, wet=1.):
        if not 0 <= wet <= 1:
            raise ValueError('wet must be between zero and one')
        y = self.b0*x+self.b1*self.x1+self.b2*self.x2+self.a1*self.y1+self.a2*self.y2
        self.x2,self.x1=self.x1,x
        self.y2,self.y1=self.y1,y
        return (1-wet)*x+wet*y

def from_filterstep_state(sample_rate, state):
    """Static no-pattern behavior observed at 48 kHz, not a sequenced filter."""
    mode_id = state['typeOfFilter']
    if mode_id not in (0,1,2):
        raise ValueError('unsupported Filterstep mode')
    range_, res = state['filterRange'], state['resonance']
    if not (0 <= range_ <= 1 and 0 <= res <= 1):
        raise ValueError('normalized field outside range')
    frequency = 5000-4000*range_ if mode_id == 2 else 500
    q = math.floor(1+14*res)
    return Biquad(sample_rate,frequency,q,('highpass','bandpass','lowpass')[int(mode_id)])
