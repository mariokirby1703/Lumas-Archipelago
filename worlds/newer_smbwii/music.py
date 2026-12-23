"""Seeded music permutations. Audio stays in the user's validated cache/disc."""
import json
from pathlib import Path
import random
import re
import struct
from .protocol import resource_bytes

# These are event/cutscene/result cues, even where an original BRSTM happens
# to have its loop bit set. In particular LAST_BOSS2_HARP is a Bowser cue.
NON_BACKGROUND_NATIVE = ('DEMO_', 'HARP', 'CLEAR', 'CREAR', 'CMPLT', 'RESULT',
                         'FANFARE', 'GAMEOVER', 'COURSE_OUT', 'LAST_CASTLE_APPEAR')
NON_BACKGROUND_CUSTOM = {'SINGALONG'}


def channels(data):
    if data[:4] != b"RSTM":
        raise ValueError("Invalid BRSTM music header")
    head, = struct.unpack_from(">I", data, 16)
    info = head + 8 + struct.unpack_from(">I", data, head + 12)[0]
    value = data[info + 2]
    if value not in (1, 2, 4, 6, 8):
        raise ValueError("Unsupported music channel count")
    return value


def is_looping(data):
    if data[:4] != b"RSTM":
        raise ValueError("Invalid BRSTM music header")
    head, = struct.unpack_from('>I', data, 16)
    info = head + 8 + struct.unpack_from('>I', data, head + 12)[0]
    return data[info + 1] == 1


def shuffled_groups(groups, rng):
    # Treat every stream as its own entry. A normal track and its hurry variant
    # may now point to unrelated compatible tracks, including opposite tempos.
    buckets = {}
    for group in groups:
        if not group.get('shuffle', True) or any(part in group['name'] for part in NON_BACKGROUND_NATIVE):
            continue
        for index, file in enumerate(group["files"]):
            if not group.get('looping', [True] * len(group['files']))[index]:
                continue
            name = group["name"] if len(group["files"]) == 1 else f"{group['name']}:{index}"
            row = dict(name=name, channels=group["channels"], files=[file])
            buckets.setdefault(row["channels"], []).append(row)
    for rows in buckets.values():
        targets = rows.copy()
        rng.shuffle(targets)
        yield from zip(rows, targets)


def prepare_music(resources, directory, seed):
    root = Path(resources) / "NewerSMBW"
    music = root / "Music"
    directory = Path(directory) / "music"
    directory.mkdir(parents=True, exist_ok=True)
    rng = random.Random(str(seed) + ":music-v3-looping-only")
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
    # Newer stage/boss streams, with independent normal/hurry permutations.
    groups = []
    for path in sorted(music.glob("*.er")):
        if path.stem in NON_BACKGROUND_CUSTOM:
            continue
        if re.fullmatch(r"map\d+", path.stem):
            continue
        if not is_looping(path.read_bytes()[:512]):
            continue
        files = [path]
        groups.append(dict(name=path.stem, channels=channels(path.read_bytes()[:512]), files=files))
    for source, target in shuffled_groups(groups, rng):
        for old, new in zip(source["files"], target["files"]):
            mappings.append(("/Sound/new/" + old.name, new))
        report.append([source["name"], target["name"]])
    # Map streams switch in-place in Newer; their precomputed ADPCM rows must
    # follow the audio permutation as well.
    maps = [dict(name=p.stem, channels=channels(p.read_bytes()[:512]), files=[p])
            for p in sorted(music.glob("map*.er")) if re.fullmatch(r"map\d+", p.stem) and is_looping(p.read_bytes()[:512])]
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
