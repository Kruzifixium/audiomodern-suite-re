"""Strict clean-room decoder for the observed JUCE MemoryBlock text format.

Reference behavior: https://docs.juce.com/master/classjuce_1_1MemoryBlock.html
Native Gatelab and Soundbox artifacts independently confirm the length prefix,
alphabet and low-bit-first ordering. This is intentionally not RFC4648 base64.
"""
ALPHABET = '.ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+'
VALUES = {c:i for i,c in enumerate(ALPHABET)}


def decode_memory_block(text:str)->bytes:
    length, dot, body = text.partition('.')
    if not dot or not length.isascii() or not length.isdecimal():
        raise ValueError('invalid length prefix')
    size=int(length)
    if len(body)!=(size*8+5)//6:
        raise ValueError('encoded length does not match byte length')
    out=bytearray(); acc=bits=0
    for char in body:
        if char not in VALUES: raise ValueError('invalid alphabet')
        acc |= VALUES[char] << bits
        bits += 6
        if bits >= 8:
            out.append(acc & 255)
            acc >>= 8
            bits -= 8
    if len(out)!=size or acc:
        raise ValueError('invalid trailing padding')
    return bytes(out)


def encode_memory_block(raw:bytes)->str:
    out=[]; acc=bits=0
    for byte in raw:
        acc |= byte << bits; bits+=8
        while bits>=6:
            out.append(ALPHABET[acc&63]); acc>>=6; bits-=6
    if bits:out.append(ALPHABET[acc])
    return f'{len(raw)}.'+''.join(out)
