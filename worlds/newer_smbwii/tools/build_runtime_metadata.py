"""Extract small facts from supplied assets; never copy audio, stages or map assets."""
import collections
import json
from pathlib import Path
import struct
from build_expansion_data import read_map
from build_gameplay_data import ROOT, decompress, archive_files
MOD = ROOT / "notes/Newer Super Mario Bros Wii Mod Files/NewerSMBW"
VANILLA = ROOT / "notes/Vanilla New Super Mario Bros Wii Game Files/DATA/files"


def music_loops():
    p = ROOT / 'data/music_catalogue.json'
    catalogue = json.loads(p.read_text())
    data = (MOD/'Music/rsar/wii_mj2d_sound.brsar').read_bytes()
    u = lambda off: struct.unpack_from('>I', data, off)[0]
    base = u(24) + 8
    table = base + u(base + 28)
    finite = []
    for row in catalogue['native']:
        row['looping'] = []
        for file in row['files']:
            info = base + u(table + 8 + file * 8)
            pos = base + u(info + 16)
            name = data[pos:data.index(b'\0', pos)].decode()
            path = VANILLA/'Sound'/name
            header = path.read_bytes()[:512]
            assert header[:4] == b'RSTM', path
            head = struct.unpack_from('>I', header, 16)[0]
            stream = head + 8 + struct.unpack_from('>I', header, head + 12)[0]
            looping = header[stream + 1] == 1
            row['looping'].append(looping)
            if not looping: finite.append(row['name'])
    p.write_text(json.dumps(catalogue, indent=2)+'\n')
    print('Native finite streams excluded:', len(finite))


