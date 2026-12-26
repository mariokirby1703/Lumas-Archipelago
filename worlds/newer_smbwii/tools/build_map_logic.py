"""Export map topology/conditions only, never map art or game resource bytes."""
import json
from build_expansion_data import ROOT, read_map


def build():
    catalogue = json.loads((ROOT/'data/map_catalogue.json').read_text())
    maps = [dict(id=row['id'], **read_map(row['name'])) for row in catalogue['maps'] if row['id'] != 13]
    (ROOT/'data/map_logic.json').write_text(json.dumps(maps, separators=(',', ':'))+'\n')
    routes = json.loads((ROOT/'data/regular_paths.json').read_text())
    bonus = {(9,24):17}
    for i,row in enumerate(routes):
        if tuple(row['source']) in ((9,4),(9,9),(9,14)): bonus[tuple(row['source'])]=len(catalogue['rights'])+i
    native_bits = {(row['world'],row['level'],row['kind']=='secret'):i
                   for i,row in enumerate(catalogue['rights']) if row['kind'] in ('tower','secret')}
    def contains(expr):
        if expr['kind']=='exit': return not expr['secret'] and (expr['world'],expr['level']) in bonus
        return any(contains(t) for t in expr.get('terms',[]))
    def convert(expr):
        kind=expr['kind']
        if kind=='exit':
            key=expr['world'],expr['level']
            bit=bonus.get(key) if not expr['secret'] else None
            if bit is None: bit=native_bits.get((*key,expr['secret']))
            return {'bit':bit} if bit is not None else {'kind':'and','terms':[]}
        if kind in ('and','or'): return dict(kind=kind,terms=[convert(t) for t in expr['terms']])
        return dict(kind='and' if kind!='constant' or expr['value'] else 'or',terms=[])
    rules=[dict(map=m['id'],paths=row['paths'],expression=convert(row['expression']))
           for m in maps for row in m['conditions'] if contains(row['expression'])]
    (ROOT/'data/bonus_path_rules.json').write_text(json.dumps(rules,indent=2)+'\n')
    print('Map logic:', len(maps), 'maps;', sum(len(m['paths']) for m in maps), 'roads')


if __name__ == '__main__': build()
