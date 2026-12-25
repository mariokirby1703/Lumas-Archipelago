import struct
import unittest

from .. import NewerSMBWWeb
from ..Options import NewerSMBWOptions
from ..protocol import settings_bytes
from . import test_todo as map_helpers


class DurationOptionsTest(unittest.TestCase):
    def test_independent_durations_and_reserved_settings_words(self):
        fields = ('inverse_controls_duration', 'darkness_duration', 'earthquake_duration', 'autoscroller_duration')
        defaults = (30, 60, 20, 180)
        maxima = (300, 600, 300, 600)
        group = next(g.options for g in NewerSMBWWeb.option_groups if g.name == 'Traps')
        for field, default, maximum in zip(fields, defaults, maxima):
            option = NewerSMBWOptions.type_hints[field]
            self.assertEqual(option.default, default)
            self.assertIn(option, group)
            self.assertEqual(option.from_any(maximum).value, maximum)
            with self.assertRaises(Exception): option.from_any(maximum+1)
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

    def test_straight_destination_connections_terrain_depth_and_pipe_alignment(self):
        from ..Items import MAP_DATA
        from ..map_patch import DESTINATION_LAYOUTS
        vectors = {9: (0,168),10: (-96,0),11: (96,0),12: (-192,0),13: (168,0),14: (0,-192)}
        for start in MAP_DATA['starts'][8:]:
            world = start['world']
            name = MAP_DATA['maps'][start['map']]['name'].rsplit('/', 1)[1] + '.LZ'
            dest = self.maps[name]
            portal = next(p for p in dest.nodes if dest.data[p + 31] == 3 and dest.data[p + 44] == 200 + world)
            anchor = dest.nodes[start['node']]
            ax, ay = struct.unpack_from('>2h', dest.data, anchor)
            px, py = struct.unpack_from('>2h', dest.data, portal)
            self.assertEqual((px - ax, py - ay - 4), vectors[world])
            edge = next(p for p in dest.paths if portal in (dest.u(p), dest.u(p + 4)))
            rim = dest.u(edge) if dest.u(edge + 4) == portal else dest.u(edge + 4)
            jump = next(p for p in dest.paths if rim in (dest.u(p),dest.u(p+4)) and dest.u(p+24)==4)
            approach = dest.u(jump) if dest.u(jump+4)==rim else dest.u(jump+4)
            walk = next(p for p in dest.paths if anchor in (dest.u(p),dest.u(p+4)) and dest.u(p+12)==dest.u(edge+12))
            self.assertEqual(dest.u(walk + 24),4 if world==14 else 0)
            self.assertEqual(dest.u(edge + 24), 14)
            cx, cy = struct.unpack_from('>2h', dest.data, approach)
            rx, ry = struct.unpack_from('>2h', dest.data, rim)
            self.assertEqual((px,py),(rx,ry+60))
            foot=(px,py-4)
            self.assertEqual((rx,ry),(foot[0],foot[1]-56))
            vx,vy=(int(v/abs(v)) if v else 0 for v in vectors[world])
            self.assertEqual((cx,cy),(ax-24,ay-144) if world==14 else (ax+vx*DESTINATION_LAYOUTS[world][1],ay+vy*DESTINATION_LAYOUTS[world][1]))
            ground, pipe = dest.u(edge + 8), dest.u(edge + 12)
            if world in (9,14):self.assertEqual(ground,0xffffffff)
            else:self.assertGreater(dest.layers.index(ground),dest.layers.index(dest.path_layer))
            self.assertGreater(dest.layers.index(pipe),dest.layers.index(dest.path_layer))
            z=-100-2*len(dest.layers);depths={}
            for layer in reversed(dest.layers):
                z+=2
                if layer==dest.path_layer:z=3500
                depths[layer]=z
            if world not in (9,14):self.assertLess(depths[ground],498)
            self.assertLess(depths[pipe],3000)  # Full pipe is behind Mario.
            self.assertEqual(dest.u(pipe + 8), 1)
            from ..map_patch import pipe_approach_cells, pipe_landing_cells
            if world in (10,11,12):
                end=foot[0]-vx*24 if world!=12 else ax-96
                cells=pipe_approach_cells(ax+vx*48,ay,end,ay)
                column=min(x for x,y in cells) if vx<0 else max(x for x,y in cells)
                cells[column,ay//24-1]=115 if vx<0 else 121;cells[column,ay//24]=130 if vx<0 else 136
                self.assertEqual(dest.cells(ground),cells)
            if world in (10,11):
                self.assertFalse(any(dest.u(l)==0 and dest.cells(l)==pipe_landing_cells(*foot) for l in dest.layers))
            if world==13:
                self.assertTrue(dest.string(dest.u(dest.u(ground+8)+12)-0x10000000).endswith(b'WCCPaths.bin'))
            doodad=dest.pointers(pipe+12,dest.u(pipe+8))[0]
            dx,dy,dw,dh=struct.unpack_from('>4f',dest.data,doodad)
            self.assertEqual((dx,dy),(rx-26,ry+4))
            self.assertEqual(dy+dh,foot[1]+12)
            front=next(l for l in dest.layers if dest.u(l)==1 and depths[l]>3000 and
                any(struct.unpack_from('>4f',dest.data,c)==(dx,dy,dw,dh) for c in dest.pointers(l+12,dest.u(l+8))))
            self.assertGreater(depths[front],3000)
            child=dest.pointers(front+12,dest.u(front+8))[0]
            self.assertEqual(struct.unpack_from('>4f',dest.data,child),(dx,dy,dw,dh))
            self.assertNotEqual(dest.u(child+20),dest.u(doodad+20))  # Different native front/back textures.

    def test_requested_trees_are_removed_without_losing_other_scenery(self):
        from ..Items import MAP_DATA
        from ..map_patch import MapFile
        from pathlib import Path
        for world,source_layer,removed in ((10,19,{12}),(10,20,{7}),(11,15,{16}),(11,16,{5})):
            start=MAP_DATA['starts'][world-1]
            name=MAP_DATA['maps'][start['map']]['name'].rsplit('/',1)[1]+'.LZ'
            dest=self.maps[name]
            source=MapFile((Path(__file__).resolve().parents[1]/'notes/Newer Super Mario Bros Wii Mod Files/NewerSMBW/Maps'/name).read_bytes())
            candidates=source.pointers(source.layers[source_layer]+12,source.u(source.layers[source_layer]+8))
            # Authored doodad records are retained, including animation data.
            records={bytes(source.data[c:c+28+source.u(c+24)*40]) for i,c in enumerate(candidates) if i in removed}
            scenery=[]
            for layer in dest.layers:
                if dest.u(layer)==1:
                    scenery += [bytes(dest.data[c:c+28+dest.u(c+24)*40]) for c in dest.pointers(layer+12,dest.u(layer+8))]
            self.assertFalse(records.intersection(scenery),world)

    def test_first_marker_ground_is_owned_by_marker_not_a_locked_road(self):
        from ..Items import MAP_DATA
        for start in MAP_DATA['starts']:
            if start['world'] in (8,9):continue
            name=MAP_DATA['maps'][start['map']]['name'].rsplit('/',1)[1]+'.LZ'
            dest=self.maps[name];ground=dest.u(dest.nodes[start['node']]+20)
            if start['world']==7:
                # Starry Sky starts on authored asteroid artwork, not path tiles.
                ax,ay=dest.xy(start['node']);static=[]
                owned={dest.u(p+12)for p in dest.paths}
                for layer in dest.layers:
                    if dest.u(layer)!=1 or layer in owned:continue
                    for child in dest.pointers(layer+12,dest.u(layer+8)):
                        x,y,w,h=struct.unpack_from('>4f',dest.data,child)
                        if x<=ax<=x+w and y<=ay<=y+h:static.append(child)
                self.assertTrue(static)
                continue
            self.assertIn(ground,dest.layers,start['world'])
            self.assertTrue(dest.cells(ground),start['world'])
            self.assertFalse(any(dest.u(p+8)==ground for p in dest.paths),start['world'])

    def test_static_cloud_and_two_animated_jump_landings(self):
        cloud_map=self.maps['SkyCity.kpbin.LZ'];clouds=[]
        for layer in cloud_map.layers:
            if cloud_map.u(layer)!=1:continue
            for child in cloud_map.pointers(layer+12,cloud_map.u(layer+8)):
                x,y,w,h=struct.unpack_from('>4f',cloud_map.data,child)
                if w==144 and x+w/2==1464:clouds.append(child)
        self.assertEqual(len(clouds),1)
        self.assertEqual(cloud_map.u(clouds[0]+24),0)
        dest=self.maps['Fullmap.kpbin.LZ'];landings=[]
        for layer in dest.layers:
            if dest.u(layer)!=1:continue
            for child in dest.pointers(layer+12,dest.u(layer+8)):
                x,y,w,h=struct.unpack_from('>4f',dest.data,child)
                if (w,h) in ((78,38),(80,40)) and y<6400 and 6700<x<6850:
                    landings.append(child)
        self.assertEqual(len(landings),2)
        rules=[row for row in self.rules if row['map']==1]
        self.assertEqual(len(rules),4)
        self.assertEqual(sorted(dest.u(dest.paths[row['path']]+24)for row in rules),[4,4,4,14])

    def test_optical_logo_centres_match(self):
        from ..map_patch import HUB_LOGO_ANCHORS
        from ..Items import MAP_DATA
        hub=self.maps['WSEL.kpbin.LZ'];bit=8
        rule=next(r for r in self.rules if r['map']==13 and r['bit']==bit)
        props=hub.u(hub.paths[rule['path']]+12)
        background,label=hub.pointers(props+12,hub.u(props+8))
        bx,by,bw,bh=struct.unpack_from('>4f',hub.data,background)
        lx,ly,lw,lh=struct.unpack_from('>4f',hub.data,label)
        (fx,fy),(tx,ty)=HUB_LOGO_ANCHORS
        self.assertAlmostEqual(bx+bw*fx,lx+lw*tx,places=3)
        self.assertAlmostEqual(by+bh*fy,ly+lh*ty,places=3)

    def test_pipe_ground_has_rounded_reversible_caps(self):
        from ..map_patch import pipe_path_cells
        for end in ((240,0),(-240,0),(0,240),(0,-240)):
            cells=pipe_path_cells(0,0,*end)
            self.assertEqual(cells,pipe_path_cells(*end,0,0))
            self.assertTrue({94,97,111,127}<=set(cells.values()))