def courses():
    rows = json.loads((ROOT/'data/level_catalogue.json').read_text(encoding='utf-8'))
    flagpoles, roulettes = [], []
    maps_data = json.loads((ROOT/'data/map_catalogue.json').read_text(encoding='utf-8'))
    maps = [read_map(row['name']) for row in maps_data['maps']]
    # The world-7 blue pipe is beside 7-4 on StarrySky, not beside 7-1.
    sky = next(i for i, m in enumerate(maps) if m['name'] == '/Maps/StarrySky.kpbin')
    node7 = next(n['id'] for n in maps[sky]['nodes'] if n['type'] == 2 and (n['world'], n['level']) == (6, 3))
    maps_data['starts'][6] = dict(world=7, map=sky, node=node7)
    for world in range(10, 15):
        name = f'World {world:X} Access'
        if not any(r['kind']=='world' and r['world']==world for r in maps_data['rights']):
            maps_data['rights'].append(dict(name=name, kind='world', world=world))
    # Keep visible labels tied to the actual world's native name, with stable IDs.
    import sys
    sys.path.insert(0,str(ROOT))
    from map_patch import MapFile
    for right in maps_data['rights']:
        if right['kind'] != 'world': continue
        start=next(s for s in maps_data['starts'] if s['world']==right['world'])
        native=MapFile((MOD/(maps_data['maps'][start['map']]['name'].lstrip('/')+'.LZ')).read_bytes())
        definition=next(raw for raw in native.worlds if raw[34]==right['world'])
        right['name']=native.string(struct.unpack_from('>I',definition)[0]).decode()+' Travel Pass'
    # Each hub pipe owns a complete conditional branch, not just its two
    # adjacent paths. Include the approach, stop node and world-label layers.
    hub = next(i for i, m in enumerate(maps) if m['name'] == '/Maps/WSEL.kpbin')
    hub_rules = {r['path']: r['bit'] for r in maps_data['paths'] if r['map'] == hub}
    for condition in maps[hub]['conditions']:
        owners = {hub_rules[p] for p in condition['paths'] if p in hub_rules}
        if not owners:
            continue  # Unrelated decorative condition, not a world entrance.
        if len(owners) != 1:
            raise ValueError('Ambiguous hub branch ownership')
        bit, = owners
        for path in condition['paths']:
            hub_rules[path] = bit
    maps_data['paths'] = sorted(
        [r for r in maps_data['paths'] if r['map'] != hub]
        + [dict(map=hub, path=path, bit=bit) for path, bit in hub_rules.items()],
        key=lambda r: (r['map'], r['path']))
    physical = {(n['world'], n['level']) for m in maps[:-1] for n in m['nodes'] if n['type'] == 2}
    pool = []
    for row in rows:
        w, level = row['world_slot'], row['level_slot']
        if level >= 42: continue
        # Switch palaces have no Star Coins but are playable shuffle contents
        # and physical slots, just like ordinary courses.
        is_palace = row['display_level'] in (39, 40, 41, 42)
        if (row['flags'] & 2 or is_palace) and (w, level) in physical and not (
                w == 7 and level in (23, 24)) and row['name'] not in ('Yoshi House', "Yoshi's House"):
            pool.append(w*42+level)
        if not row['flags'] & 2: continue
        points = []
        for name, course in archive_files(decompress((MOD/f'Stages/{w+1:02}-{level+1:02}.arc.LZ').read_bytes())):
            if name not in ('course1.bin', 'course2.bin', 'course3.bin', 'course4.bin'): continue
            off, length = struct.unpack_from('>II', course, 56)
            for pos in range(off, off+length-4, 16):
                sprite, x, y = struct.unpack_from('>HHH', course, pos)
                if sprite == 113:
                    settings = struct.unpack_from('>I', course, pos+8)[0]
                    points.append(dict(area=int(name[6])-1, x=x, y=y, secret=bool(settings & 0x10000000)))
                # Vanilla actor-data table maps sprite 176 to EN_RULETBLOCK (505),
                # with spawn offset (+8,-16). Keep original sprite coordinates.
                if sprite == 176:
                    roulettes.append(dict(world=w, level=level, area=int(name[6])-1,
                                          x=x, y=y, index=31000+len(roulettes)))
        if points: flagpoles.append(dict(world=w, level=level, index=29000+len(flagpoles), poles=points))
    secret_index = 29200
    for row in flagpoles:
        if any(p['secret'] for p in row['poles']):
            row['secret_index'] = secret_index
            secret_index += 1
    # Sprite presence alone is insufficient: shipped archives retain unused
    # goal actors. LevelInfo is authoritative for secret exits; boss courses
    # finish without a pole except for these three known playable exceptions.
    playable = []
    by_course = {(r['world_slot'], r['level_slot']): r for r in rows}
    for pole in flagpoles:
        row = by_course[pole['world'], pole['level']]
        if row['display_level'] in (21, 22, 23, 25, 27) and row['name'] not in (
                'Factory Tower', "Bowser's Castle", 'Clockwork Tower'):
            continue
        pole['poles'] = [p for p in pole['poles'] if not p['secret'] or row['flags'] & 32]
        if not any(p['secret'] for p in pole['poles']):
            pole.pop('secret_index', None)
        if pole['poles']:
            playable.append(pole)
    flagpoles = playable
    (ROOT/'data/flagpoles.json').write_text(json.dumps(flagpoles, indent=2)+'\n')
    (ROOT/'data/roulette_blocks.json').write_text(json.dumps(roulettes, indent=2)+'\n')
    (ROOT/'data/shuffle_levels.json').write_text(json.dumps(sorted(pool))+'\n')
    ids = {m['name']: i for i,m in enumerate(maps)}
    rules = {(r['map'],r['path']): r['bit'] for r in maps_data['paths']}
    blue = []
    for mid, m in enumerate(maps[:-1]):
        for portal in m['nodes']:
            if portal.get('dest') != '/Maps/WSEL.kpbin': continue
            bits = {rules.get((mid,p['id'])) for p in m['paths'] if portal['id'] in (p['start'],p['end'])}
            bit, = [b for b in bits if b is not None and b < 8]
            start = maps_data['starts'][bit]
            original = maps[start['map']]['nodes'][start['node']]
            key = (original['world'], original['level'])
            roots = [(i,n['id']) for i,mp in enumerate(maps[:-1]) for n in mp['nodes']
                     if n['type']==2 and (n['world'],n['level'])==key]
            parent = {node: None for node in roots}; via = {}; queue = collections.deque(roots)
            target = (mid,portal['id'])
            while queue and target not in parent:
                current = queue.popleft(); cm, cn = current
                node = maps[cm]['nodes'][cn]
                neighbors = []
                for path in maps[cm]['paths']:
                    other = path['end'] if path['start']==cn else path['start'] if path['end']==cn else None
                    if other is not None: neighbors.append(((cm,other),(cm,path['id'])))
                if node['type']==3 and node['dest'] in ids and ids[node['dest']] != 13:
                    dest = ids[node['dest']]
                    for n in maps[dest]['nodes']:
                        if n['type']==3 and n['this']==node['foreign'] and n['dest']==maps[cm]['name']:
                            neighbors.append(((dest,n['id']),None))
                for other, path in neighbors:
                    if other in parent: continue
                    # World 7's pipe is beyond the Fullmap/StarrySky transition.
                    # Its existing route crosses regular course nodes, but must
                    # never bypass a secret-exit/post-tower item gate.
                    if path is not None and rules.get(path, bit) != bit: continue
                    node = maps[other[0]]['nodes'][other[1]]
                    if node['type']==2 and other not in roots:
                        if bit != 6 or node['world'] != key[0]: continue
                    parent[other]=current;via[other]=path;queue.append(other)
            if target not in parent:
                raise ValueError(f'No safe blue-pipe route for world {bit+1}')
            assert target is not None
            while parent[target] is not None:
                path=via[target]
                if path is not None: blue.append(dict(map=path[0],path=path[1],world=key[0],level=key[1],bit=bit))
                target=parent[target]
    maps_data['blue_routes']=blue
    maps_data['first_levels']=[dict(world=maps[s['map']]['nodes'][s['node']]['world'],level=maps[s['map']]['nodes'][s['node']]['level']) for s in maps_data['starts'][:8]]
    by_slot = {(r['world_slot'],r['level_slot']): r['display_world'] for r in rows}
    world_bits = {r['world']: bit for bit,r in enumerate(maps_data['rights']) if r['kind']=='world'}
    open_routes = []
    for mid, worldmap in enumerate(maps[:-1]):
        def nearby_worlds(node_id, exclude):
            queue = collections.deque([(node_id,0)])
            seen = {node_id}; found = set(); depth = None
            while queue:
                nid, dist = queue.popleft()
                if depth is not None and dist > depth: break
                node = worldmap['nodes'][nid]
                if node['type']==2 and (node['world'],node['level']) in by_slot:
                    found.add(by_slot[(node['world'],node['level'])]); depth=dist; continue
                for path in worldmap['paths']:
                    if path['id']==exclude: continue
                    other=path['end'] if path['start']==nid else path['start'] if path['end']==nid else None
                    if other is not None and other not in seen:
                        seen.add(other);queue.append((other,dist+1))
            return found
        for path in worldmap['paths']:
            bit=rules.get((mid,path['id']))
            if bit is not None and maps_data['rights'][bit]['kind'] in ('secret','world'): continue
            worlds=nearby_worlds(path['start'],path['id']) | nearby_worlds(path['end'],path['id'])
            if not worlds: continue
            mask=sum(1<<world_bits[w] for w in worlds)
            open_routes.append(dict(map=mid,path=path['id'],worlds=sorted(worlds),mask=mask))
    maps_data['open_routes']=open_routes
    (ROOT/'data/map_catalogue.json').write_text(json.dumps(maps_data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Flagpole courses:',len(flagpoles),'shuffle pool:',len(pool),'blue connector paths:',len(blue),'roulette blocks:',len(roulettes))

if __name__=='__main__':
    music_loops();courses()
    from build_open_dependencies import build
    build()
