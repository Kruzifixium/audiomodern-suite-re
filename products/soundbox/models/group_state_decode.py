"""Decode/encode Soundbox Group <S> mapping state.

The alphabet and 6-bit packing are statically anchored to the Soundbox 1.3.8
native binary:
- Soundbox+0xcaa280: .ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+
- encoder routine: Soundbox+0x5906a0 (inner 6-bit loop around +0x130)

The 103-character Group <S> text decodes to 77 bytes; the final two bits are
padding because 103 * 6 = 618 bits while 77 * 8 = 616 bits.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import xml.etree.ElementTree as ET

CUSTOM_B64_ALPHABET = ".ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+"
_DECODE = {char: value for value, char in enumerate(CUSTOM_B64_ALPHABET)}


@dataclass(frozen=True)
class GroupState:
    group_name: str
    sample_index: int | None
    text: str
    decoded: bytes


def decode_group_state(text: str) -> bytes:
    """Decode Soundbox custom-base64 text into the original byte stream."""
    if len(text) != 103:
        raise ValueError(f"expected 103 characters, got {len(text)}")
    try:
        values = [_DECODE[char] for char in text]
    except KeyError as exc:
        raise ValueError(f"invalid Soundbox state character: {exc.args[0]!r}") from exc

    accumulator = 0
    bit_count = 0
    output = bytearray()
    for value in values:
        accumulator = (accumulator << 6) | value
        bit_count += 6
        while bit_count >= 8:
            bit_count -= 8
            output.append((accumulator >> bit_count) & 0xFF)

    if bit_count and (accumulator & ((1 << bit_count) - 1)):
        raise ValueError("non-zero trailing padding bits in Soundbox state")
    if len(output) != 77:
        raise ValueError(f"expected 77 decoded bytes, got {len(output)}")
    return bytes(output)


def encode_group_state(data: bytes) -> str:
    """Encode a Soundbox Group state using the native 6-bit alphabet."""
    if len(data) != 77:
        raise ValueError(f"expected 77 bytes, got {len(data)}")

    accumulator = 0
    bit_count = 0
    output: list[str] = []
    for byte in data:
        accumulator = (accumulator << 8) | byte
        bit_count += 8
        while bit_count >= 6:
            bit_count -= 6
            output.append(CUSTOM_B64_ALPHABET[(accumulator >> bit_count) & 0x3F])
    if bit_count:
        output.append(CUSTOM_B64_ALPHABET[(accumulator << (6 - bit_count)) & 0x3F])
    encoded = "".join(output)
    if len(encoded) != 103:
        raise ValueError(f"expected 103 encoded characters, got {len(encoded)}")
    return encoded


def load_group_states(source: str | Path) -> list[GroupState]:
    """Extract and decode Group <S> payloads from a Soundbox pack or .sbgrp file."""
    path = Path(source)
    root = ET.parse(path).getroot()

    if root.tag == "Audiomodern.Soundbox_Group":
        groups = [root]
        fallback_name = path.stem
    else:
        groups_node = root.find("Groups")
        if groups_node is None:
            raise ValueError(
                f"{path.name} has no Soundbox Group element or Groups collection"
            )
        groups = groups_node.findall("Audiomodern.Soundbox_Group")
        fallback_name = ""

    result: list[GroupState] = []
    for group in groups:
        node = group.find("S")
        if node is None or node.text is None:
            raise ValueError(
                f"group {group.attrib.get('name', fallback_name or '<unnamed>')!r} has no <S> payload"
            )
        raw_index = node.attrib.get("f", "")
        sample_index = int(raw_index) if raw_index.isdigit() else None
        text = node.text
        result.append(
            GroupState(
                group_name=group.attrib.get("name", "") or fallback_name,
                sample_index=sample_index,
                text=text,
                decoded=decode_group_state(text),
            )
        )
    return result


def main() -> int:
    import argparse
    import json

    parser = argparse.ArgumentParser(description="Decode Soundbox Group <S> mapping states.")
    parser.add_argument("pack_amx", type=Path)
    args = parser.parse_args()
    states = load_group_states(args.pack_amx)
    print(json.dumps({
        "groups": len(states),
        "encoded_length": sorted({len(state.text) for state in states}),
        "decoded_length": sorted({len(state.decoded) for state in states}),
        "alphabet": CUSTOM_B64_ALPHABET,
        "variable_offsets": list(variable_offsets(states)),
    }, indent=2))
    return 0


def variable_offsets(states: list[GroupState]) -> tuple[int, ...]:
    """Return byte offsets whose decoded values differ across the corpus."""
    if not states:
        return ()
    width = len(states[0].decoded)
    return tuple(i for i in range(width) if len({state.decoded[i] for state in states}) > 1)


if __name__ == "__main__":
    raise SystemExit(main())
