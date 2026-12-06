#!/usr/bin/env python3
import argparse, hashlib, json, struct
from pathlib import Path

def pe_text(path: Path):
    data = path.read_bytes()
    peoff = struct.unpack_from('<I', data, 0x3c)[0]
    if data[peoff:peoff+4] != b'PE\x00\x00':
        raise ValueError(f'{path}: not a PE file')
    nsec = struct.unpack_from('<H', data, peoff + 6)[0]
    optsz = struct.unpack_from('<H', data, peoff + 20)[0]
    sec0 = peoff + 24 + optsz
    for i in range(nsec):
        q = sec0 + i * 40
        name = data[q:q+8].rstrip(b'\x00')
        if name == b'.text':
            vsize, vaddr, rawsize, rawptr = struct.unpack_from('<IIII', data, q + 8)
            return data[rawptr:rawptr+rawsize], vaddr, rawptr, rawsize
    raise ValueError(f'{path}: .text section not found')

def sha16(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:16]

def fingerprint(path: Path, windows):
    data = path.read_bytes()
    _text, rva, file_off, size = pe_text(path)
    text_end = file_off + size
    window_hashes = {}
    for off, n in windows:
        if off < file_off or off + n > text_end:
            raise ValueError(
                f'{path}: window {hex(off)}..{hex(off + n)} is outside .text '
                f'file range {hex(file_off)}..{hex(text_end)}'
            )
        window_hashes[hex(off)] = sha16(data[off:off+n])
    return {
        'path': str(path),
        'size': path.stat().st_size,
        'text_rva': hex(rva),
        'text_file_offset': hex(file_off),
        'text_size': size,
        'windows': window_hashes,
    }

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('binaries', nargs='+')
    ap.add_argument('--window-size', type=int, default=0x400)
    ap.add_argument('--offset', action='append', type=lambda x: int(x, 0), default=[0x7e000, 0x7f000, 0x85d00, 0x8e000, 0x96000])
    args = ap.parse_args()
    windows = [(o, args.window_size) for o in args.offset]
    rows = [fingerprint(Path(p), windows) for p in args.binaries]
    group_map = {}
    for row in rows:
        key = tuple(row['windows'].items())
        group_map.setdefault(key, []).append(row['path'])
    groups = [
        {'windows': dict(key), 'binaries': binaries}
        for key, binaries in group_map.items()
    ]
    print(json.dumps({'binaries': rows, 'identical_window_groups': groups}, indent=2))

if __name__ == '__main__':
    main()
