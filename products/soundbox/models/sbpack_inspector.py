from __future__ import annotations

from pathlib import Path
import zipfile
import xml.etree.ElementTree as ET


def _read_xml(zf: zipfile.ZipFile, name: str) -> ET.Element | None:
    try:
        return ET.fromstring(zf.read(name))
    except (KeyError, ET.ParseError, UnicodeDecodeError):
        return None


def _wav_metadata(blob: bytes) -> dict:
    meta = {
        "format": "UNKNOWN",
        "channels": None,
        "sample_rate": None,
        "bits_per_sample": None,
    }
    if len(blob) < 12 or blob[:4] != b"RIFF" or blob[8:12] != b"WAVE":
        return meta

    meta["format"] = "WAV"
    pos = 12
    while pos + 8 <= len(blob):
        chunk_id = blob[pos : pos + 4]
        chunk_size = int.from_bytes(blob[pos + 4 : pos + 8], "little")
        data_start = pos + 8
        data_end = data_start + chunk_size
        if chunk_id == b"fmt " and data_start + 16 <= len(blob):
            audio_format = int.from_bytes(blob[data_start : data_start + 2], "little")
            channels = int.from_bytes(blob[data_start + 2 : data_start + 4], "little")
            sample_rate = int.from_bytes(blob[data_start + 4 : data_start + 8], "little")
            bits = int.from_bytes(blob[data_start + 14 : data_start + 16], "little")
            meta["format"] = "WAV/PCM" if audio_format == 1 else f"WAV/format-{audio_format}"
            meta["channels"] = channels
            meta["sample_rate"] = sample_rate
            meta["bits_per_sample"] = bits
            return meta
        pos = data_end + (data_end & 1)

    return meta


def _numeric_index(name: str, prefix: str = "p") -> int | None:
    stem = Path(name).stem
    if not stem.startswith(prefix):
        return None
    tail = stem[len(prefix) :]
    return int(tail) if tail.isdigit() else None


def inspect_sbpack(path: str | Path) -> dict:
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(p)

    result = {
        "path": str(p),
        "is_zip": False,
        "pack_amx": [],
        "library_amx": [],
        "preset_paths": [],
        "sample_paths": [],
        "sample_containers": [],
        "other_paths": [],
        "pack_meta": {},
        "presets": [],
        "declared_preset_count": 0,
        "unreadable_presets": [],
        "groups": [],
        "sounds": [],
        "sample_metadata": [],
    }

    if not zipfile.is_zipfile(p):
        return result

    result["is_zip"] = True
    with zipfile.ZipFile(p, "r") as zf:
        names = sorted(n for n in zf.namelist() if n and not n.endswith("/"))

        for name in names:
            lower = name.lower()
            base = Path(name).name.lower()
            if base == "pack.amx":
                result["pack_amx"].append(name)
            elif base == "library.amx":
                result["library_amx"].append(name)
            elif lower.endswith(".sbsample"):
                result["sample_paths"].append(name)
            elif lower.startswith("_samples/"):
                result["sample_containers"].append(name)
            elif lower.startswith("_presets/") or "/_presets/" in lower or lower.startswith("presets/"):
                result["preset_paths"].append(name)
            else:
                result["other_paths"].append(name)

        if result["pack_amx"]:
            pack_name = result["pack_amx"][0]
            root = _read_xml(zf, pack_name)
            if root is not None:
                result["pack_meta"] = dict(root.attrib)

                presets_node = root.find("Presets")
                preset_names = []
                if presets_node is not None:
                    for entry in presets_node.findall("P"):
                        preset_names.append(entry.attrib.get("name", ""))
                result["declared_preset_count"] = len(preset_names)
                result["presets"] = [
                    {
                        "index": _numeric_index(path),
                        "name": (
                            preset_names[_numeric_index(path)]
                            if _numeric_index(path) is not None
                            and _numeric_index(path) < len(preset_names)
                            else ""
                        ),
                        "path": path,
                        "groups": [],
                    }
                    for path in result["preset_paths"]
                ]

                groups_node = root.find("Groups")
                if groups_node is not None:
                    for group in groups_node.findall("Audiomodern.Soundbox_Group"):
                        sound_node = group.find("S")
                        sample_index = None
                        mapping_state = ""
                        if sound_node is not None:
                            raw_index = sound_node.attrib.get("f", "")
                            if raw_index.isdigit():
                                sample_index = int(raw_index)
                            mapping_state = sound_node.text or ""
                        sound_name = (
                            root.find("Sounds")[sample_index].text
                            if sample_index is not None
                            and root.find("Sounds") is not None
                            and sample_index < len(root.find("Sounds"))
                            else None
                        )
                        result["groups"].append(
                            {
                                "name": group.attrib.get("name", ""),
                                "group_version": group.attrib.get("gv", ""),
                                "preset_version": group.attrib.get("pv", ""),
                                "sample_index": sample_index,
                                "sound_name": sound_name,
                                "mapping_state": mapping_state,
                            }
                        )

                sounds_node = root.find("Sounds")
                if sounds_node is not None:
                    result["sounds"] = [node.text or "" for node in sounds_node.findall("S")]

        for preset_path in result["preset_paths"]:
            root = _read_xml(zf, preset_path)
            if root is None:
                result["unreadable_presets"].append(preset_path)
                continue
            index = _numeric_index(preset_path)
            groups = [root.attrib.get(f"g{i}", "") for i in range(4)]
            for entry in result["presets"]:
                if entry["path"] == preset_path:
                    entry["index"] = index
                    entry["groups"] = groups
                    break

        result["presets"].sort(
            key=lambda entry: (entry["index"] is None, entry["index"] or 0, entry["path"])
        )

        for sample_path in result["sample_containers"]:
            info = zf.getinfo(sample_path)
            with zf.open(sample_path) as sample:
                blob = sample.read(4096)
            metadata = _wav_metadata(blob)
            metadata.update({
                "path": sample_path,
                "bytes": info.file_size,
            })
            result["sample_metadata"].append(metadata)

    return result


