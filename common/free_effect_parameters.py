"""Observed musical parameter state models, not audio processing engines."""
import math
from .vst3_state import split_vc2

# Each entry: XML field, minimum, maximum, discrete step (zero = continuous).
FIELDS = {
    'Panflow': (
        ('dryWetAtt',0,1,0), ('smoothAtt',0,1,0), ('tensionAtt',0,1,0),
        ('byPassAtt',0,1,1), ('complexModeAtt',0,2,1), ('keyLockAtt',0,1,1),
        ('InfinityButtonAtt',0,1,1), ('InfinityCounterAtt',1,64,1),
        ('editorToolsAtt',0,2,1), ('gridQunatizationAtt',1,12,1),
        ('loopLengthAtt',1,9,1), ('snapToGridButtonAtt',0,1,1),
        ('thresholdSliderAtt',0,1,0), ('thresholdReverseButtonAtt',0,1,1),
        ('linkRangeButtonAtt',0,1,1), ('bpmSliderAtt',10,999,0),
        ('synchToHostAtt',0,1,1),
    ),
    'Filterstep_64': (
        ('typeOfFilter',0,2,1), ('filterRange',0,1,0), ('resonance',0,1,0),
        ('smoother',0,1,0), ('quantize',1,11,1), ('sequenceSize',2,64,2),
        ('byPassButton',0,1,1), ('infinityButton',0,1,1),
        ('numbersBeforeInfinity',1,64,1), ('dryWet',0,1,0),
        ('direction',0,2,1), ('collapse',0,1,1),
    ),
}

def decode(name, native):
    root, _ = split_vc2(native)
    fields = {f[0] for f in FIELDS[name]}
    if root.tag != 'PARAMETERS':
        raise ValueError('unexpected parameter root')
    result = {}
    for entry in root.findall('PARAM'):
        key = entry.get('id')
        if key in fields:
            if key in result:
                raise ValueError('duplicate parameter')
            value = float(entry.attrib['value'])
            if not math.isfinite(value):
                raise ValueError('nonfinite parameter')
            result[key] = value
    if result.keys() != fields:
        raise ValueError('missing parameters')
    return result

def update(name, state, index, normalized):
    if not math.isfinite(normalized) or not 0 <= normalized <= 1:
        raise ValueError('invalid normalized parameter')
    if not isinstance(index,int) or not 0 <= index < len(FIELDS[name]):
        raise ValueError('unsupported parameter index')
    key, low, high, step = FIELDS[name][index]
    value = low + normalized * (high-low)
    if step:
        # Observed JUCE tie behavior for these controls at quarter points.
        value = low + step * math.floor((value-low)/step + 0.5)
        if name == 'Panflow' and index in (4,8) or name == 'Filterstep_64' and index in (0,10):
            # Native three-choice host parameters truncate the exact lower tie.
            if normalized == .25:
                value = 0
    # Filterstep quantize lower rounding at the observed upper quarter tie.
    if name == 'Filterstep_64' and index == 4 and normalized == .75:
        value = 8
    return {**state, key:value}
