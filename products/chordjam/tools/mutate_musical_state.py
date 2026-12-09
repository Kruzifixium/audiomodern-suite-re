"""Edit observed musical control fields in a user-supplied Chordjam VC2 state.

Never touches entitlement/license fields. Validate and regenerate the XML size
header; preserve all unmodified bytes including any opaque native trailer.
"""
import re
import struct
import xml.etree.ElementTree as ET

ALLOWED=frozenset(('root','scale','chord','absoluteVelocity','velocities',
                   'invertChord','chordInversion','scaleTrigger','chordTrigger',
                   'chordInversionTrigger','velocityRangeMin','velocityRangeMax',
                   'timings','chordMode','arpeggiatorMode','arpeggiatorNoteLength',
                   'arpeggiatorSwing','syncTimings'))


def mutate(raw:bytes,fields:dict)->bytes:
    if len(raw)<9 or raw[:4]!=b'VC2!':raise ValueError('invalid VC2 header')
    size=struct.unpack_from('<I',raw,4)[0]
    if len(raw)<size+9 or raw[8+size:9+size]!=b'\0':
        raise ValueError('invalid XML length or terminator')
    xml=raw[8:8+size]
    root=ET.fromstring(xml)
    if root.tag!='AudiomodernChords_state':raise ValueError('wrong state type')
    for key,value in fields.items():
        if key not in ALLOWED:raise ValueError('unsupported musical field')
        value=str(value)
        if not re.fullmatch(r'[0-9;]+',value):raise ValueError('invalid field encoding')
        pattern=rb'(<Dice\b[^>]*\b'+key.encode()+rb'=")[^"]*(")'
        xml,n=re.subn(pattern,lambda m:m[1]+value.encode()+m[2],xml,count=1)
        if n!=1:raise ValueError('field not found')
    ET.fromstring(xml)
    return b'VC2!'+struct.pack('<I',len(xml))+xml+raw[8+size:]
