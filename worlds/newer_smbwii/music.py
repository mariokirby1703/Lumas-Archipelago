"""Seeded music permutations. Audio stays in the user's validated cache/disc."""
import json
from pathlib import Path
import random
import re
import struct
from .protocol import resource_bytes


def channels(data):
    if data[:4] != b"RSTM":
        raise ValueError("Invalid BRSTM music header")
    head, = struct.unpack_from(">I", data, 16)
    info = head + 8 + struct.unpack_from(">I", data, head + 12)[0]
    value = data[info + 2]
    if value not in (1, 2, 4, 6, 8):
        raise ValueError("Unsupported music channel count")
    return value


def shuffled_groups(groups, rng):
    buckets = {}
    for row in groups:
        buckets.setdefault((row["channels"], len(row["files"])), []).append(row)
    for rows in buckets.values():
        targets = rows.copy()
        rng.shuffle(targets)
        yield from zip(rows, targets)


def prepare_music(resources, directory, seed):
    root = Path(resources) / "NewerSMBW"
    music = root / "Music"
    directory = Path(directory) / "music"
    directory.mkdir(parents=True, exist_ok=True)
    rng = random.Random(str(seed) + ":music-v1")
    catalogue = json.loads(resource_bytes("data/music_catalogue.json"))
    mappings, report = [], []
    # Native streamed music: permute complete INFO file-table references. The
    # referenced original streams remain on the disc; no disc extraction needed.
    data = (music / "rsar/wii_mj2d_sound.brsar").read_bytes()
    patched = bytearray(data)
    info = struct.unpack_from(">I", data, 24)[0]
    if data[info:info+4] != b"INFO":
        raise ValueError("Unsupported sound archive")
    base = info + 8
    table = base + struct.unpack_from(">I", data, base + 28)[0]
    count, = struct.unpack_from(">I", data, table)
    for source, target in shuffled_groups(catalogue["native"], rng):
        for old, new in zip(source["files"], target["files"]):
            if not (0 <= old < count and 0 <= new < count):
                raise ValueError("Invalid music file table index")
            patched[table+4+old*8:table+12+old*8] = data[table+4+new*8:table+12+new*8]
        report.append([source["name"], target["name"]])
    archive = directory / "wii_mj2d_sound.brsar"
    archive.write_bytes(patched)
    mappings.append(("/Sound/wii_mj2d_sound.brsar", archive))
    # Newer stage/boss music, preserving normal/hurry pairs and channel counts.
    groups = []
    for path in sorted(music.glob("*.er")):
        if path.stem.endswith("_F") or re.fullmatch(r"map\d+", path.stem):
            continue
        pair = path.with_stem(path.stem + "_F")
        files = [path] + ([pair] if pair.is_file() else [])
        groups.append(dict(name=path.stem, channels=channels(path.read_bytes()[:512]), files=files))
    for source, target in shuffled_groups(groups, rng):
        for old, new in zip(source["files"], target["files"]):
            mappings.append(("/Sound/new/" + old.name, new))
        report.append([source["name"], target["name"]])
    # Map streams switch in-place in Newer; their precomputed ADPCM rows must
    # follow the audio permutation as well.
    maps = [dict(name=p.stem, channels=channels(p.read_bytes()[:512]), files=[p])
            for p in sorted(music.glob("map*.er")) if re.fullmatch(r"map\d+", p.stem)]
    adpcm = (root / "NewerRes/MapADPCMInfo.bin").read_bytes()
    updated = bytearray(adpcm)
    for source, target in shuffled_groups(maps, rng):
        a, b = int(source["name"][3:]), int(target["name"][3:])
        if max(a, b)*96+96 > len(adpcm):
            raise ValueError("Map ADPCM index outside table")
        updated[a*96:(a+1)*96] = adpcm[b*96:(b+1)*96]
        mappings.append(("/Sound/new/" + source["files"][0].name, target["files"][0]))
        report.append([source["name"], target["name"]])
    path = directory / "MapADPCMInfo.bin"
    path.write_bytes(updated)
    mappings.append(("/NewerRes/MapADPCMInfo.bin", path))
    (directory / "music-permutation.json").write_text(json.dumps(report, indent=2)+"\n")
    return mappings
