"""Read-only parser for observed JUCE VST3 host state envelopes."""
import base64
import struct
import xml.etree.ElementTree as ET
from .juce_memoryblock import decode_memory_block

def split_vc2(raw:bytes)->tuple[ET.Element,bytes]:
    if len(raw)<8 or raw[:4]!=b'VC2!':
        raise ValueError('missing VC2! header')
    size=struct.unpack_from('<I',raw,4)[0]
    if len(raw)<8+size+1 or raw[8+size:9+size]!=b'\0':
        raise ValueError('invalid VC2! XML length or terminator')
    try:return ET.fromstring(raw[8:8+size]),raw[9+size:]
    except ET.ParseError as exc:raise ValueError('invalid XML') from exc


def parse_vc2(raw:bytes)->ET.Element:
    root,trailer=split_vc2(raw)
    if trailer:
        raise ValueError('unexpected trailing bytes in strict VC2! wrapper')
    return root


def decode_host_component(text: str) -> bytes:
    outer = parse_vc2(base64.b64decode(text, validate=True))
    component = outer.findtext("IComponent")
    if outer.tag != "VST3PluginState" or component is None:
        raise ValueError("unexpected host wrapper")
    return decode_memory_block(component)
