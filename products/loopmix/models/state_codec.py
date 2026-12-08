"""Read-only decoder for observed Loopmix 1.2 native and preset envelopes."""
from dataclasses import dataclass
import struct
import xml.etree.ElementTree as ET
from common.juce_memoryblock import decode_memory_block
from common.vst3_state import split_vc2


@dataclass(frozen=True)
class State:
    sequencer: bytes
    tracks: tuple[bytes, ...]
    dice: bytes
    track_dice: tuple[bytes, ...]
    snapshot_count: int
    trailer: bytes = b''


def _parse(root, trailer=b''):
    def required(name):
        e = root.find(name)
        if e is None:
            raise ValueError(f'missing {name}')
        return e
    seq = decode_memory_block((required('Sequencer').text or '').strip())
    tracks = tuple(decode_memory_block((t.text or '').strip()) for t in required('Tracks').findall('T'))
    dice_element = required('Dice')
    dice = decode_memory_block(dice_element.get('state', ''))
    td = tuple(decode_memory_block((t.text or '').strip()) for t in dice_element.findall('T'))
    snapshots = required('Snapshots').findall('S')
    if len(seq)!=192 or len(tracks)!=6 or any(len(t) not in (92,93) for t in tracks):
        raise ValueError('unexpected sequencer or track layout')
    if len(dice)!=24 or len(td)!=6 or any(len(t)!=74 for t in td):
        raise ValueError('unexpected dice layout')
    if len(snapshots)!=24:
        raise ValueError('unexpected snapshot count')
    return State(seq,tracks,dice,td,len(snapshots),trailer)


def parse_native(raw: bytes) -> State:
    if len(raw)<185:
        raise ValueError('truncated native envelope')
    be = lambda off: struct.unpack_from('>I',raw,off)[0]
    if raw[:4]!=b'VstW' or be(4)!=8 or raw[16:20]!=b'CcnK' or be(20)!=len(raw)-24:
        raise ValueError('invalid native wrapper')
    if raw[24:28]!=b'FBCh' or raw[32:36]!=b'Lpmx' or be(172)!=len(raw)-176:
        raise ValueError('invalid bank envelope')
    root,trailer=split_vc2(raw[176:])
    if root.tag!='Audiomodern.Loopmix_State':
        raise ValueError('unexpected native root')
    return _parse(root,trailer)


def parse_preset(raw: bytes) -> State:
    try:
        root=ET.fromstring(raw)
    except ET.ParseError as exc:
        raise ValueError('invalid preset XML') from exc
    if root.tag!='Audiomodern.Loopmix_Preset':
        raise ValueError('unexpected preset root')
    return _parse(root)
