import json
from pathlib import Path
import unittest
from ..Items import MAP_DATA
from ..Locations import RED_RINGS, GAMEPLAY_LOCATIONS, GAMEPLAY_BASE
from . import test_todo as helpers


class SecretAndRingDataTest(unittest.TestCase):
    def test_secret_branch_clear_dependencies(self):
        rows=json.loads((Path(__file__).resolve().parents[1]/'data/open_dependencies.json').read_text())
        requirements={(r['map'],r['path']):r['terms'] for r in rows}
        def bit(prefix):return 1<<next(i for i,row in enumerate(MAP_DATA['rights']) if row['name'].startswith(prefix))
        for mid,paths,prefix in((8,(12,13,14),'A-2 '),(1,(126,155,156),'6-3 '),(1,(132,133),'2-5 '),(1,(127,128,129,164,183),'6-6 ')):
            for path in paths:self.assertEqual(requirements[mid,path],[bit(prefix)])
        blue={(r['map'],r['path']) for r in MAP_DATA['blue_routes']}
        self.assertFalse(blue.intersection(requirements))

    def test_dragonride_labels_follow_events_without_changing_pickup_ids(self):
        rings=[r for r in RED_RINGS if (r['world'],r['level'])==(7,7)]
        self.assertEqual(sorted(r['number'] for r in rings),list(range(1,31)))
        first=next(r for r in rings if r['number']==1)
        last=next(r for r in rings if r['number']==30)
        self.assertEqual((first['x'],first['index']),(1096,19271))
        self.assertEqual((last['x'],last['index']),(600,19270))
        self.assertEqual(next(code for name,code in GAMEPLAY_LOCATIONS.items() if name.endswith('Dragonride Firesea - Red Ring 1')),GAMEPLAY_BASE+first['index'])


class FollowupMapTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        helpers.ExtendedMapsTest.setUpClass();cls.maps=helpers.ExtendedMapsTest.maps

    def test_e_circle_uses_authored_fades_and_separate_blaster_depths(self):
        import struct
        d=self.maps['Fullmap.kpbin.LZ'];x,y=d.xy(180);cells=d.cells(d.u(d.nodes[180]+20));x//=24;y//=24
        for key,tile in{(x-1,y-3):205,(x,y-3):206,(x-1,y-2):1,(x,y-2):2,(x-1,y+1):59,(x,y+1):60,(x-1,y+2):237,(x,y+2):238}.items():self.assertEqual(cells[key],tile)
        depths={}
        for order,layer in enumerate(d.layers):
            if d.u(layer)!=1:continue
            for child in d.pointers(layer+12,d.u(layer+8)):
                px,py,w,h=struct.unpack_from('>4f',d.data,child)
                if (px,py) in((6604.,6383.),(6630.,6335.)):depths[px,py]=order
        self.assertLess(depths[6604.,6383.],depths[6630.,6335.])
