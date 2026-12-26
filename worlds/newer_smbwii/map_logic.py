"""Map item reachability; gameplay requirements remain separate per-check rules."""
import json
from functools import lru_cache
from .protocol import resource_bytes
from .Items import (MAP_DATA, PATH_ITEMS, PATH_BITS, PATH_BIT_COUNT,
                    PROGRESSIVE_WORLDS, WORLD_ACCESS_ITEMS, BONUS_TOWER_BITS, UNLOCKS)
from .Locations import LEVELS, GAMEPLAY_BASE, BOWSER_LEVEL
from .shuffle import course_for_location
from .check_logic import REQUIREMENTS

MAPS = json.loads(resource_bytes('data/map_logic.json'))
REGULAR_RULES = json.loads(resource_bytes('data/regular_path_rules.json'))
OPEN_DEPS = json.loads(resource_bytes('data/open_dependencies.json'))
BONUS_RULES = json.loads(resource_bytes('data/bonus_path_rules.json'))


class MapLogic:
    def __init__(self, world):
        self.world = world
        self.mode = world.options.world_progression.value
        self.inverse = {content:slot for slot,content in enumerate(world.level_mapping)}
        self.nodes = {(m['id'],n['id']):n for m in MAPS for n in m['nodes']}
        self.courses = {(n['world'],n['level']) for n in self.nodes.values() if n['type']==2}
        self.conditions = {}
        for m in MAPS:
            for row in m['conditions']:
                for path in row['paths']: self.conditions.setdefault((m['id'],path),[]).append(row['expression'])
        self.special = {(r['map'],r['path']):r['bit'] for r in MAP_DATA['paths']}
        self.regular = {(r['map'],p):r['expression'] for r in REGULAR_RULES for p in r['paths']}
        self.bonus = {(r['map'],p):r['expression'] for r in BONUS_RULES for p in r['paths']}
        self.blue = {(r['map'],r['path']) for r in MAP_DATA['blue_routes']}
        self.opened = {(r['map'],r['path']):r['mask'] for r in MAP_DATA['open_routes']}
        self.deps = {(r['map'],r['path']):tuple(r['terms']) for r in OPEN_DEPS}
        self.secrets = {(r['world'],r['level']):i for i,r in enumerate(MAP_DATA['rights']) if r['kind']=='secret'}
        self.world_bits = {r['world']:i for i,r in enumerate(MAP_DATA['rights']) if r['kind']=='world'}
        ids = {m['name']:m['id'] for m in MAPS}
        self.transitions = []
        for key,node in self.nodes.items():
            if node['type']!=3 or node['dest'] not in ids: continue
            target = ids[node['dest']]
            for other,dest in self.nodes.items():
                if other[0]==target and dest['type']==3 and dest['this']==node['foreign']:
                    self.transitions.append((key,other))
        self.by_world = {number:{(r['world_slot'],r['level_slot']) for r in LEVELS if r['display_world']==number}
                         for number in self.world_bits}
        self.ability_bits={name:bit for bit,name in enumerate(UNLOCKS)}
        self.clear_rules={}
        for w,l in self.courses:
            if 0<=w<10 and 0<=l<42:
                actual=world.level_mapping[w*42+l]
                self.clear_rules[w,l]=REQUIREMENTS.get(GAMEPLAY_BASE+actual*64+3,((),))
        self.reachable = lru_cache(maxsize=512)(self._reachable)

    def owned(self, state):
        paths = self.world.default_paths
        for name,count in state.prog_items[self.world.player].items():
            if count<=0: continue
            code=PATH_ITEMS.get(name)
            if code is not None: paths |= 1<<PATH_BITS[code]
            for bit in PROGRESSIVE_WORLDS.get(name,())[:count]: paths |= 1<<bit
        return paths

    def abilities(self,state):
        mask=self.world.default_unlocks
        for name,count in state.prog_items[self.world.player].items():
            if count>0 and name in self.ability_bits:mask |= 1<<self.ability_bits[name]
        return mask

    def state_reachable(self,state):
        coins=min(8,state.prog_items[self.world.player].get('Star Coin',0))
        return self.reachable(self.owned(state),self.abilities(state),coins)

    def _reachable(self, paths, abilities, coins):
        reached = {(s['map'],s['node']) for s in MAP_DATA['starts'] if paths & (1<<self.world_bits[s['world']])}
        seen_courses = set()
        def has(item,count):
            if isinstance(item,tuple):return any(has(form,1) for form in item)
            if item=='Star Coin':return coins>=count
            return bool(abilities & (1<<self.ability_bits[item]))
        can_clear={key:any(all(has(item,count) for item,count in route) for route in routes)
                   for key,routes in self.clear_rules.items()}

        def native(expr):
            kind = expr['kind']
            if kind=='exit':
                key = expr['world'],expr['level']
                if expr['secret']: return key in self.secrets and bool(paths & (1<<self.secrets[key]))
                return key not in self.courses or (key in seen_courses and can_clear.get(key,True))
            if kind=='constant': return expr['value']
            if kind=='coins': return True  # Special World's AP access replaces its native coin gate.
            terms = [native(t) for t in expr['terms']]
            return all(terms) if kind=='and' else any(terms)

        def item_expr(expr, bonus_only=False):
            if 'bit' in expr:
                bit = expr['bit']
                return (bonus_only and bit>=len(MAP_DATA['rights']) and bit not in BONUS_TOWER_BITS) or bool(paths & (1<<bit))
            values = [item_expr(t,bonus_only) for t in expr['terms']]
            return all(values) if expr['kind']=='and' else any(values)

        def road(mid,path):
            key = mid,path['id']
            result = path['available']==3 or any(native(e) for e in self.conditions.get(key,()))
            if self.mode==1 and key in self.opened:
                mask = self.opened[key]
                result = paths&mask==mask and any(paths&t==t for t in self.deps.get(key,(0,)))
            if key in self.special: result = bool(paths & (1<<self.special[key]))
            if key in self.bonus: result = item_expr(self.bonus[key],True)
            if self.mode==2 and key in self.regular: result = item_expr(self.regular[key])
            if key in self.blue: result = True
            if mid==0 and path['id'] in (1,2,3): result = bool(paths & (1<<323))
            if key in ((6,6),(9,16)): result = result and bool(paths & (1<<(6 if mid==6 else 1)))
            return result

        def observe(key):
            node = self.nodes[key]
            if node['type']==2: seen_courses.add((node['world'],node['level']))
        for key in reached: observe(key)
        for _ in range(256):
            before = len(reached)
            for m in MAPS:
                mid = m['id']
                for path in m['paths']:
                    a,b = (mid,path['start']),(mid,path['end'])
                    if (a in reached)==(b in reached) or not road(mid,path): continue
                    other = b if a in reached else a
                    reached.add(other);observe(other)
            for a,b in self.transitions:
                if a in reached and b not in reached: reached.add(b);observe(b)
            if len(reached)==before: break
        else: raise ValueError('Map logic did not converge')
        # Indirect service variants inherit their native house marker. Unmapped
        # services conservatively require their full world tier.
        for row in LEVELS:
            key = row['world_slot'],row['level_slot']
            if key in self.courses: continue
            if key[1]==33 and (key[0],32) in self.courses:
                if (key[0],32) in seen_courses: seen_courses.add(key)
            else:
                bit = self.world_bits[row['display_world']]; mask = 1<<bit
                if self.mode==0:
                    for stages in PROGRESSIVE_WORLDS.values():
                        if stages[0]==bit: mask |= sum(1<<b for b in stages)
                if paths&mask==mask: seen_courses.add(key)
        if self.mode==0:
            mask = sum(1<<b for b in PROGRESSIVE_WORLDS[WORLD_ACCESS_ITEMS[8]])
            if paths&mask!=mask: seen_courses.discard((BOWSER_LEVEL['world_slot'],BOWSER_LEVEL['level_slot']))
        return frozenset(seen_courses)

    def physical(self, code):
        index = code-GAMEPLAY_BASE
        if 30000<=index<30060: return (index-30000)//6,98
        slot = self.inverse[course_for_location(code)]
        return slot//42,slot%42

    def location_rule(self, code):
        key = self.physical(code)
        return lambda state: key in self.state_reachable(state)

    def world_rule(self, number):
        return lambda state: bool(self.by_world[number] & self.state_reachable(state))

    def permits(self, item, code):
        paths = (1<<PATH_BIT_COUNT)-1
        if item.name in PROGRESSIVE_WORLDS:
            for bit in PROGRESSIVE_WORLDS[item.name][getattr(item,'progression_stage',1)-1:]: paths &= ~(1<<bit)
        elif item.name in PATH_ITEMS: paths &= ~(1<<PATH_BITS[PATH_ITEMS[item.name]])
        return self.physical(code) in self.reachable(paths | self.world.default_paths,(1<<len(UNLOCKS))-1,8)


def map_logic(world):
    if not hasattr(world,'map_logic'): world.map_logic = MapLogic(world)
    return world.map_logic
