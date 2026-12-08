"""Freezr 1.0.4 observed sequencer header, read-only.

Unknown bytes remain in raw; decoding these fields does not reconstruct DSP.
"""
from dataclasses import dataclass
import struct
import math
from common.vst3_state import split_vc2
from common.juce_memoryblock import decode_memory_block

QUANTIZATION=('1/1','1/2','1/2T','1/4D','1/8','1/16','1/32','1/64')

def quantization_label(code:int)->str:
    if code not in range(0,16,2):raise ValueError('unverified quantization code')
    return QUANTIZATION[code//2]

@dataclass(frozen=True)
class State:
    wet:float
    gate:float
    quantization_code:int
    motion_code:int
    stereo:bool
    length_code:int
    link_stereo:bool
    smooth:float
    infinity_steps:int
    infinity_active:bool
    complexity:float
    lock_steps:bool
    filter_frequency:float
    resonance:float
    filter_type:int
    filter_active:bool
    raw:bytes


def parse_state(raw:bytes)->State:
    if len(raw)!=61:raise ValueError('unsupported sequencer header length')
    def num(fmt,offset):
        x=struct.unpack_from(fmt,raw,offset)[0]
        if not math.isfinite(x):raise ValueError('nonfinite value')
        return x
    def boolean(i):
        if raw[i] not in (0,1):raise ValueError('invalid boolean')
        return bool(raw[i])
    return State(num('<d',0),num('<d',8),raw[16],raw[17],boolean(18),raw[19],
                 boolean(20),num('<d',21),raw[30],boolean(31),num('<d',32),
                 boolean(40),num('<f',42),num('<f',46),raw[50],boolean(51),raw)


def parse_component(raw:bytes)->tuple[State,bytes]:
    root,_=split_vc2(raw)
    if root.tag!='audiomodern.freezr_State':raise ValueError('unsupported native state')
    seq=root.find('sequencer')
    if seq is None:raise ValueError('missing sequencer')
    return parse_state(decode_memory_block(seq.attrib['state'])),decode_memory_block(seq.attrib['allStepsData'])


def length_label(code:int)->int:
    if code not in range(6):raise ValueError('unverified length code')
    return 2<<code


def motion_label(code:int)->str:
    if code not in range(3):raise ValueError('unverified motion code')
    return ('FORWARD','BACKWARD','PING-PONG')[code]


def filter_label(code:int)->str:
    if code not in range(3):raise ValueError('unverified filter code')
    return ('LP','BP','HP')[code]
