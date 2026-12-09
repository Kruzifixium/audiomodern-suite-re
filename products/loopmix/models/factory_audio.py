"""Independent reader for the installed factory presets' PCM WAV references.

This implements file interoperability, not the original Loopmix playback,
slicing, stretching or entitlement behavior.
"""
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
import wave
import xml.etree.ElementTree as ET

@dataclass(frozen=True)
class PCMInfo:
    rate: int
    channels: int
    width: int
    frames: int

def factory_references(raw: bytes) -> tuple[str | None, ...]:
    try:
        root=ET.fromstring(raw)
    except ET.ParseError as exc:
        raise ValueError('invalid preset XML') from exc
    if root.tag != 'Audiomodern.Loopmix_Preset':
        raise ValueError('unexpected preset root')
    slots=[]
    for i in range(6):
        name=root.get(f's{i}', '')
        if name:
            path=PurePosixPath(name)
            if (len(path.parts)!=2 or path.parts[0]!='Factory Samples'
                or path.suffix.lower()!='.wav' or '\\' in name
                or path.as_posix()!=name or path.name in ('.','..')):
                raise ValueError('unexpected factory reference')
        slots.append(name or None)
    return tuple(slots)

def open_pcm(path: Path):
    """Return metadata and a streaming iterator of normalized signed PCM frames."""
    with wave.open(str(path),'rb') as w:
        info=PCMInfo(w.getframerate(),w.getnchannels(),w.getsampwidth(),w.getnframes())
        if w.getcomptype()!='NONE' or info.width not in (2,3,4) or info.channels not in (1,2):
            raise ValueError('unsupported PCM format')
    def frames():
        with wave.open(str(path),'rb') as w:
            if PCMInfo(w.getframerate(),w.getnchannels(),w.getsampwidth(),w.getnframes())!=info:
                raise ValueError('PCM header changed')
            remaining=info.frames
            stride=info.channels*info.width
            divisor=1 << (8*info.width-1)
            while remaining:
                n=min(4096,remaining)
                data=w.readframes(n)
                if len(data)!=n*stride:
                    raise ValueError('truncated PCM')
                for i in range(0,len(data),stride):
                    yield tuple(int.from_bytes(data[i+j:i+j+info.width],'little',signed=True)/divisor
                                for j in range(0,stride,info.width))
                remaining-=n
    return info,frames()
