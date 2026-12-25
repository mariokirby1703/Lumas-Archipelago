"""Derive secret-branch prerequisites from native map clear dependencies.

This describes map roads only, not gameplay reachability. Normal exits become
available when their source marker can be reached; secret exits use AP ownership.
"""
import json
from build_expansion_data import ROOT, read_map


def minimal(values):
    result=[]
    for mask in sorted(set(values),key=lambda v:(v.bit_count(),v)):
        if not any(mask & prior == prior for prior in result):result.append(mask)
    return tuple(result)


def union(*terms):return minimal(mask for term in terms for mask in term)


def conjunction(terms):
    result=(0,)
    for term in terms:result=minimal(a|b for a in result for b in term)
    return result


def build():
    data=json.loads((ROOT/'data/map_catalogue.json').read_text())
    maps={row['id']:read_map(row['name']) for row in data['maps'] if row['id']!=13}
    secret={(row['world'],row['level']):bit for bit,row in enumerate(data['rights']) if row['kind']=='secret'}
    overrides={(r['map'],r['path']):r['bit'] for r in data['paths'] if data['rights'][r['bit']]['kind']=='secret'}
    world_gates={(r['map'],r['path']) for r in data['paths'] if data['rights'][r['bit']]['kind']=='world'}
    roots={(s['map'],s['node']) for s in data['starts']}
    free={(r['map'],r['path']) for r in data['blue_routes']}
    reached={(mid,n['id']):((0,) if (mid,n['id']) in roots else ()) for mid,m in maps.items() for n in m['nodes']}
    courses={}
    for mid,m in maps.items():
        for n in m['nodes']:
            if n['type']==2:courses.setdefault((n['world'],n['level']),[]).append((mid,n['id']))
    conditions={}
    for mid,m in maps.items():
        for c in m['conditions']:
            for path in c['paths']:conditions.setdefault((mid,path),[]).append(c['expression'])
    def evaluate(expr):
        kind=expr['kind']
        if kind=='exit':
            key=expr['world'],expr['level']
            if expr['secret']:return (1<<secret[key],) if key in secret else ()
            if key not in courses:return (0,) # Native off-map finale/cutscene exits.
            return union(*(reached[node] for node in courses[key]))
        if kind=='coins':return (0,) # Special World uses its separate Access item.
        values=[evaluate(t) for t in expr['terms']]
        return conjunction(values) if kind=='and' else union(*values)
    def allowed(mid,p):
        key=mid,p['id']
        if key in overrides:return (1<<overrides[key],)
        if key in world_gates:return (0,)
        if key in free or p['available']==3:return (0,)
        return union(*(evaluate(e) for e in conditions.get(key,())))
    map_ids={row['name']:row['id'] for row in data['maps']}
    transitions=[]
    for mid,m in maps.items():
        for n in m['nodes']:
            if n['type']!=3:continue
            target=map_ids.get(n['dest'])
            if target not in maps:continue
            for dest in maps[target]['nodes']:
                if dest['type']==3 and dest['this']==n['foreign']:
                    transitions.append(((mid,n['id']),(target,dest['id'])))
    for iteration in range(256):
        changed=False
        for mid,m in maps.items():
            for p in m['paths']:
                requirement=allowed(mid,p)
                for a,b in ((p['start'],p['end']),(p['end'],p['start'])):
                    key=mid,b
                    values=union(reached[key],conjunction((reached[mid,a],requirement)))
                    if values!=reached[key]:reached[key]=values;changed=True
        for a,b in transitions:
            values=union(reached[b],reached[a])
            if values!=reached[b]:reached[b]=values;changed=True
        if not changed:break
    else:raise RuntimeError('Map prerequisite fixed point did not converge')
    result=[]
    for row in data['open_routes']:
        p=maps[row['map']]['paths'][row['path']]
        terms=allowed(row['map'],p)
        if terms and terms!=(0,):result.append(dict(map=row['map'],path=row['path'],terms=list(terms)))
        elif not terms:raise ValueError(f'Unresolved native clear prerequisite: {row}')
    (ROOT/'data/open_dependencies.json').write_text(json.dumps(result,indent=2)+'\n')
    print('Secret-dependent Open World roads:',len(result),'iterations:',iteration+1)


if __name__=='__main__':build()
