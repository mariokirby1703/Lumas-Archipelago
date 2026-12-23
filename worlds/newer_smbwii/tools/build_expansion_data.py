"""Read user-supplied course/map metadata into small AP catalogues, without copying assets."""
import collections
import json
from pathlib import Path
import struct
from build_gameplay_data import ROOT, decompress, archive_files

MOD = ROOT / "notes/Newer Super Mario Bros Wii Mod Files/NewerSMBW"


def u32(data, offset):
    return struct.unpack_from(">I", data, offset)[0]


def string(data, offset):
    return data[offset:data.index(b"\0", offset)].decode("utf-8")


def course_checkpoints():
    output = []
    for row in json.loads((ROOT / "data/level_catalogue.json").read_text(encoding="utf-8")):
        w, level = row["world_slot"], row["level_slot"]
        if level >= 42 or not row["flags"] & 2:
            continue
        data = decompress((MOD / f"Stages/{w+1:02}-{level+1:02}.arc.LZ").read_bytes())
        for name, course in archive_files(data):
            if name not in ("course1.bin", "course2.bin", "course3.bin", "course4.bin"):
                continue
            offset, size = struct.unpack_from(">II", course, 56)
            assert size % 16 == 4 and offset + size <= len(course)
            for pos in range(offset, offset + size - 4, 16):
                sprite, x, y = struct.unpack_from(">HHH", course, pos)
                if sprite == 188:
                    output.append(dict(world=w, level=level, area=int(name[6])-1, x=x, y=y))
    output.sort(key=lambda r: (r["world"], r["level"], r["area"], r["x"], r["y"]))
    for i, row in enumerate(output):
        row["index"] = 28000 + i
    assert len(output) < 2000
    return output


def read_map(name):
    data = decompress((MOD / "Maps" / (name.rsplit("/", 1)[-1] + ".LZ")).read_bytes())
    assert data[:4] == b"KP_m" and u32(data, 4) == 2
    count, pointers = struct.unpack_from(">II", data, 8)
    assert count < 1024
    layer = next(u32(data, pointers+i*4) for i in range(count) if u32(data, u32(data, pointers+i*4)) == 2)
    nc, np, pc, pp = struct.unpack_from(">4I", data, layer+8)
    assert nc < 4096 and pc < 8192
    nodes, offsets = [], [u32(data, np+i*4) for i in range(nc)]
    for i, off in enumerate(offsets):
        node = dict(id=i, type=data[off+31])
        if node["type"] == 2:
            node.update(world=data[off+40]-1, level=data[off+41]-1)
        elif node["type"] == 3:
            node.update(dest=string(data, u32(data, off+40)), this=data[off+44], foreign=data[off+45])
        nodes.append(node)
    paths = []
    for i in range(pc):
        off = u32(data, pp+i*4)
        paths.append(dict(id=i, start=offsets.index(u32(data, off)), end=offsets.index(u32(data, off+4)),
                          available=data[off+16]))
    pos = u32(data, 24)

    def expression():
        nonlocal pos
        control = data[pos]; pos += 1
        kind = control >> 6
        if kind == 0:
            sub = control & 63
            if sub < 4:
                value = int.from_bytes(data[pos:pos+2], "big"); pos += 2
                return dict(kind="coins", comparison=sub, value=value & 32767)
            return dict(kind="constant", value=sub == 15)
        if kind == 1:
            level = data[pos]; pos += 1
            return dict(kind="exit", world=control & 15, level=level, secret=bool(control & 16))
        return dict(kind="and" if kind == 2 else "or", terms=[expression() for _ in range((control & 63)+1)])

    conditions = []
    while data[pos]:
        expr = expression()
        n = data[pos]; pos += 1
        affected = list(struct.unpack_from(f">{n}H", data, pos)); pos += n*2
        assert all(i < pc for i in affected)
        conditions.append(dict(expression=expr, paths=affected))
    return dict(name=name, nodes=nodes, paths=paths, conditions=conditions)


def exits(expr):
    if expr["kind"] == "exit":
        return [expr]
    return [row for term in expr.get("terms", []) for row in exits(term)]


