"""Legacy catalogue extractor; the default entry point builds clear-based routes."""
import collections
import json
from build_expansion_data import ROOT, read_map


def build_legacy():
    catalogue = json.loads((ROOT/'data/map_catalogue.json').read_text(encoding='utf-8'))
    levels = {(r['world_slot'], r['level_slot']): r for r in
              json.loads((ROOT/'data/level_catalogue.json').read_text(encoding='utf-8'))}
    # Import the display formatter without importing the Archipelago world.
    import runpy
    label = runpy.run_path(str(ROOT/'names.py'))['course_label']
    special = {(r['map'], r['path']) for r in catalogue['paths']}
    routes = []
    for row in catalogue['maps']:
        mid = row['id']
        if mid == 13:
            continue  # shared hub walking routes remain navigable; pipes use World Access
        worldmap = read_map(row['name'])
        edges = [p for p in worldmap['paths'] if (mid, p['id']) not in special]
        adjacency = collections.defaultdict(list)
        for edge in edges:
            adjacency[edge['start']].append(edge)
            adjacency[edge['end']].append(edge)
        endpoints = {nid for nid, links in adjacency.items()
                     if worldmap['nodes'][nid]['type'] in (2, 3) or len(links) != 2}
        seen = set()

        def node_label(nid):
            node = worldmap['nodes'][nid]
            if node['type'] == 2 and (node['world'], node['level']) in levels:
                return label(levels[node['world'], node['level']])
            queue = collections.deque([nid]); visited = {nid}
            while queue:
                current = queue.popleft()
                candidate = worldmap['nodes'][current]
                if candidate['type'] == 2 and (candidate['world'], candidate['level']) in levels:
                    near = label(levels[candidate['world'], candidate['level']])
                    return f'{near} Junction {nid + 1}'
                for path in worldmap['paths']:
                    other = path['end'] if path['start'] == current else path['start'] if path['end'] == current else None
                    if other is not None and other not in visited:
                        visited.add(other); queue.append(other)
            return f'World Map {mid + 1} Junction {nid + 1}'

        def consume(start, edge):
            current, group = start, []
            while edge['id'] not in seen:
                seen.add(edge['id']); group.append(edge['id'])
                current = edge['end'] if edge['start'] == current else edge['start']
                if current in endpoints:
                    break
                remaining = [p for p in adjacency[current] if p['id'] not in seen]
                if not remaining:
                    break
                edge = remaining[0]
            a, b = node_label(start), node_label(current)
            name = f'{a} to {b} - Path'
            if any(r['name'] == name for r in routes):
                name = f'{a} to {b} - Path {mid + 1}.{min(group) + 1}'
            routes.append(dict(name=name, map=mid, start=start, end=current, paths=sorted(group)))

        for start in sorted(endpoints):
            for edge in adjacency[start]:
                if edge['id'] not in seen:
                    consume(start, edge)
        for edge in edges:  # also cover an isolated closed loop
            if edge['id'] not in seen:
                consume(edge['start'], edge)
        assert seen == {p['id'] for p in edges}
    assert len(catalogue['rights']) + len(routes) <= 64 + 16 * 32
    assert len({r['name'] for r in routes}) == len(routes)
    (ROOT/'data/legacy_regular_paths.json').write_text(json.dumps(routes, indent=2)+'\n', encoding='utf-8')
    print(f'{len(routes)} regular route items; {sum(len(r["paths"]) for r in routes)} original path segments')


if __name__ == '__main__':
    from build_clear_paths import build
    build()
