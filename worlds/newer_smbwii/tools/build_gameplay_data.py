"""Extract small location metadata from the user's Newer 1.30 stages; never ship stages."""
import json
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parents[1]


def decompress(data):
    if data[:4] == b"U\xaa8-":
        return data
    if not data or data[0] not in (0x10, 0x11):
        raise ValueError("Unsupported stage compression")
    size = int.from_bytes(data[1:4], "little")
    pos = 4
    if not size:
        size = int.from_bytes(data[4:8], "little")
        pos = 8
    if not 0 < size <= 32 * 1024 * 1024:
        raise ValueError("Invalid stage size")
    out = bytearray()
    while len(out) < size:
        flags = data[pos]
        pos += 1
        for bit in range(7, -1, -1):
            if len(out) == size:
                break
            if not flags & (1 << bit):
                out.append(data[pos])
                pos += 1
                continue
            a, b = data[pos:pos + 2]
            pos += 2
            length = a >> 4
            if data[0] == 0x10:
                length += 3
                distance = ((a & 15) << 8 | b) + 1
            elif length == 0:
                c = data[pos]
                pos += 1
                length = ((a & 15) << 4 | b >> 4) + 0x11
                distance = ((b & 15) << 8 | c) + 1
            elif length == 1:
                c, d = data[pos:pos + 2]
                pos += 2
                length = ((a & 15) << 12 | b << 4 | c >> 4) + 0x111
                distance = ((c & 15) << 8 | d) + 1
            else:
                length += 1
                distance = ((a & 15) << 8 | b) + 1
            if distance > len(out) or len(out) + length > size:
                raise ValueError("Invalid stage backreference")
            for _ in range(length):
                out.append(out[-distance])
    return bytes(out)


def archive_files(data):
    if data[:4] != b"U\xaa8-":
        raise ValueError("Invalid U8 archive")
    root, = struct.unpack_from(">I", data, 4)
    count, = struct.unpack_from(">I", data, root + 8)
    if not 1 <= count <= 4096 or root + count * 12 > len(data):
        raise ValueError("Invalid U8 table")
    strings = root + count * 12
    for i in range(1, count):
        kind_name, offset, size = struct.unpack_from(">III", data, root + i * 12)
        if kind_name >> 24:
            continue
        start = strings + (kind_name & 0xFFFFFF)
        end = data.index(b"\0", start)
        if offset + size > len(data):
            raise ValueError("Invalid U8 file bounds")
        yield data[start:end].decode("ascii"), data[offset:offset + size]


def rings(data):
    # Course block 7: 16-byte sprite records; sprite 156 is EN_REDRING.
    offset, size = struct.unpack_from(">II", data, 7 * 8)
    if size % 16 != 4 or offset + size > len(data) or data[offset + size - 4:offset + size] != b"\xff" * 4:
        raise ValueError("Invalid course sprite block")
    found = []
    for pos in range(offset, offset + size - 4, 16):
        sprite, x, y = struct.unpack_from(">HHH", data, pos)
        if sprite == 156:
            settings = int.from_bytes(data[pos + 8:pos + 12], "big")
            found.append({"x": x, "y": y, "set": settings & 15, "event": data[pos + 7]})
    return found


def main():
    catalogue = json.loads((ROOT / "data/level_catalogue.json").read_text(encoding="utf-8"))
    stages = ROOT / "notes/Newer Super Mario Bros Wii Mod Files/NewerSMBW/Stages"
    output = []
    for row in catalogue:
        if row["level_slot"] >= 42:
            continue
        name = f"{row['world_slot'] + 1:02}-{row['level_slot'] + 1:02}.arc.LZ"
        path = stages / name
        if not path.is_file():
            raise ValueError(f"Missing stage: {name}")
        for filename, course in archive_files(decompress(path.read_bytes())):
            if filename in ("course1.bin", "course2.bin", "course3.bin", "course4.bin"):
                for ring in rings(course):
                    output.append(dict(world=row["world_slot"], level=row["level_slot"],
                                       area=int(filename[6]) - 1, **ring))
    output.sort(key=lambda r: (r["world"], r["level"], r["area"], r["x"], r["y"]))
    counts = {}
    for row in output:
        key = (row["world"], row["level"])
        n = counts.get(key, 0)
        if n >= 58:
            raise ValueError("More than 58 rings in a stage: extend the stable ID layout")
        row["index"] = (row["world"] * 42 + row["level"]) * 64 + 6 + n
        counts[key] = n + 1
        if key == (7, 7):
            row['number'] = row['event'] # Authored event order 1..30, not X order.

    if sorted(row['number'] for row in output if (row['world'],row['level'])==(7,7)) != list(range(1,31)):
        raise ValueError('Dragonride Firesea must have authored ring events 1..30')
    (ROOT / "data/red_rings.json").write_text(json.dumps(output, indent=2) + "\n")
    print(f"Extracted {len(output)} red ring locations")


if __name__ == "__main__":
    main()
