"""Read-only interoperability model for the observed Gatelab 2.0.5 VST3 state.

The outer XML wrapper is produced by the JUCE host. Its IComponent payload
uses JUCE MemoryBlock's length-prefixed, little-endian six-bit encoding.
The native component in this capture is itself a VC2! XML block.
The same MemoryBlock format is also verified in Soundbox Group-S.
"""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

ROOT = str(Path(__file__).resolve().parents[3])
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from common.juce_memoryblock import ALPHABET, decode_memory_block, encode_memory_block
from common.vst3_state import split_vc2, parse_vc2, decode_host_component
CONTROLS = ('Dry Wet','Shuffle','Smoother','Complexity','Sequence Length',
    'Sequence Quantization','Motion','Infinity Steps','Infinity Active',
    'Dis Enabled','Grow Enabled','Dis Grow Steps','Stereo Sequencers',
    'Link Stereo Sequencers','Lock Steps Active','Bypass','Frequency Filter',
    'Resonance','Filter Active','Filter Type','Density Count','Density Enabled',
    'Flow Mode','Global Random','Envelope_Enabled','Envelope_Gate',
    'Envelope_Attack','Envelope_Decay','Envelope_Sustain','Envelope_Release','Bypass')


def parameter_name(index:int)->str:
    if not 0 <= index < 2111:
        raise ValueError('parameter index outside observed host domain')
    if index < len(CONTROLS):
        return CONTROLS[index]
    ch, slot = divmod(index-len(CONTROLS),130)
    return f'MIDI CC {ch}|{slot}'


def decode_host_chunk(text:str)->ET.Element:
    native,trailer=split_vc2(decode_host_component(text))
    # Native state includes an opaque JUCE private-data trailer. Do not interpret it.
    if native.tag!='audiomodern.gatelab2_State':
        raise ValueError('unexpected native state type')
    return native


# These mappings are verified only at the exact normalized grid points.
# Arbitrary between-grid inputs and asynchronous host readback need separate tests.
QUANTIZATION_LABELS=('1/1','1/2','1/3','1/4','1/6','1/8','1/12','1/16','1/24','1/32','1/48','1/64')


def sequence_length_at_grid_index(index:int)->int:
    if not 0 <= index <= 31:raise ValueError('grid index outside 0..31')
    return 2+2*index


def quantization_at_grid_index(index:int)->str:
    if not 0 <= index < len(QUANTIZATION_LABELS):raise ValueError('grid index outside 0..11')
    return QUANTIZATION_LABELS[index]
