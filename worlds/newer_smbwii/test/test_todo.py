import json
from pathlib import Path
import random
import struct
import unittest
from unittest.mock import patch

from test.bases import WorldTestBase
from ..Items import GAME, MAP_DATA, PATH_ITEMS, UNLOCKS, UNLOCK_BITS
from ..Locations import (GAMEPLAY_LOCATIONS, GAMEPLAY_BASE, locations_for_slot, FLAGPOLES,
                         SECRET_POLE_COURSES, LEVELS, BOWSER_LEVEL, BOWSER_LOCATION, BOWSER_LOCATION_NAME)
from ..names import course_label, LEVEL_NUMBERS
from ..shuffle import POOL, course_for_location
from ..music import shuffled_groups
from ..protocol import resource_bytes, settings_bytes
from ..map_patch import MapFile, prepare_maps, pack_map, unpack_map


class TodoDataTest(unittest.TestCase):
    def test_goal_names_and_secret_exits(self):
        self.assertEqual((BOWSER_LEVEL['world_slot'], BOWSER_LEVEL['level_slot']), (7,23))
        self.assertEqual(BOWSER_LOCATION_NAME, "8-Keep Bowser's Keep - Level Clear")
        self.assertNotIn(7*42+23, POOL)
        self.assertFalse(any('(Area ' in name for name in GAMEPLAY_LOCATIONS))
        for number, name in LEVEL_NUMBERS.items():
            self.assertEqual(course_label(dict(display_world=10,display_level=number,name='Test')),f'A-{name} Test')
        self.assertEqual(len(SECRET_POLE_COURSES),17)
        selected=locations_for_slot(dict(flagpole_tip_sanity=True,secret_exit_flagpoles=True,verified_goal_checks=True))
        self.assertEqual(sum(' - Secret Exit Flagpole Tip' in n for n in selected),17)
        self.assertEqual(sum(n.endswith(' - Flagpole Tip') for n in selected),105)
        self.assertEqual(sum(n.endswith(' - Secret Exit') for n in selected),17)
        for w,l in SECRET_POLE_COURSES:
            self.assertIn(GAMEPLAY_BASE+(w*42+l)*64+4,selected.values())
        for row in FLAGPOLES:
            if 'secret_index' in row:
                self.assertEqual(course_for_location(GAMEPLAY_BASE+row['secret_index']),row['world']*42+row['level'])

    def test_boss_courses_do_not_inherit_unused_goal_actors(self):
        selected = locations_for_slot(dict(flagpole_tip_sanity=True,
            secret_exit_flagpoles=True, verified_goal_checks=True))
        pipeline = next(r for r in LEVELS if r['name'] == 'Pipeline Tower')
        prefix = course_label(pipeline)
        self.assertIn(prefix + ' - Level Clear', selected)
        self.assertFalse(any(n.startswith(prefix + ' - ') and
            ('Secret Exit' in n or 'Flagpole Tip' in n) for n in selected))
        allowed = {'Factory Tower', "Bowser's Castle", 'Clockwork Tower'}
        boss_poles = set()
        for row in LEVELS:
            if row['display_level'] not in (21, 22, 23, 25, 27):
                continue
            pole_names = [n for n in selected if n.startswith(course_label(row) + ' - ')
                          and 'Flagpole Tip' in n]
            if row['name'] in allowed:
                self.assertEqual(len(pole_names), 1)
                boss_poles.add(row['name'])
            else:
                self.assertEqual(pole_names, [])
        self.assertEqual(boss_poles, allowed)
        for row in LEVELS:
            if course_label(row) + ' - Secret Exit' in selected:
                self.assertTrue(row['flags'] & 32, row['name'])

    def test_new_items_starts_and_music(self):
        self.assertEqual(UNLOCK_BITS[UNLOCKS['Space Low Gravity']],36)
        self.assertTrue(all(row['name'] in PATH_ITEMS for row in MAP_DATA['rights'] if row['kind']=='world'))
        self.assertEqual(MAP_DATA['starts'][6],dict(world=7,map=5,node=3))
        seven=[r for r in MAP_DATA['blue_routes'] if r['bit']==6]
        self.assertTrue(seven)
        self.assertTrue(all(r['map']==5 and (r['world'],r['level'])==(6,3) for r in seven))
        self.assertNotIn(70,{r['path'] for r in seven})  # Back towards 7-3.
        songs=list(shuffled_groups(json.loads(resource_bytes('data/music_catalogue.json'))['native'],random.Random(1)))
        self.assertFalse(any('HARP' in row['name'] or 'DEMO_' in row['name'] for pair in songs for row in pair))
        flags=struct.unpack_from('>I',settings_bytes({'slot_data':dict(world_progression=1,secret_exit_flagpoles=True,extended_hub=True)}),16)[0]
        self.assertEqual(flags & (256|512|1024),256|512|1024)