def map_catalogue():
    levels = {(r["world_slot"], r["level_slot"]): r for r in
              json.loads((ROOT / "data/level_catalogue.json").read_text(encoding="utf-8"))}
    maps = [read_map(name.strip()) for name in (MOD / "Maps/List.txt").read_text().splitlines() if name.strip()]
    rights = [dict(name=f"World {w} Access", kind="world", world=w) for w in range(1, 10)]
    index = {}
    rules = {}
    for mid, worldmap in enumerate(maps):
        worldmap["id"] = mid
        for condition in worldmap["conditions"]:
            for term in exits(condition["expression"]):
                key = (term["world"], term["level"])
                row = levels.get(key)
                if row is None:
                    continue
                kind = "secret" if term["secret"] else "tower" if row["display_level"] in (21, 22) else None
                if kind is None:
                    continue
                group = (kind, *key)
                if group not in index:
                    index[group] = len(rights)
                    rights.append(dict(name=f"{row['display_world']:X} {row['name']} - {'Secret Exit' if kind == 'secret' else 'Tower'} Path",
                                       kind=kind, world=key[0], level=key[1]))
                for path in condition["paths"]:
                    rules[(mid, path)] = index[group]

    def nearest_level(mid, nid):
        worldmap = maps[mid]
        seen, queue = {nid}, collections.deque([nid])
        while queue:
            current = queue.popleft()
            node = worldmap["nodes"][current]
            if node["type"] == 2 and (node["world"], node["level"]) in levels:
                return levels[(node["world"], node["level"])]["display_world"]
            for path in worldmap["paths"]:
                other = path["end"] if path["start"] == current else path["start"] if path["end"] == current else None
                if other is not None and other not in seen and (other == nid or worldmap["nodes"][other]["type"] != 3):
                    queue.append(other); seen.add(other)
        raise ValueError("Cannot identify map portal")

    map_ids = {row["name"]: i for i, row in enumerate(maps)}
    for mid, worldmap in enumerate(maps):
        for node in worldmap["nodes"]:
            if node["type"] != 3:
                continue
            right = None
            if node["dest"] == "/Maps/WSEL.kpbin":
                world = nearest_level(mid, node["id"])
                if 1 <= world <= 8:
                    right = world - 1
            elif worldmap["name"] == "/Maps/WSEL.kpbin":
                dest = map_ids[node["dest"]]
                opposite = next(n for n in maps[dest]["nodes"] if n["type"] == 3 and n["this"] == node["foreign"])
                world = nearest_level(dest, opposite["id"])
                if 1 <= world <= 8:
                    right = world - 1
            elif worldmap["name"] == "/Maps/YoshiIsland.kpbin" and node["dest"] == "/Maps/Bonus.kpbin":
                right = 8
            if right is not None:
                for path in worldmap["paths"]:
                    if node["id"] in (path["start"], path["end"]):
                        rules[(mid, path["id"])] = right
    starts = []
    for world in range(1, 15):
        candidates = [(row["display_level"], mid, node["id"]) for mid, worldmap in enumerate(maps)
                      for node in worldmap["nodes"] if node["type"] == 2
                      for row in [levels.get((node["world"], node["level"]), {})]
                      if row.get("display_world") == world and row.get("flags", 0) & 2]
        _, mid, node = min(candidates)
        starts.append(dict(world=world, map=mid, node=node))
    assert len(rights) <= 64
    return dict(maps=[dict(id=m["id"], name=m["name"]) for m in maps], rights=rights,
                paths=[dict(map=mid, path=pid, bit=bit) for (mid, pid), bit in sorted(rules.items())], starts=starts)


if __name__ == "__main__":
    points = course_checkpoints()
    maps = map_catalogue()
    (ROOT / "data/checkpoints.json").write_text(json.dumps(points, indent=2)+"\n")
    (ROOT / "data/map_catalogue.json").write_text(json.dumps(maps, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(f"{len(points)} checkpoints, {len(maps['rights'])} rights, {len(maps['paths'])} gated path segments, {len(maps['starts'])} starts")
