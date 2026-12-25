"""Build extended blue-pipe maps from the user's clean Newer assets at install time."""
from pathlib import Path
import hashlib
import json
import pkgutil
import struct

MAP_PATCH_VERSION = 16
HUB_ORDER = (1, 10, 2, 11, 3, 4, 12, 5, 13, 6, 14, 7, 8, 9)
# Pinned Newer v1.30 layer/child references, selected visually from the actual
# source maps. Each entry is (map, layer, child, x, bottom_y, maximum_size).
# Alternate frames are included deliberately where the original opacity curves
# compose an animated creature. No separate shadow or terrain assets are used.
HUB_LANDMARKS = {
    9: ((12,12,3,0,-5,115),(12,12,14,0,-26,68)),
    10: ((8,16,0,-72,12,100),(8,16,3,5,-35,85),(8,16,1,52,8,90),
         (8,17,6,-88,55,48),(8,17,7,70,60,50),(8,17,8,-42,50,46),
         (8,15,5,-70,83,60),(8,23,20,70,90,65),(8,15,3,-48,-12,26)),
    11: ((9,15,3,-40,-20,92),(9,15,4,40,-8,85),
         (9,15,5,-68,58,80),(9,15,31,68,58,80)),
    12: ((11,14,7,-65,-100,110),(11,14,8,10,-140,120),(11,14,10,65,-95,105),
         (11,14,0,-72,54,100),(11,14,0,72,54,100),(11,17,5,0,-4,112),
         (11,18,8,45,-110,46),(11,18,9,45,-110,46),(11,18,10,45,-110,46)),
    13: ((10,14,0,-72,-10,75),(10,14,1,55,-20,74),(10,14,72,-48,65,55),
         (10,14,75,0,-45,75),(10,14,73,80,65,60),
         (10,14,78,-90,110,45),(10,14,79,82,115,43)),
    14: ((1,123,0,0,-12,128),(1,97,6,48,-6,96),
         (1,0,0,-86,-5,100),(1,0,0,86,58,90),
         (1,97,7,-45,-10,38),(1,97,17,49,-95,38)),
}
# Optical centres of the white art in the pinned starburst and Newer textures.
# Raw texture centres include unequal transparent margins and extruded shadows.
HUB_LOGO_ANCHORS = ((94/188,61/138),(208/364,109.5/177))
# (pipe distance from first marker, walking distance before the jump)
DESTINATION_LAYOUTS = {9:(168,72),10:(96,24),11:(96,24),12:(192,96),13:(168,96),14:(192,72)}


def remove_doodads(dest, layer_index, indices):
    layer=dest.layers[layer_index]
    children=dest.pointers(layer+12,dest.u(layer+8))
    keep=[c for i,c in enumerate(children) if i not in indices]
    dest.put(layer+8,len(keep))
    for i,child in enumerate(keep):dest.put(layer+12+i*4,child)


def replace_tile_cells(dest, layer, cells):
    index=dest.layers.index(layer)
    new=dest.tile_layer(cells,dest.u(layer+8))
    dest.layers.pop();dest.layers[index]=new
    dest.data[new+4]=dest.data[layer+4]
    for pointer in dest.paths:
        if dest.u(pointer+8)==layer:dest.put(pointer+8,new)
    for pointer in dest.nodes:
        if dest.u(pointer+20)==layer:dest.put(pointer+20,new)
    return new