class OpenWorldTest(WorldTestBase):
    game=GAME
    options=dict(world_progression='open',starting_world='world_a',accessibility='minimal')

    def test_open_routes_keep_secret_item_gates(self):
        slot=self.world.fill_slot_data()
        self.assertEqual(slot['world_progression'],1)
        pre=[i.name for i in self.multiworld.precollected_items[self.player]]
        self.assertIn('Goldwood Forest Travel Pass',pre)
        for bit,row in enumerate(MAP_DATA['rights']):
            if row['kind']=='tower' and row['world']<8:
                self.assertTrue(slot['default_paths'] & (1<<bit))
                self.assertNotIn(row['name'],self.world.path_names)
            elif row['kind'] in ('secret','tower'):
                self.assertFalse(slot['default_paths'] & (1<<bit))
                self.assertIn(row['name'],self.world.path_names)
        secret={(r['map'],r['path']) for r in MAP_DATA['paths'] if MAP_DATA['rights'][r['bit']]['kind']=='secret'}
        self.assertFalse(secret & {(r['map'],r['path']) for r in MAP_DATA['open_routes']})
        self.assertEqual(slot['goal_location'],BOWSER_LOCATION)


class ExtendedMapsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root=Path(__file__).resolve().parents[1]
        cls.resources=cls.root/'notes/Newer Super Mario Bros Wii Mod Files'
        if not (cls.resources/'NewerSMBW/Maps/WSEL.kpbin.LZ').exists():
            raise unittest.SkipTest('Optional user-provided original map assets unavailable')
        cls.directory=cls.root/'local/todo-maps'
        cls.files,cls.rules=prepare_maps(cls.resources,cls.directory,MAP_DATA)
        cls.maps={p.name:MapFile(p.read_bytes()) for _,p in cls.files}

    def test_all_graph_references_and_tilesets(self):
        for name,d in self.maps.items():
            with self.subTest(map=name):
                nodes,paths,layers=set(d.nodes),set(d.paths),set(d.layers)
                for p in paths:
                    self.assertIn(d.u(p),nodes);self.assertIn(d.u(p+4),nodes)
                    for off in (8,12):self.assertIn(d.u(p+off),layers|{0,0xffffffff})
                for node in nodes:
                    for off in range(4,20,4):
                        edge=d.u(node+off);self.assertIn(edge,paths|{0,0xffffffff})
                        if edge in paths:self.assertIn(node,(d.u(edge),d.u(edge+4)))
                textures={d.u(20)+32*i for i in range(d.u(16))}
                for layer in layers:
                    if d.u(layer)==0:
                        self.assertIn(d.u(layer+8),textures)
                        self.assertTrue(all(0<=tile<65535 for tile in d.cells(layer).values()))

    def test_fourteen_stops_and_reciprocal_new_pipes(self):
        hub=self.maps['WSEL.kpbin.LZ']
        self.assertEqual(len(hub.nodes),146)
        self.assertEqual(hub.u(40),14)
        self.assertEqual(hub.u(hub.layers[0]+8),14)
        self.assertEqual(hub.layers[1],hub.path_layer)
        self.assertEqual(hub.u(hub.layers[2]+8),14)
        seen={hub.nodes[1]};queue=list(seen)
        while queue:
            node=queue.pop()
            for off in range(4,20,4):
                edge=hub.u(node+off)
                if edge in (0,0xffffffff) or hub.data[edge+16]!=3:continue
                other=hub.u(edge+4) if hub.u(edge)==node else hub.u(edge)
                if other not in seen:seen.add(other);queue.append(other)
        stops=[p for p in hub.nodes if hub.data[p+31]==1 and struct.unpack_from('>h',hub.data,p+2)[0] in(1368,1704)]
        self.assertEqual(len(stops),14)
        self.assertTrue(set(stops)<=seen)
        self.assertFalse(any(hub.data[p+31]==3 for p in seen))
        for world in range(9,15):
            portal=next(p for p in hub.nodes if hub.data[p+31]==3 and hub.data[p+44]==world)
            name=hub.string(hub.u(portal+40)).decode().rsplit('/',1)[1]+'.LZ'
            dest=self.maps[name]
            opposite=next(p for p in dest.nodes if dest.data[p+31]==3 and dest.data[p+44]==200+world)
            self.assertEqual(dest.string(dest.u(opposite+40)),b'/Maps/WSEL.kpbin')
            self.assertEqual(dest.data[opposite+45],world)
            self.assertEqual(hub.data[portal+45],200+world)
            bit=next(i for i,r in enumerate(MAP_DATA['rights']) if r['kind']=='world' and r['world']==world)
            self.assertEqual(sum(r['map']==13 and r['bit']==bit for r in self.rules),5)
        self.assertEqual(self.rules,json.loads(resource_bytes('data/extended_hub.json')))

    def test_cache_and_lz_roundtrip(self):
        with patch('worlds.newer_smbwii.map_patch.pack_map',side_effect=AssertionError('Cache miss')):
            files,rules=prepare_maps(self.resources,self.directory,MAP_DATA)
        self.assertEqual(rules,self.rules)
        for data in (b'KP_m'+bytes(range(256))*5,b'KP_m'+b'\0'*100000):
            self.assertEqual(unpack_map(pack_map(data)),data)
