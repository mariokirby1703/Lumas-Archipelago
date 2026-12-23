"""Replace native clear predicates with whole-course route items, including junctions."""
import collections
import json
import runpy
from build_expansion_data import ROOT, read_map, exits


def build():
    catalogue = json.loads((ROOT/'data/map_catalogue.json').read_text(encoding='utf-8'))
    levels = {(r['world_slot'], r['level_slot']): r for r in
              json.loads((ROOT/'data/level_catalogue.json').read_text(encoding='utf-8'))}
    label = runpy.run_path(str(ROOT/'names.py'))['course_label']
    short = lambda row: label(row)[:-len(row['name'])-1]
    maps = [read_map(row['name']) for row in catalogue['maps']]
    ids = {row['name']: i for i, row in enumerate(maps)}
    special = {(r['map'], r['path']) for r in catalogue['paths']}
    blue = {(r['map'], r['path']) for r in catalogue['blue_routes']}
    base = {(r['world'], r['level']): bit for bit, r in enumerate(catalogue['rights']) if r['kind']=='tower'}
    groups = collections.defaultdict(list)
    conditions = []
    for mid, worldmap in enumerate(maps[:-1]):
        for condition in worldmap['conditions']:
            terms = exits(condition['expression'])
            # Coins, initially open paths, and secret/world-access gates do not
            # acquire ordinary route items. Existing special rights keep ownership.
            if not terms or any(t['secret'] or (t['world'],t['level']) not in levels
                                or (t['world'],t['level'])==(7,23) for t in terms): continue
            paths = [p for p in condition['paths'] if (mid,p) not in special | blue]
            if not paths: continue
            conditions.append(dict(map=mid, paths=paths, expression=condition['expression']))
            for term in terms:
                key = (term['world'], term['level'])
                if key in levels and key not in base:
                    groups[key].extend((mid,p) for p in paths)

    adjacency = collections.defaultdict(list)
    for mid, worldmap in enumerate(maps[:-1]):
        for p in worldmap['paths']:
            a,b=(mid,p['start']),(mid,p['end'])
            adjacency[a].append((b,(mid,p['id'])));adjacency[b].append((a,(mid,p['id'])))
        for node in worldmap['nodes']:
            if node['type']!=3 or node['dest'] not in ids or ids[node['dest']]==13: continue
            other=ids[node['dest']]
            for dest in maps[other]['nodes']:
                if dest['type']==3 and dest['this']==node['foreign'] and dest['dest']==worldmap['name']:
                    adjacency[mid,node['id']].append(((other,dest['id']),None))

    def destination(key):
        owned=set(groups.get(key,()))
        if key in base:
            owned={(r['map'],r['path']) for r in catalogue['paths'] if r['bit']==base[key]}
        roots=[(mid,n['id']) for mid,m in enumerate(maps[:-1]) for n in m['nodes']
               if n['type']==2 and (n['world'],n['level'])==key]
        def find(include_services=False):
            queue=collections.deque((r,0) for r in roots);seen=set(roots);candidates=[]
            parent={r:None for r in roots};via={}
            while queue:
                current,dist=queue.popleft();node=maps[current[0]]['nodes'][current[1]]
                other=(node.get('world'),node.get('level'));row=levels.get(other)
                if node['type']==2 and other!=key and row and (row['flags']&2 or include_services):
                    cursor=current;path=set()
                    while parent[cursor] is not None:
                        if via[cursor] is not None:path.add(via[cursor])
                        cursor=parent[cursor]
                    candidates.append((dist,other,path & owned));continue
                for nxt,edge in adjacency[current]:
                    if nxt in seen:continue
                    if edge is not None and edge not in owned:
                        if edge not in blue and (maps[edge[0]]['paths'][edge[1]]['available']!=3 or edge in special):continue
                    seen.add(nxt);parent[nxt]=current;via[nxt]=edge;queue.append((nxt,dist+1))
            return candidates
        candidates=find() or find(True)
        if not candidates:raise ValueError(f'No destination for {key}')
        if levels[key]['display_level']==27:
            cross=[c for c in candidates if levels[c[1]]['display_world']!=levels[key]['display_world']]
            if cross:candidates=cross
        forward=[c for c in candidates if levels[c[1]]['display_world']==levels[key]['display_world']
                 and levels[c[1]]['display_level']>levels[key]['display_level']]
        if forward:candidates=forward
        unique={}
        for dist,target,path in sorted(candidates,key=lambda c:c[0]):
            if target not in unique:unique[target]=path
        return sorted(unique.items(),key=lambda c:(levels[c[0]]['display_world'],levels[c[0]]['display_level']))

    routes=[]
    for key in sorted(groups):
        targets=destination(key)
        covered=set().union(*(path for _,path in targets))
        shared=set(groups[key])-covered
        for target,path in targets:
            routes.append(dict(name=f'{short(levels[key])} to {short(levels[target])} Path',
                               source=list(key), target=list(target),
                               segments=[dict(map=mid,path=p) for mid,p in sorted(path|shared)]))
    bits=collections.defaultdict(list);members=collections.defaultdict(list)
    for i,r in enumerate(routes):
        key=tuple(r['source']);bit=len(catalogue['rights'])+i;bits[key].append(bit)
        for s in r['segments']:members[key,s['map'],s['path']].append(bit)
    def replace(expr,edge):
        if expr['kind']=='exit':
            key=(expr['world'],expr['level'])
            if key in base:return dict(bit=base[key])
            selected=members.get((key,*edge),bits[key])
            if len(selected)==1:return dict(bit=selected[0])
            return dict(kind='or',terms=[dict(bit=b) for b in selected])
        return dict(kind=expr['kind'],terms=[replace(t,edge) for t in expr['terms']])
    per_expression=collections.defaultdict(list)
    for row in conditions:
        for p in row['paths']:
            expr=replace(row['expression'],(row['map'],p))
            per_expression[row['map'],json.dumps(expr,sort_keys=True)].append(p)
    conditions=[dict(map=mid,paths=paths,expression=json.loads(expr)) for (mid,expr),paths in per_expression.items()]
    for row in catalogue['rights']:
        if row['kind']=='secret':row['name']=label(levels[row['world'],row['level']])+' - Secret Exit Path'
        elif row['kind']=='tower':
            key=(row['world'],row['level']);target=destination(key)[0][0]
            row['name']=f'{short(levels[key])} to {short(levels[target])} Path'
    assert len({r['name'] for r in routes})==len(routes)
    legacy=json.loads((ROOT/'data/legacy_regular_paths.json').read_text())
    assert len(routes)<=len(legacy), 'Route IDs must fit the reserved legacy transport range'
    for filename,data in (('regular_paths.json',routes),('regular_path_rules.json',conditions),('map_catalogue.json',catalogue)):
        (ROOT/'data'/filename).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f'{len(routes)} course-route items; {sum(len(r["paths"]) for r in conditions)} conditioned segments')


if __name__=='__main__':build()
