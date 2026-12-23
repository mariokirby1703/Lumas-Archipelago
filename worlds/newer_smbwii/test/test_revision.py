import struct
import unittest

from .. import NewerSMBWWeb
from ..Options import NewerSMBWOptions
from ..protocol import settings_bytes
from . import test_todo as map_helpers


class DurationOptionsTest(unittest.TestCase):
    def test_independent_durations_and_reserved_settings_words(self):
        fields = ('inverse_controls_duration', 'darkness_duration', 'earthquake_duration', 'autoscroller_duration')
        defaults = (30, 60, 30, 180)
        group = next(g.options for g in NewerSMBWWeb.option_groups if g.name == 'Traps')
        for field, default in zip(fields, defaults):
            option = NewerSMBWOptions.type_hints[field]
            self.assertEqual(option.default, default)
            self.assertIn(option, group)
            self.assertEqual(option.from_any(600).value, 600)
            with self.assertRaises(Exception): option.from_any(601)
        slot = dict(zip(fields, (5, 17, 83, 600)))
        data = settings_bytes({'slot_data': slot})
        self.assertEqual(len(data), 64)
        self.assertEqual(struct.unpack_from('>4I', data, 48), (300, 1020, 4980, 36000))


class RevisedMapsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        map_helpers.ExtendedMapsTest.setUpClass()
        cls.maps = map_helpers.ExtendedMapsTest.maps
        cls.rules = map_helpers.ExtendedMapsTest.rules

    def test_hub_order_visuals_and_names(self):
        from ..Items import MAP_DATA
        from ..map_patch import HUB_ORDER
        hub = self.maps['WSEL.kpbin.LZ']
        for order, world in enumerate(HUB_ORDER):
            bit = next(i for i, row in enumerate(MAP_DATA['rights']) if row['kind'] == 'world' and row['world'] == world)
            rules = ([r for r in MAP_DATA['paths'] if r['map'] == 13 and r['bit'] == bit]
                     if world <= 8 else [r for r in self.rules if r['map'] == 13 and r['bit'] == bit])
            nodes = {hub.u(hub.paths[r['path']] + off) for r in rules for off in (0, 4)}
            stop = next(p for p in nodes if hub.data[p + 31] == 1 and
                        struct.unpack_from('>h', hub.data, p + 2)[0] in (1368, 1704))
            x, y = struct.unpack_from('>2h', hub.data, stop)
            self.assertEqual((x, y), (1680 + (order if order < 7 else 13 - order) * 240,
                                    1368 if order < 7 else 1704))
            first = hub.paths[rules[0]['path']]
            ground, props = hub.u(first + 8), hub.u(first + 12)
            self.assertTrue(hub.cells(ground))
            self.assertLess(max(cy for _, cy in hub.cells(ground)), y // 24)
            self.assertEqual(hub.u(props), 1)
            self.assertGreater(hub.u(props + 8), 0)
            definition = next(raw for raw in hub.worlds if raw[32] == world)
            self.assertTrue(hub.string(struct.unpack_from('>I', definition)[0]).startswith(b'To '))

    def test_straight_destination_connections_and_foreground_layers(self):
        from ..Items import MAP_DATA
        vectors = {9: (0, 240), 10: (-240, 0), 11: (240, 0), 12: (-240, 0), 13: (240, 0), 14: (0, -240)}
        for start in MAP_DATA['starts'][8:]:
            world = start['world']
            name = MAP_DATA['maps'][start['map']]['name'].rsplit('/', 1)[1] + '.LZ'
            dest = self.maps[name]
            portal = next(p for p in dest.nodes if dest.data[p + 31] == 3 and dest.data[p + 44] == 200 + world)
            anchor = dest.nodes[start['node']]
            ax, ay = struct.unpack_from('>2h', dest.data, anchor)
            px, py = struct.unpack_from('>2h', dest.data, portal)
            self.assertEqual((px - ax, py - ay + 48), vectors[world])
            edge = next(p for p in dest.paths if portal in (dest.u(p), dest.u(p + 4)))
            rim = dest.u(edge) if dest.u(edge + 4) == portal else dest.u(edge + 4)
            jump = next(p for p in dest.paths if rim in (dest.u(p),dest.u(p+4)) and dest.u(p+24)==4)
            approach = dest.u(jump) if dest.u(jump+4)==rim else dest.u(jump+4)
            walk = next(p for p in dest.paths if {dest.u(p), dest.u(p + 4)} == {anchor, approach})
            self.assertEqual(dest.u(walk + 24), 0)
            self.assertEqual(dest.u(edge + 24), 14)
            cx, cy = struct.unpack_from('>2h', dest.data, approach)
            rx, ry = struct.unpack_from('>2h', dest.data, rim)
            self.assertEqual((rx,ry),(cx,cy-108))
            self.assertEqual((px,py),(rx,ry+60))
            self.assertTrue(ax==cx or ay==cy)
            ground, pipe = dest.u(edge + 8), dest.u(edge + 12)
            self.assertIn(ground, dest.layers[:2]); self.assertIn(pipe, dest.layers[:2])
            self.assertEqual(dest.u(pipe + 8), 1)
            self.assertTrue(dest.cells(ground))
            self.assertTrue(all(max(abs(x*24-ax),abs(y*24-ay))>=48 for x,y in dest.cells(ground)))
            doodad=dest.pointers(pipe+12,dest.u(pipe+8))[0]
            dx,dy=struct.unpack_from('>2f',dest.data,doodad)
            self.assertEqual((dx,dy),(rx-26,ry+4))

