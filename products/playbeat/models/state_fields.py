"""Read-only decoder for experimentally identified Playbeat 4.2.2 fields.

The markers below are observed serialized field identifiers plus type/length
tags, not assumed constant offsets. Only captures with exactly eight occurrences
of each track field are supported. This is not a full amst format parser.
"""
from dataclasses import dataclass
import math
import re
import struct

_TRACK_FIELDS = {
    'volume': ('8f69e02e110400000003', '<f'),
    'pan': ('ecee554f100101', '<b'),
    'quantization': ('04c88bfb100104', '<B'),
    'filter_frequency': ('af34ec77110400000003', '<f'),
    'filter_resonance': ('a508fec8110400000003', '<f'),
    'mute': ('549f06d6100100', '<B'),
    'solo': ('4a4b63e9100100', '<B'),
    'filter_active': ('29158d6f100100', '<B'),
    'unknown_restore_marker': ('0a52664e100102', '<B'),
}
_GLOBAL_FIELDS = {
    'master_volume': ('0c67ed30110400000003', '<f'),
    'complexity': ('184793c2100102', '<B'),
}

@dataclass(frozen=True)
class Track:
    volume: float
    pan: int
    quantization: int
    filter_frequency: float
    filter_resonance: float
    mute: bool
    solo: bool
    filter_active: bool
    unknown_restore_marker: int

@dataclass(frozen=True)
class Capture:
    master_volume: float
    complexity: int
    tracks: tuple[Track,...]


def locate_fields(raw:bytes)->dict:
    if len(raw)<17 or raw[:4]!=b'amst':
        raise ValueError('unsupported state header')
    result={}
    for fields,count in ((_TRACK_FIELDS,8),(_GLOBAL_FIELDS,1)):
        for name,(marker,fmt) in fields.items():
            positions=tuple(m.end() for m in re.finditer(re.escape(bytes.fromhex(marker)),raw))
            width=struct.calcsize(fmt)
            if len(positions)!=count or any(p+width>len(raw) for p in positions):
                raise ValueError(f'unsupported or ambiguous field layout: {name}')
            result[name]=(positions,width)
    if not all(result['mute'][0][i]<result['solo'][0][i]<result['quantization'][0][i]<result['volume'][0][i]<result['pan'][0][i]<result['filter_active'][0][i]<result['filter_frequency'][0][i]<result['filter_resonance'][0][i]<result['unknown_restore_marker'][0][i] for i in range(8)):
        raise ValueError('unsupported track field ordering')
    return result


def parse_capture(raw:bytes)->Capture:
    loc=locate_fields(raw)
    def value(name,i):
        fmt=(_TRACK_FIELDS|_GLOBAL_FIELDS)[name][1]
        v=struct.unpack_from(fmt,raw,loc[name][0][i])[0]
        if isinstance(v,float) and not math.isfinite(v):raise ValueError('non-finite field')
        if name in ('mute','solo','filter_active'):
            if v not in (0,1):raise ValueError('invalid boolean')
            return bool(v)
        return v
    return Capture(value('master_volume',0),value('complexity',0),
                   tuple(Track(**{k:value(k,i) for k in _TRACK_FIELDS}) for i in range(8)))
