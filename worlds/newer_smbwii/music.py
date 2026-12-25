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


def balanced_uses(uses, streams, rng):
    """Independent shuffled bags per tempo: no source-theme frequency bias."""
    bags=[[],[]]
    for key in sorted(set(uses)):
        selected=[]
        for bag in bags:
            if not bag:
                bag.extend(streams);rng.shuffle(bag)
            selected.append(bag.pop())
        yield key,*selected


def prepare_music_uses(root, directory, seed):
    from .stage_archive import archive_files
    uses={}
    for path in sorted((root/'Stages').glob('??-??.arc.LZ')):
        w,level=(int(v)-1 for v in path.name[:5].split('-'))
        if not (0<=w<10 and 0<=level<42):continue
        for name,course in archive_files(path.read_bytes()):
            if name not in ('course1.bin','course2.bin','course3.bin','course4.bin'):continue
            area=int(name[6])-1;offset,size=struct.unpack_from('>2I',course,9*8)
            if size%24 or offset+size>len(course):raise ValueError('Invalid music-use zone table')
            for pos in range(offset,offset+size,24):
                if course[pos+22] and course[pos+22]!=134:
                    key=((w*42+level)*4+area)*64+course[pos+12]
                    uses[key]=(w*42+level)*256+course[pos+22]
    streams=[p for p in sorted((root/'Music').glob('*.er'))
             if not re.fullmatch(r'map\d+',p.stem) and p.stem not in NON_BACKGROUND_CUSTOM
             and is_looping(p.read_bytes()[:512]) and channels(p.read_bytes()[:512])==2]
    if not streams or not uses:raise ValueError('No eligible background music uses or streams')
    # Re-entering another zone with the same authored course theme must reuse
    # its song, including bonus-room returns. Boss/different themes stay distinct.
    groups={};mappings=[]
    for i,(group,normal,hurry) in enumerate(balanced_uses(uses.values(),streams,random.Random(str(seed)+':music-uses-v2-course-themes'))):
        alias=f'APU{i:06d}'
        groups[group]=(alias,normal,hurry)
        mappings.extend((('/Sound/new/'+alias+'.er',normal),('/Sound/new/'+alias+'_F.er',hurry)))
    rows=[];report=[]
    for key,group in sorted(uses.items()):
        alias,normal,hurry=groups[group]
        rows.append(struct.pack('>I20s',key,alias.encode()))
        report.append(dict(key=key,group=group,alias=alias,normal=normal.name,hurry=hurry.name))
    path=directory/'APMusic.bin';path.write_bytes(struct.pack('>8sII',b'APMUS001',1,len(rows))+b''.join(rows))
    (directory/'music-uses.json').write_text(json.dumps(report,indent=2)+'\n')
    mappings.append(('/NewerRes/APMusic.bin',path))
    return mappings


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
    mappings.extend(prepare_music_uses(root,directory,seed))
    return mappings