def connect_marker(dest, layer_index, ax, ay, direction, crystal=False):
    layer=dest.layers[layer_index];cells=dest.cells(layer)
    column=ax//24+(-2 if direction<0 else 1)
    upper,lower=((18,37) if direction<0 else (21,40)) if crystal else ((19,38) if direction<0 else (22,41))
    cells[column,ay//24-1]=upper;cells[column,ay//24]=lower
    replace_tile_cells(dest,layer,cells)


def detach_first_marker(dest, start):
    """The first marker owns its native ground even while outgoing roads lock."""
    ax,ay=dest.xy(start['node']);groups={}
    owned={dest.u(p+8) for p in dest.paths}
    for layer in reversed(list(dest.layers)):
        if layer not in owned or dest.u(layer)!=0:continue
        texture=dest.u(layer+8)
        if texture>=len(dest.data):continue
        name=dest.string(dest.u(texture+12)-0x10000000).lower()
        if b'paths' not in name:continue
        cells=dest.cells(layer)
        marker={key:value for key,value in cells.items()
                if abs(key[0]*24+12-ax)<=48 and abs(key[1]*24+12-ay)<=48}
        if not marker:continue
        groups.setdefault(texture,{}).update(marker)
        remaining={key:value for key,value in cells.items() if key not in marker}
        replace_tile_cells(dest,layer,remaining or {(ax//24,ay//24):65535})
    if groups:
        # Native marker fragments share one path tileset within each world.
        texture,cells=max(groups.items(),key=lambda entry:len(entry[1]))
        layer=dest.tile_layer(cells,texture);dest.layers.remove(layer)
        dest.layers.insert(dest.layers.index(dest.path_layer)+1,layer)
        dest.put(dest.nodes[start['node']]+20,layer)


def destination_art(dest, source_hub, source_pipe, source_front, world, ax, ay, px, py):
    """Use each world's native terrain/props instead of one universal dirt strip."""
    ground=0xffffffff;terrain=[];foreground=[]
    if world==10:
        fence_layer=dest.layers[15]
        fences=dest.pointers(fence_layer+12,dest.u(fence_layer+8))
        foreground.append(fences[6]);remove_doodads(dest,15,{6})
    if world==14:
        for layer_index,indices in ((0,{0}),(167,{0})):
            layer=dest.layers[layer_index]
            foreground.extend(c for i,c in enumerate(dest.pointers(layer+12,dest.u(layer+8))) if i in indices)
            remove_doodads(dest,layer_index,indices)

    if world==10:
        # The two trees immediately left of Goldwood's first marker, and their shadows.
        remove_doodads(dest,19,{12});remove_doodads(dest,20,{7})
        remove_doodads(dest,27,{5,6,44,66})
        connect_marker(dest,13,ax,ay,-1)
    elif world==11:
        remove_doodads(dest,15,{16})
        remove_doodads(dest,16,{5})
        connect_marker(dest,12,ax,ay,1)
    elif world==12:
        connect_marker(dest,11,ax,ay,-1)
    elif world==13:
        connect_marker(dest,13,ax,ay,1,crystal=True)
    if world in (10,11,12,13):
        direction=-1 if px<ax else 1
        end=px-direction*24 if world!=12 else ax-96
        if world==13:
            texture=dest.u(dest.layers[8]+8)
            cells={(x,ay//24+dy):tile for x in range(ax//24+2,px//24)
                   for dy,tile in ((-1,81 if x%2==0 else 84),(0,96 if x%2==0 else 99))}
            template=dest.cells(dest.layers[13])
            landing={(x+(px-ax)//24,y):tile for (x,y),tile in template.items()
                     if ax//24-2<=x<ax//24+2 and ay//24-2<=y<ay//24+2}
        else:
            texture=dest.import_tileset(source_hub,source_hub.u(source_hub.layers[18]+8))
            cells=pipe_approach_cells(ax+direction*48,ay,end,ay)
            fade_column=min(x for x,y in cells) if direction<0 else max(x for x,y in cells)
            cells[fade_column,ay//24-1]=115 if direction<0 else 121
            cells[fade_column,ay//24]=130 if direction<0 else 136
        ground=dest.tile_layer(cells,texture);terrain.append(ground)
        if world==13:terrain.insert(0,dest.tile_layer(landing,texture))
    if world==12:
        # White cloud platform from Sky City's original scenery.
        layer=dest.layers[4];child=dest.pointers(layer+12,dest.u(layer+8))[0]
        cloud=dest.pipe_doodad(dest,child,0,0)
        w,h=struct.unpack_from('>2f',dest.data,cloud+8)
        dest.place_doodad(cloud,px,py+70,144/w)
        dest.put(cloud+24,0)  # Platform must not drift while Mario lands.
        terrain.append(dest.add_doodads([cloud]))
    if world==9:
        layer=dest.layers[1];child=dest.pointers(layer+12,dest.u(layer+8))[1]
        dots=[]
        for offset in (88,108):
            dot=dest.pipe_doodad(dest,child,0,0)
            dest.place_doodad(dot,ax,ay+offset,1);dots.append(dot)
        terrain.append(dest.add_doodads(dots))
    if world==14:
        layer=dest.layers[97];child=dest.pointers(layer+12,dest.u(layer+8))[6]
        mountain=dest.pipe_doodad(dest,child,0,0)
        w,h=struct.unpack_from('>2f',dest.data,mountain+8);scale=210/h
        dest.place_doodad(mountain,px,py+192,scale)
        # Actual wide yellow platforms from the authored island crossing.
        platforms=[]
        for ci,x,y in ((0,ax+24,ay-72),(1,ax-24,ay-144)):
            layer=dest.layers[88];child=dest.pointers(layer+12,dest.u(layer+8))[ci]
            platform=dest.pipe_doodad(dest,child,0,0)
            dest.place_doodad(platform,x,y+12,1)
            platforms.append(platform)
        terrain.append(dest.add_doodads(platforms))
    back=dest.add_doodads([dest.pipe_doodad(source_hub,source_pipe,px-1680,py-56-1188)])
    front=dest.add_doodads([dest.pipe_doodad(source_hub,source_front,px-1680,py-56-1188)])
    for layer in (*terrain,back,front):dest.layers.remove(layer)
    dest.layers.insert(0,front)
    index=dest.layers.index(dest.path_layer)+1
    dest.layers[index:index]=[back,*terrain]
    if world==14:
        # The island artwork covers the mountain's foot rather than vice versa.
        mountain_layer=dest.add_doodads([mountain]);dest.layers.remove(mountain_layer)
        source_island=next((l for l in dest.layers if dest.u(l)==0 and dest.u(l+8)<len(dest.data)
            and b'NoharaN.bin' in dest.string(dest.u(dest.u(l+8)+12)-0x10000000)
            and (ax//24,ay//24) in dest.cells(l)),None)
        index=dest.layers.index(dest.path_layer)+1+len(terrain)+1
        dest.layers.insert(index,mountain_layer)
        if source_island:
            island_cells={key:value for key,value in dest.cells(source_island).items()
                          if abs(key[0]*24+12-ax)<=120 and ay-72<=key[1]*24+12<=ay+144}
            island=dest.tile_layer(island_cells,dest.u(source_island+8));dest.layers.remove(island)
            dest.layers.insert(dest.layers.index(mountain_layer),island)
    if foreground:
        # Distinct native depth layers preserve front/rear blaster ordering.
        layers=[dest.add_doodads([child]) for child in foreground]
        for layer in layers:dest.layers.remove(layer)
        dest.layers[0:0]=layers
    return ground,back


def pipe_path_cells(ax, ay, bx, by):
    """A 48-pixel native dirt strip with rounded caps, centred on its nodes."""
    if any(v % 24 for v in (ax,ay,bx,by)):
        raise ValueError('Pipe path endpoints must align with the native tile grid')
    cells={}
    if ay==by:
        left,right=sorted((ax//24,bx//24));y=ay//24
        for x in range(left,right):cells[x,y-1]=83;cells[x,y]=100
        cells[left-1,y-1]=94;cells[left-1,y]=111
        cells[right,y-1]=97;cells[right,y]=127
    elif ax==bx:
        top,bottom=sorted((ay//24,by//24));x=ax//24
        for y in range(top,bottom):cells[x-1,y]=175;cells[x,y]=176
        cells[x-1,top-1]=94;cells[x,top-1]=97
        cells[x-1,bottom]=111;cells[x,bottom]=127
    else:raise ValueError('Expected a straight pipe path')
    return cells


def pipe_landing_cells(x, y):
    """Native four-tile circular landing, centred beneath the pipe."""
    rows = ((0,78,79,3),(94,20,21,97),(111,39,40,114),(12,128,129,12))
    return {(x//24+dx-2,y//24+dy-2):tile for dy,row in enumerate(rows)
            for dx,tile in enumerate(row) if tile != 12}


def pipe_approach_cells(ax, ay, bx, by):
    """Straight strip, cut flush at its level marker; no endpoint caps."""
    if any(v % 24 for v in (ax,ay,bx,by)):raise ValueError('Unaligned pipe route')
    if ay == by:
        return {(x,ay//24+dy):tile for x in range(min(ax,bx)//24,max(ax,bx)//24)
                for dy,tile in ((-1,83),(0,100))}
    if ax == bx:
        return {(ax//24+dx,y):tile for y in range(min(ay,by)//24,max(ay,by)//24)
                for dx,tile in ((-1,175),(0,176))}
    raise ValueError('Expected a straight pipe route')


def foreground_route_props(dest, map_id, ax, ay, px, py):
    """Keep nearby authored trees/Bob-ombs in front of Mario and the new dirt."""
    selection = {8:(16,),9:(15,),1:(97,)}.get(map_id,())
    moved=[]
    for index in selection:
        layer=dest.layers[index]
        children=dest.pointers(layer+12,dest.u(layer+8));keep=[]
        for child in children:
            x,y,w,h=struct.unpack_from('>4f',dest.data,child)
            overlaps=(x < max(ax,px)+48 and x+w > min(ax,px)-48
                      and y < max(ay,py)+48 and y+h > min(ay,py)-120)
            (moved if overlaps else keep).append(child)
        if len(keep)!=len(children):
            dest.put(layer+8,len(keep))
            for i,child in enumerate(keep):dest.put(layer+12+i*4,child)
    if moved:
        layer=dest.add_doodads(moved);dest.layers.remove(layer);dest.layers.insert(0,layer)


def unpack_map(data):
    if data[:4] == b'KP_m':
        return data
    if not data or data[0] not in (0x10, 0x11):
        raise ValueError('Unsupported map compression')
    size = int.from_bytes(data[1:4], 'little'); pos = 4
    if not size:
        size = int.from_bytes(data[4:8], 'little'); pos = 8
    if not 0 < size <= 32*1024*1024:
        raise ValueError('Invalid map length')
    out = bytearray()
    while len(out) < size:
        flags = data[pos]; pos += 1
        for bit in range(7, -1, -1):
            if len(out) == size: break
            if not flags & (1 << bit):
                out.append(data[pos]); pos += 1; continue
            a, b = data[pos:pos+2]; pos += 2
            length = a >> 4
            if data[0] == 0x10:
                length += 3; distance = ((a & 15) << 8 | b) + 1
            elif length == 0:
                c = data[pos]; pos += 1
                length = ((a & 15) << 4 | b >> 4) + 0x11
                distance = ((b & 15) << 8 | c) + 1
            elif length == 1:
                c, d = data[pos:pos+2]; pos += 2
                length = ((a & 15) << 12 | b << 4 | c >> 4) + 0x111
                distance = ((c & 15) << 8 | d) + 1
            else:
                length += 1; distance = ((a & 15) << 8 | b) + 1
            if distance > len(out) or len(out) + length > size:
                raise ValueError('Invalid map compression reference')
            for _ in range(length): out.append(out[-distance])
    return bytes(out)


def pack_map(data):
    # Keep DVD transfer/decompression memory near the original mod's footprint.
    # Greedy LZ11 with bounded history; no original assets are bundled in APWorld.
    out=bytearray(b'\x11'+len(data).to_bytes(3,'little'));history={};pos=0
    while pos<len(data):
        flag_at=len(out);out.append(0);flags=0
        for bit in range(7,-1,-1):
            if pos>=len(data):break
            length=0;distance=0;maximum=min(len(data)-pos,0x10110)
            if maximum>=3:
                for old in reversed(history.get(data[pos:pos+3],())):
                    delta=pos-old
                    if not 0<delta<=4096:continue
                    if maximum>32 and data[old:old+32]!=data[pos:pos+32]:
                        low=3
                        while low<32 and data[old+low]==data[pos+low]:low+=1
                        high=low
                    else:low,high=3,maximum
                    while low<high:
                        middle=(low+high+1)//2
                        if data[old:old+middle]==data[pos:pos+middle]:low=middle
                        else:high=middle-1
                    if low>length:length=low;distance=delta
                    if length==maximum:break
            used=length if length>=3 else 1
            if used==1:out.append(data[pos])
            else:
                flags|=1<<bit;d=distance-1
                if length<=16:out.extend(((length-1)<<4|d>>8,d&255))
                elif length<=272:
                    n=length-17;out.extend((n>>4,(n&15)<<4|d>>8,d&255))
                else:
                    n=length-273;out.extend((0x10|n>>12,(n>>4)&255,(n&15)<<4|d>>8,d&255))
            for i in range(max(pos,pos+used-4096),pos+used):
                key=data[i:i+3];entries=history.setdefault(key,[]);entries.append(i)
                if len(entries)>16:del entries[0]
            pos+=used
        out[flag_at]=flags
    return bytes(out)


class MapFile:
    def __init__(self, data):
        self.data = bytearray(unpack_map(data))
        if self.data[:8] != b'KP_m\0\0\0\2': raise ValueError('Unsupported Koopatlas map')
        self.layers = self.pointers(self.u(12), self.u(8))
        self.path_layer = next(p for p in self.layers if self.u(p) == 2)
        self.nodes = self.pointers(self.u(self.path_layer+12), self.u(self.path_layer+8))
        self.paths = self.pointers(self.u(self.path_layer+20), self.u(self.path_layer+16))
        self.worlds = [bytes(self.data[self.u(36)+i*40:self.u(36)+(i+1)*40]) for i in range(self.u(40))]
        self.tileset_start, self.tileset_count = self.u(20), self.u(16)
        self.imported_tilesets = []
        self.imported_images = {}
        max_sector = -1
        for layer in self.layers:
            if self.u(layer) != 0: continue
            left, top, right, bottom = struct.unpack_from('>4i', self.data, layer+12)
            for i in range((right-left+1)*(bottom-top+1)):
                n = struct.unpack_from('>H', self.data, layer+44+i*2)[0]
                if n != 65535: max_sector = max(max_sector, n)
        start = self.u(28)
        self.sectors = [bytes(self.data[start+i*512:start+(i+1)*512]) for i in range(max_sector+1)]

    def u(self, pos): return struct.unpack_from('>I', self.data, pos)[0]
    def put(self, pos, value): struct.pack_into('>I', self.data, pos, value)
    def pointers(self, pos, count): return list(struct.unpack_from(f'>{count}I', self.data, pos))
    def string(self, pos): return bytes(self.data[pos:self.data.index(0, pos)])
    def append(self, value, align=4):
        self.data.extend(b'\0' * (-len(self.data) % align))
        pos = len(self.data); self.data.extend(value); return pos
    def xy(self, node): return struct.unpack_from('>2h', self.data, self.nodes[node])
    def move(self, node, dx, dy):
        x,y = self.xy(node); struct.pack_into('>2h',self.data,self.nodes[node],x+dx,y+dy)
    def add_node(self, x, y, kind=0, key=0, dest=None, this=0, foreign=0):
        raw = bytearray(48)
        struct.pack_into('>2h4I2I', raw, 0, x,y,*([0xffffffff]*6))
        raw[31] = kind
        if kind == 4: raw[40] = key
        if kind == 3:
            struct.pack_into('>I4B',raw,40,self.append(dest.encode()+b'\0'),this,foreign,0,0)
        self.nodes.append(self.append(raw)); return len(self.nodes)-1
    def set_exit(self, node, other, path):
        x,y = self.xy(node); ox,oy = self.xy(other)
        direction = (0 if ox<x else 1) if oy==y else (2 if oy<y else 3)
        pos = self.nodes[node]+4+direction*4
        if self.u(pos) not in (0,0xffffffff): raise ValueError('New pipe overlaps an existing exit')
        self.put(pos,self.paths[path])
    def edge(self, a, b, available=3, animation=0, tile=0xffffffff, doodad=0xffffffff, slots=None):
        raw = struct.pack('>4I4BfI',self.nodes[a],self.nodes[b],tile,doodad,available,0,0,0,1.0,animation)
        self.paths.append(self.append(raw)); i=len(self.paths)-1
        if slots is None:
            self.set_exit(a,b,i); self.set_exit(b,a,i)
        else:
            for node, direction in zip((a,b),slots):
                pos=self.nodes[node]+4+direction*4
                if self.u(pos) not in (0,0xffffffff):raise ValueError('Pipe exit slot is occupied')
                self.put(pos,self.paths[i])
        return i
    def replace_end(self, path, node):
        pos=self.paths[path]; old=self.u(pos+4); start=self.nodes.index(self.u(pos))
        for direction in range(4):
            p=old+4+direction*4
            if self.u(p)==pos:self.put(p,0xffffffff)
        self.put(pos+4,self.nodes[node]); self.set_exit(node,start,path)
    def cells(self, layer):
        sx,sy,ex,ey=struct.unpack_from('>4i',self.data,layer+12)
        left,top,right,bottom=struct.unpack_from('>4i',self.data,layer+28)
        out={}
        for y in range(top,bottom+1):
            for x in range(left,right+1):
                i=(y//16-sy)*(ex-sx+1)+(x//16-sx)
                sector=struct.unpack_from('>H',self.data,layer+44+i*2)[0]
                if sector==65535:continue
                tile=struct.unpack_from('>H',self.sectors[sector],((y%16)*16+x%16)*2)[0]
                if tile!=65535:out[x,y]=tile
        return out
    def tile_layer(self, cells, texture):
        left=min(x for x,y in cells); right=max(x for x,y in cells)
        top=min(y for x,y in cells); bottom=max(y for x,y in cells)
        sx,sy,ex,ey=left//16,top//16,right//16,bottom//16
        indices=[]
        for y in range(sy,ey+1):
            for x in range(sx,ex+1):
                block=[cells.get((x*16+i,y*16+j),65535) for j in range(16) for i in range(16)]
                indices.append(len(self.sectors)); self.sectors.append(struct.pack('>256H',*block))
        raw=struct.pack('>IB3xI8i',0,255,texture,sx,sy,ex,ey,left,top,right,bottom)
        off=self.append(raw+struct.pack(f'>{len(indices)}H',*indices));self.layers.append(off);return off
    def translate_layer(self, layer, dx, dy):
        kind=self.u(layer)
        if kind==0:
            return self.tile_layer({(x+dx//24,y+dy//24):t for (x,y),t in self.cells(layer).items()},self.u(layer+8))
        if kind!=1: raise ValueError('Unsupported branch layer')
        children=[]
        for child in self.pointers(layer+12,self.u(layer+8)):
            raw=bytearray(self.data[child:child+28+self.u(child+24)*40])
            x,y=struct.unpack_from('>2f',raw);struct.pack_into('>2f',raw,0,x+dx,y+dy)
            children.append(self.append(raw))
        off=self.append(struct.pack('>IB3xI',1,255,len(children))+struct.pack(f'>{len(children)}I',*children))
        self.layers.append(off);return off
    def import_tileset(self, source, pointer):
        raw=bytearray(source.data[pointer:pointer+32]);name=source.string(struct.unpack_from('>I',raw,12)[0]-0x10000000)
        struct.pack_into('>I',raw,12,0x10000000+self.append(name+b'\0'))
        self.imported_tilesets.append(bytes(raw));return 0xf0000000+len(self.imported_tilesets)-1
    def pipe_doodad(self, source, child, dx, dy):
        raw=bytearray(source.data[child:child+28+source.u(child+24)*40])
        x,y=struct.unpack_from('>2f',raw);struct.pack_into('>2f',raw,0,x+dx,y+dy)
        if source is not self:
            tex=source.u(child+20);key=(id(source),tex)
            if key not in self.imported_images:
                obj=bytearray(source.data[tex:tex+32]);image=source.u(tex+12)-0x10000000
                image0=source.u(tex+8);w=(image0&1023)+1;h=((image0>>10)&1023)+1;fmt=(image0>>20)&15
                block={0:(8,8,32),1:(8,4,32),2:(8,4,32),3:(4,4,32),4:(4,4,32),
                       5:(4,4,32),6:(4,4,64),8:(8,8,32),9:(8,4,32),10:(4,4,32),14:(8,8,32)}
                if fmt not in block:raise ValueError('Unsupported map texture format')
                bw,bh,size=block[fmt];length=((w+bw-1)//bw)*((h+bh-1)//bh)*size
                image_copy=self.append(source.data[image:image+length],32)
                struct.pack_into('>I',obj,12,0x10000000+image_copy)
                self.imported_images[key]=self.append(obj,32)
            struct.pack_into('>I',raw,20,self.imported_images[key])
        return self.append(raw)
    def add_doodads(self, children):
        layer=self.append(struct.pack('>IB3xI',1,255,len(children))+struct.pack(f'>{len(children)}I',*children))
        self.layers.append(layer);return layer
    def place_doodad(self, child, x, bottom, scale):
        w,h=struct.unpack_from('>2f',self.data,child+8)
        struct.pack_into('>4f',self.data,child,x-w*scale/2,bottom-h*scale,w*scale,h*scale)
        for i in range(self.u(child+24)):
            anim=child+28+i*40;kind=self.u(anim+12)
            if kind in (0,1):
                start,end=struct.unpack_from('>2i',self.data,anim+16)
                struct.pack_into('>2i',self.data,anim+16,*[max(-16,min(16,round(v*scale))) for v in (start,end)])
            # Keep source curve, loop, frame count, delays and opacity phases;
            # only reset the runtime clock/reverse state for this new instance.
            self.put(anim+32,0);self.put(anim+36,0)
    def finish(self):
        if self.imported_tilesets:
            table=self.append(self.data[self.tileset_start:self.tileset_start+self.tileset_count*32]+b''.join(self.imported_tilesets),32)
            for layer in self.layers:
                if self.u(layer)!=0:continue
                pointer=self.u(layer+8)
                if pointer>=0xf0000000: self.put(layer+8,table+(self.tileset_count+pointer-0xf0000000)*32)
                elif self.tileset_start<=pointer<self.tileset_start+self.tileset_count*32:
                    self.put(layer+8,table+pointer-self.tileset_start)
            self.put(16,self.tileset_count+len(self.imported_tilesets));self.put(20,table)
        self.put(28,self.append(b''.join(self.sectors),32))
        self.put(self.path_layer+8,len(self.nodes));self.put(self.path_layer+12,self.append(struct.pack(f'>{len(self.nodes)}I',*self.nodes)))
        self.put(self.path_layer+16,len(self.paths));self.put(self.path_layer+20,self.append(struct.pack(f'>{len(self.paths)}I',*self.paths)))
        self.put(8,len(self.layers));self.put(12,self.append(struct.pack(f'>{len(self.layers)}I',*self.layers)))
        self.put(40,len(self.worlds));self.put(36,self.append(b''.join(self.worlds)))
        return pack_map(bytes(self.data))


def prepare_maps(resources, directory, catalogue):
    root=Path(resources)/'NewerSMBW'; out=Path(directory)/'maps';out.mkdir(parents=True,exist_ok=True)
    source=pkgutil.get_data(__package__,'map_patch.py') if __package__ else Path(__file__).read_bytes()
    source_hash=hashlib.sha256(source).hexdigest()
    signature=hashlib.sha256(json.dumps([MAP_PATCH_VERSION,source_hash,catalogue,HUB_ORDER,HUB_LANDMARKS,HUB_LOGO_ANCHORS,DESTINATION_LAYOUTS],sort_keys=True).encode()).hexdigest()
    expected={catalogue['maps'][i]['name'].rsplit('/',1)[1]+'.LZ' for i in {13,*[s['map'] for s in catalogue['starts']]}}
    marker=out/'map-cache.json'
    if marker.is_file():
        try:
            cached=json.loads(marker.read_text())
            if cached['signature']==signature and set(cached['files'])==expected and all(
                    (out/name).is_file() and hashlib.sha256((out/name).read_bytes()).hexdigest()==digest
                    for name,digest in cached['files'].items()):
                return [('/Maps/'+name,out/name) for name in sorted(expected)],cached['rules']
        except (ValueError,OSError,KeyError,TypeError):pass
    maps={r['id']:MapFile((root/(r['name'].lstrip('/')+'.LZ')).read_bytes()) for r in catalogue['maps']}
    hub=maps[13];source_hub=MapFile((root/'Maps/WSEL.kpbin.LZ').read_bytes())
    source_pipe=source_hub.pointers(source_hub.layers[19]+12,source_hub.u(source_hub.layers[19]+8))[0]
    source_front=source_hub.pointers(source_hub.layers[0]+12,source_hub.u(source_hub.layers[0]+8))[0]
    source_rules={world:[r['path'] for r in catalogue['paths'] if r['map']==13 and r['bit']==world-1]
                  for world in range(1,9)}
    retained={p for paths in source_rules.values() for p in paths}
    # Retain original branch path IDs, while replacing the shared loop topology.
    for node in hub.nodes:
        for direction in range(4):
            value=hub.u(node+4+direction*4)
            if value not in (0,0xffffffff) and (value not in hub.paths or hub.paths.index(value) not in retained):
                hub.put(node+4+direction*4,0xffffffff)
    for i,path in enumerate(hub.paths):
        if i not in retained:
            hub.data[path+16]=0;hub.put(path+8,0xffffffff);hub.put(path+12,0xffffffff)
    visual=[];pipes=[];fronts=[];rules=[];stops={};branch_edges={}
    texture=source_hub.u(source_hub.layers[18]+8)
    # Pure straight strips avoid copying old T-junctions and partial corners.
    def strip(ax,ay,bx,by):
        cells={}
        if ay==by:
            for x in range(min(ax,bx)//24,max(ax,bx)//24+1):
                cells[x,ay//24-1]=83;cells[x,ay//24]=100
        elif ax==bx:
            for y in range(min(ay,by)//24,max(ay,by)//24+1):
                cells[ax//24-1,y]=175;cells[ax//24,y]=176
        else:raise ValueError('Expected a straight route')
        return cells
    base={}
    for a,b in (((1560,1368),(3240,1368)),((1560,1704),(3240,1704)),
                ((1560,1368),(1560,1704)),((3240,1368),(3240,1704))):base.update(strip(*a,*b))
    # Reuse complete native rounded bends instead of overlapping horizontal
    # and vertical edge tiles (which left square protrusions at every corner).
    native_base=source_hub.cells(source_hub.layers[18])
    for sx,sy,tx,ty in ((63,56,64,56),(102,56,131,56),(63,67,64,67),(102,67,131,67)):
        for dx in range(5):
            for dy in range(5):
                base.pop((tx+dx,ty+dy),None)
                tile=native_base.get((sx+dx,sy+dy),12)
                if tile!=12:base[tx+dx,ty+dy]=tile
    base_layer=hub.tile_layer(base,texture);visual.append(base_layer);hub.put(hub.paths[72]+8,base_layer)
    hub.data[hub.paths[72]+16]=3
    for order,world in enumerate(HUB_ORDER):
        column=order if order<7 else 13-order;row=0 if order<7 else 1
        x,y=1680+column*240,1368+row*336
        start=catalogue['starts'][world-1]
        bit=next(i for i,r in enumerate(catalogue['rights']) if r['kind']=='world' and r['world']==world)
        if world<=8:
            edges=source_rules[world]
            nodes=sorted({source_hub.nodes.index(source_hub.u(source_hub.paths[e]+j)) for e in edges for j in (0,4)})
            stop=next(n for n in nodes if source_hub.data[source_hub.nodes[n]+31]==1 and source_hub.xy(n)[1] in (1368,1704))
            ox,oy=source_hub.xy(stop);dx,dy=x-ox,y-oy
            for n in nodes:hub.move(n,dx,dy)
            props=hub.translate_layer(source_hub.layers[19-world*2],dx,dy)
        else:
            mapping={}
            for old in (7,63,62,28,8,35):
                src=source_hub.nodes[old];raw=bytearray(source_hub.data[src:src+48])
                struct.pack_into('>6I',raw,4,*([0xffffffff]*6));raw[32]=0;struct.pack_into('>I',raw,36,0)
                ox,oy=source_hub.xy(old);struct.pack_into('>2h',raw,0,ox+x-2400,oy+y-1368)
                if raw[31]==4 and raw[40]:raw[40]=world
                if raw[31]==3:
                    dest_name=catalogue['maps'][start['map']]['name']
                    struct.pack_into('>I4B',raw,40,hub.append(dest_name.encode()+b'\0'),world,200+world,0,0)
                hub.nodes.append(hub.append(raw));mapping[old]=len(hub.nodes)-1
            edges=[]
            for old in (7,27,34,61,62):
                path=source_hub.paths[old]
                a=source_hub.nodes.index(source_hub.u(path));b=source_hub.nodes.index(source_hub.u(path+4))
                slots=tuple(next(i for i in range(4) if source_hub.u(source_hub.nodes[n]+4+i*4)==path) for n in (a,b))
                edge=hub.edge(mapping[a],mapping[b],0,source_hub.u(path+24),slots=slots)
                edges.append(edge);rules.append(dict(map=13,path=edge,bit=bit))
            stop=mapping[7]
            objects=[]
            for mid,li,ci,cx,cy,maximum in HUB_LANDMARKS[world]:
                source=maps[mid];layer=source.layers[li]
                child=source.pointers(layer+12,source.u(layer+8))[ci]
                w,h=struct.unpack_from('>2f',source.data,child+8)
                copied=hub.pipe_doodad(source,child,0,0);scale=min(1.,maximum/max(w,h))
                hub.place_doodad(copied,x+cx,y-180+cy+(30 if world>=10 else 0),scale)
                objects.append(copied)
            if world==9:
                background,label=objects
                bx,by,bw,bh=struct.unpack_from('>4f',hub.data,background)
                lw,lh=struct.unpack_from('>2f',hub.data,label+8)
                (fx,fy),(tx,ty)=HUB_LOGO_ANCHORS
                struct.pack_into('>2f',hub.data,label,bx+bw*fx-lw*tx,by+bh*fy-lh*ty)
            props=hub.add_doodads(objects)
            dest=maps[start['map']];ax,ay=dest.xy(start['node'])
            # Straight destination links use the explicitly requested free exit.
            direction={9:3,10:0,11:1,12:0,13:1,14:2}[world]
            vx,vy=((-1,0),(1,0),(0,-1),(0,1))[direction]
            distance,walk=DESTINATION_LAYOUTS[world]
            px,py=ax+vx*distance,ay+vy*distance
            approach=dest.add_node(ax+vx*walk+(24 if world==14 else 0),ay+vy*walk)
            extra_landing=None
            # The sprite bottom is 68 px below its native rim. The horizontal
            # tiles have transparent margins: their visible lower edge is +12,
            # not the nominal tile boundary +24. Seat the pipe on that edge.
            rim=dest.add_node(px,py-56)
            portal=dest.add_node(px,py+4,3,dest='/Maps/WSEL.kpbin',this=200+world,foreign=world)
            if world==14:extra_landing=dest.add_node(ax-24,ay-144)
            ground,pipe=destination_art(dest,source_hub,source_pipe,source_front,world,ax,ay,px,py)
            for a,b,animation,slots in ((start['node'],approach,4 if world==14 else 0,None),
                    (extra_landing if world==14 else approach,rim,4,None),(rim,portal,14,(0,2))):
                edge=dest.edge(a,b,0,animation,ground,pipe,slots=slots);rules.append(dict(map=start['map'],path=edge,bit=bit))
            if world==14:
                edge=dest.edge(approach,extra_landing,0,4,ground,pipe);rules.append(dict(map=start['map'],path=edge,bit=bit))
            definition=next((raw for raw in dest.worlds if raw[34]==world),None)
            if definition is None:raise ValueError('Missing destination world definition')
            raw=bytearray(definition);name=dest.string(struct.unpack_from('>I',raw)[0])
            struct.pack_into('>I',raw,0,hub.append(b'To '+name+b'\0'));raw[32]=world;raw[33]=0
            hub.worlds.append(bytes(raw))
        ground=hub.tile_layer({cell:tile for cell,tile in strip(x,y-132,x,y).items() if cell[1]<y//24},texture)
        for edge in edges:
            hub.put(hub.paths[edge]+8,ground);hub.put(hub.paths[edge]+12,props)
        # Suppress old per-node visual pointers; rights own each branch's layers.
        for edge in edges:
            for endpoint in (0,4):
                node=hub.u(hub.paths[edge]+endpoint);hub.put(node+20,0xffffffff);hub.put(node+24,0xffffffff)
        visual.extend((props,ground));stops[world]=stop;branch_edges[world]=edges
        pipes.append(hub.pipe_doodad(source_hub,source_pipe,x-1680,y-1368))
        fronts.append(hub.pipe_doodad(source_hub,source_front,x-1680,y-1368))
    # World-change markers retain the native "To ..." HUD style on each stop.
    boundaries={}
    for world,stop in stops.items():
        x,y=hub.xy(stop);left=hub.add_node(x-48,y,4,world);right=hub.add_node(x+48,y,4,world)
        hub.edge(left,stop);hub.edge(stop,right);boundaries[world]=(left,right)
    for row in (HUB_ORDER[:7],tuple(reversed(HUB_ORDER[7:]))):
        for a,b in zip(row,row[1:]):hub.edge(boundaries[a][1],boundaries[b][0])
    corners=[hub.add_node(x,y) for x,y in ((1608,1368),(3192,1368),(1608,1704),(3192,1704),
                                          (1560,1440),(3240,1440),(1560,1632),(3240,1632))]
    for a,b in ((corners[0],boundaries[1][0]),(boundaries[12][1],corners[1]),
                (corners[2],boundaries[9][0]),(boundaries[5][1],corners[3]),
                (corners[0],corners[4]),(corners[1],corners[5]),
                (corners[2],corners[6]),(corners[3],corners[7]),
                (corners[4],corners[6]),(corners[5],corners[7])):hub.edge(a,b)
    pipe_layer=hub.add_doodads(pipes)
    front_layer=hub.add_doodads(fronts)
    # Keep one shared background, with all conditional branches above it.
    hub.layers=[front_layer,hub.path_layer,pipe_layer,*visual,source_hub.layers[20],source_hub.layers[21]]
    for start in catalogue['starts']:
        if start['world'] not in (8,9):detach_first_marker(maps[start['map']],start)
    # Bombshell Bridge's three short exits fade into its jumps/bridge rather
    # than ending as rectangular dirt stubs. Keep the marker independently visible.
    start=next(s for s in catalogue['starts'] if s['world']==14)
    dest=maps[start['map']];ax,ay=dest.xy(start['node'])
    marker_layer=dest.u(dest.nodes[start['node']]+20);cells=dest.cells(marker_layer)
    x,y=ax//24,ay//24
    for dx,tile in ((-1,205),(0,206)):cells[x+dx,y-3]=tile
    for dx,tile in ((-1,1),(0,2)):cells[x+dx,y-2]=tile
    for dy,tile in ((-1,22),(0,41)):cells[x+1,y+dy]=tile
    for dy,tile in ((-1,121),(0,136)):cells[x+2,y+dy]=tile
    for dx,tile in ((-1,59),(0,60)):cells[x+dx,y+1]=tile
    for dx,tile in ((-1,237),(0,238)):cells[x+dx,y+2]=tile
    replace_tile_cells(dest,marker_layer,cells)
    outputs=[]
    for mid in {13,*[s['map'] for s in catalogue['starts']]}:
        filename=catalogue['maps'][mid]['name'].rsplit('/',1)[1]+'.LZ'
        path=out/filename;path.write_bytes(maps[mid].finish());outputs.append(('/Maps/'+filename,path))
    marker.write_text(json.dumps(dict(signature=signature,rules=rules,files={
        path.name:hashlib.sha256(path.read_bytes()).hexdigest() for _,path in outputs}),indent=2)+'\n')
    return outputs,rules
