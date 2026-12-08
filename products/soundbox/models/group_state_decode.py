"""Soundbox Group-S is a length-prefixed JUCE MemoryBlock.

Soundbox 1.3.8 encoder 0x5906a0 and the actual Spectra pack prove low-bit-first
six-bit symbols using the JUCE alphabet at 0xcaa280. All 58 observed Group-S
strings have 103 characters: the literal 75. prefix and 100 data symbols.
They contain 75 native payload bytes, not 77.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import xml.etree.ElementTree as ET
import sys

ROOT = str(Path(__file__).resolve().parents[3])
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from common.juce_memoryblock import ALPHABET as CUSTOM_B64_ALPHABET
from common.juce_memoryblock import decode_memory_block, encode_memory_block


@dataclass(frozen=True)
class GroupState:
    group_name: str
    sample_index: int | None
    text: str
    decoded: bytes


def decode_group_state(text: str) -> bytes:
    """Decode the observed 75-byte Group-S mapping state."""
    if len(text) != 103 or not text.startswith("75."):
        raise ValueError("expected 75. prefix and 100 encoded characters")
    return decode_memory_block(text)


def encode_group_state(data: bytes) -> str:
    """Encode the observed 75-byte Group-S mapping state."""
    if len(data) != 75:
        raise ValueError(f"expected 75 bytes, got {len(data)}")
    return encode_memory_block(data)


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
