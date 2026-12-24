import json
from pathlib import Path
import struct
import unittest
from test.bases import WorldTestBase
from ..Items import GAME, UNLOCKS, UNLOCK_BITS, INVENTORY_POWERUP_ID, FILLER_WEIGHTS, MAP_ITEMS, CONSUMABLE_IDS
from ..protocol import settings_bytes
from ..map_patch import MapFile, HUB_LANDMARKS
from .test_todo import ExtendedMapsTest


class ExtraFeatureDataTest(unittest.TestCase):
    def test_new_ids_settings_and_legacy_default(self):
        self.assertEqual(UNLOCK_BITS[UNLOCKS['Bone Coaster']],37)
        self.assertEqual(UNLOCK_BITS[UNLOCKS['Screen Transitions']],38)
        self.assertEqual(UNLOCK_BITS[UNLOCKS['Hidden Walls']],39)
        self.assertEqual(UNLOCKS['Hidden Walls'],1314062631)
        self.assertFalse(struct.unpack_from('>I',settings_bytes({'slot_data':{}}),16)[0]&32768)
        self.assertTrue(struct.unpack_from('>I',settings_bytes({'slot_data':{'hidden_walls':True}}),16)[0]&32768)
        for enabled in (False,True):
            flags=struct.unpack_from('>I',settings_bytes({'slot_data':{'extra_interactables':enabled}}),16)[0]
            self.assertEqual(bool(flags&16384),enabled)
        self.assertFalse(struct.unpack_from('>I',settings_bytes({'slot_data':{}}),16)[0]&16384)
        self.assertEqual(INVENTORY_POWERUP_ID,0x4E530007)
        self.assertIn(INVENTORY_POWERUP_ID,MAP_ITEMS&CONSUMABLE_IDS)
        self.assertEqual(FILLER_WEIGHTS['Inventory Power-up'],40)
        self.assertFalse(any(n.startswith('Inventory ') and n!='Inventory Power-up' for n in FILLER_WEIGHTS))


class ExtraLocksOffTest(WorldTestBase):
    game=GAME
    options=dict(lock_interactables=False,entrance_locks=False,accessibility='minimal')

    def test_categories_remove_new_items_and_start_enabled(self):
        slot=self.world.fill_slot_data()
        self.assertTrue(slot['extra_interactables'])
        for name in ('Bone Coaster','Screen Transitions','Hidden Walls'):
            self.assertNotIn(name,self.world.unlock_names)
            self.assertTrue(slot['always_unlocked']&(1<<UNLOCK_BITS[UNLOCKS[name]]))


class AnimatedHubTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ExtendedMapsTest.setUpClass();cls.maps=ExtendedMapsTest.maps
        cls.root=Path(__file__).resolve().parents[1]

    def test_serialized_source_animations_and_frame_phases_survive(self):
        from ..Items import MAP_DATA
        hub=self.maps['WSEL.kpbin.LZ'];original={}
        for world,selection in HUB_LANDMARKS.items():
            bit=next(i for i,r in enumerate(MAP_DATA['rights']) if r['kind']=='world' and r['world']==world)
            rule=next(r for r in ExtendedMapsTest.rules if r['map']==13 and r['bit']==bit)
            layer=hub.u(hub.paths[rule['path']]+12)
            children=hub.pointers(layer+12,hub.u(layer+8))
            self.assertEqual(len(children),len(selection))
            for copied,(mid,li,ci,cx,cy,maximum) in zip(children,selection):
                if mid not in original:
                    name=MAP_DATA['maps'][mid]['name'].rsplit('/',1)[1]+'.LZ'
                    original[mid]=MapFile((self.root/'notes/Newer Super Mario Bros Wii Mod Files/NewerSMBW/Maps'/name).read_bytes())
                src=original[mid];sublayer=src.layers[li]
                child=src.pointers(sublayer+12,src.u(sublayer+8))[ci]
                count=src.u(child+24);self.assertEqual(hub.u(copied+24),count)
                w,h=struct.unpack_from('>2f',src.data,child+8);scale=min(1.,maximum/max(w,h))
                for i in range(count):
                    raw=list(struct.unpack_from('>10i',src.data,child+28+i*40))
                    if raw[3] in(0,1):raw[4:6]=[max(-16,min(16,round(v*scale)))for v in raw[4:6]]
                    raw[8:10]=[0,0]
                    self.assertEqual(struct.unpack_from('>10i',hub.data,copied+28+i*40),tuple(raw))
        self.assertEqual(len(HUB_LANDMARKS[9]),2)
        self.assertEqual(len(HUB_LANDMARKS[13]),7)
