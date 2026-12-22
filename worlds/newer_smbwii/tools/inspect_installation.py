"""Inventory every local input read-only; extract LevelInfo using the pinned source layout."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
VARIANTS = ("EU_1", "EU_2", "US_1", "US_2", "JP_1", "JP_2", "KR_3", "TW_4")


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def extract_levels(data):
    def unpack(fmt, offset):
        size = struct.calcsize(fmt)
        if offset < 0 or offset + size > len(data):
            raise ValueError("LevelInfo offset outside file.")
        return struct.unpack_from(fmt, data, offset)

    magic, sections = unpack(">II", 0)
    if sections > 256 or 8 + sections * 4 > len(data):
        raise ValueError("Invalid LevelInfo section table.")
    rows = []
    for section in range(sections):
        offset, = unpack(">I", 8 + section * 4)
        count, = unpack(">I", offset)
        if count > 4096 or offset + 4 + count * 12 > len(data):
            raise ValueError("Invalid LevelInfo entry table.")
        for i in range(count):
            world, level, display_world, display_level, length, reserved, flags, name_offset = unpack(
                ">6BHI", offset + 4 + i * 12)
            if name_offset + length + 1 > len(data):
                raise ValueError("Invalid LevelInfo name offset.")
            name = bytes((value - 0xD0) & 255 for value in data[name_offset:name_offset + length + 1])
            if not name or name[-1] != 0:
                raise ValueError("Invalid LevelInfo name terminator.")
            rows.append({"section": section, "world_slot": world, "level_slot": level,
                         "display_world": display_world, "display_level": display_level,
                         "name": name[:-1].decode("utf-8"), "flags": flags, "reserved": reserved,
                         "is_level": bool(flags & 2), "normal_exit": bool(flags & 0x10),
                         "secret_exit": bool(flags & 0x20), "source": "LevelInfo.bin"})
    return {"magic_hex": f"{magic:08x}", "sections": sections, "entries": rows}


def inspect(vanilla, mod):
    vanilla, mod = Path(vanilla), Path(mod)
    boot = (vanilla / "DATA/sys/boot.bin").read_bytes()
    if len(boot) < 0x20 or boot[0x18:0x1C] != bytes.fromhex("5d1c9ea3"):
        raise ValueError("Expected an extracted Wii DATA partition with a valid boot header.")
    game_id = boot[:6].decode("ascii")
    if not game_id.startswith("SMN"):
        raise ValueError("Expected New Super Mario Bros. Wii (SMN), not another game.")
    version = (mod / "NewerSMBW/VERSION.txt").read_text(encoding="utf-8")
    if "VERSION: 1.30" not in version.splitlines():
        raise ValueError("Newer VERSION.txt does not declare 1.30.")
    xml = ET.parse(mod / "riivolution/NewerSMBW.xml").getroot()
    if xml.tag != "wiidisc" or xml.find("patch[@id='newercore']") is None:
        raise ValueError("Missing original Newer Riivolution core patch.")
    for variant in VARIANTS:
        for prefix in ("System", "DLCode", "DLRelocs"):
            if not (mod / f"NewerSMBW/NewerRes/{prefix}{variant}.bin").is_file():
                raise ValueError(f"Missing Newer binary: {prefix}{variant}.bin")
    result = {"game_id": game_id, "disc_number": boot[6], "disc_revision_byte": boot[7],
              "newer_version_text": version.strip(), "official_release_hashes_verified": False,
              "cw_resource_compatibility": "not verified", "files": {}}
    for label, root in (("vanilla", vanilla), ("newer", mod)):
        entries = []
        for path in sorted(root.rglob("*")):
            if path.is_symlink():
                raise ValueError("Input symlinks are not supported.")
            if path.is_file():
                entries.append({"path": path.relative_to(root).as_posix(), "size": path.stat().st_size,
                                "sha256": sha256(path)})
        result["files"][label] = entries
    result["levels"] = extract_levels((mod / "NewerSMBW/NewerRes/LevelInfo.bin").read_bytes())
    result["riivolution"] = {"root": xml.get("root"), "memory_patches": len(xml.findall(".//memory")),
                              "folder_mappings": len(xml.findall(".//folder")),
                              "savegame_redirects": len(xml.findall(".//savegame"))}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vanilla", type=Path, default=ROOT / "notes/Vanilla New Super Mario Bros Wii Game Files")
    parser.add_argument("--newer", type=Path, default=ROOT / "notes/Newer Super Mario Bros Wii Mod Files")
    parser.add_argument("--output", type=Path, default=ROOT / "local/installation-inventory.json")
    args = parser.parse_args()
    result = inspect(args.vanilla, args.newer)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{result['game_id']}, disc revision byte {result['disc_revision_byte']}; "
          f"{len(result['levels']['entries'])} LevelInfo entries")
    for label, files in result["files"].items():
        print(f"{label}: {len(files)} files, {sum(row['size'] for row in files)} bytes inventoried")
    print("Local inventory written. Release authenticity and build compatibility remain unverified.")


if __name__ == "__main__":
    main()