def validate_pack_graph(result: dict) -> list[str]:
    """Check the observed pack.amx -> preset -> group -> indexed sample graph.

    This is a structural check of the observed pack layout, not a validator
    for every possible Soundbox version or native load behavior.
    """
    errors = []
    if not result["is_zip"] or len(result["pack_amx"]) != 1 or not result["pack_meta"]:
        errors.append("expected one readable pack.amx manifest")
        return errors
    groups = set()
    for group in result["groups"]:
        name = group["name"]
        if not name or name in groups:
            errors.append(f"empty or duplicate group name: {name!r}")
        groups.add(name)
        idx = group["sample_index"]
        if idx is None or not 0 <= idx < len(result["sounds"]):
            errors.append(f"group {name!r} has unresolved sample index {idx}")
    preset_indices = set()
    for preset in result["presets"]:
        index = preset["index"]
        if index is None or index in preset_indices or index >= result["declared_preset_count"]:
            errors.append(f"unexpected or duplicate preset: {preset['path']!r}")
        preset_indices.add(index)
        for name in preset["groups"]:
            if name and name not in groups:
                errors.append(f"preset {preset['path']!r} references missing group {name!r}")
    for index in range(result["declared_preset_count"]):
        if index not in preset_indices:
            errors.append(f"missing preset {index}")
    errors.extend(f"unreadable preset: {path!r}" for path in result["unreadable_presets"])
    indices = set()
    for path in result["sample_containers"]:
        index = _numeric_index(path, prefix="s")
        if index is None or index in indices or index >= len(result["sounds"]):
            errors.append(f"unexpected or duplicate sample container: {path!r}")
        indices.add(index)
    for index in range(len(result["sounds"])):
        if index not in indices:
            errors.append(f"missing sample container {index}")
    return errors


def main() -> int:
    import argparse
    import json

    ap = argparse.ArgumentParser(description="Inspect an Audiomodern Soundbox .sbpack container.")
    ap.add_argument("pack")
    args = ap.parse_args()

    print(json.dumps(inspect_sbpack(args.pack), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
