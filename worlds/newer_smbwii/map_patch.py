"""Build extended blue-pipe maps from the user's clean Newer assets at install time."""
from pathlib import Path
import hashlib
import json
import struct

MAP_PATCH_VERSION = 7
HUB_ORDER = (1, 10, 2, 11, 3, 4, 12, 5, 13, 6, 14, 7, 8, 9)
# Pinned Newer v1.30 layer/child references, selected visually from the actual
# source maps. Each entry is (map, layer, child, x, bottom_y, maximum_size).
# Do not import nearby shadows, terrain chunks or alternate animation frames.
HUB_LANDMARKS = {
    9: ((12,12,0,0,-15,90),),
    10: ((8,16,0,-65,-30,90),(8,16,1,15,-75,90),(8,16,3,68,-20,80),
         (8,15,5,-48,20,60),(8,23,20,48,20,70)),
    11: ((9,15,3,0,-75,90),(9,15,5,-62,-10,85),(9,15,31,62,-10,85)),
    12: ((11,14,0,-65,-10,100),(11,14,0,65,-10,100),(11,17,5,0,-65,75)),
    13: ((10,14,72,-65,-5,75),(10,14,75,0,-5,85),
         (10,14,73,65,-5,70),(10,14,0,35,-60,55)),
    14: ((1,0,0,-68,-5,100),(1,0,0,68,-5,90),
         (1,97,7,-24,-10,38),(1,97,17,25,-35,38)),
}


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
    signature=hashlib.sha256(json.dumps([MAP_PATCH_VERSION,catalogue,HUB_ORDER,HUB_LANDMARKS],sort_keys=True).encode()).hexdigest()
    expected={catalogue['maps'][i]['name'].rsplit('/',1)[1]+'.LZ' for i in {13,*[s['map'] for s in catalogue['starts'][8:]]}}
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
    visual=[];pipes=[];rules=[];stops={};branch_edges={}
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
                struct.pack_into('>4f',hub.data,copied,x+cx-w*scale/2,y-180+cy-h*scale,w*scale,h*scale)
                hub.put(copied+24,0)
                objects.append(copied)
            props=hub.add_doodads(objects)
            dest=maps[start['map']];ax,ay=dest.xy(start['node'])
            # Straight destination links use the explicitly requested free exit.
            direction={9:3,10:0,11:1,12:0,13:1,14:2}[world]
            vx,vy=((-1,0),(1,0),(0,-1),(0,1))[direction];px,py=ax+vx*240,ay+vy*240
            approach=dest.add_node(px,py)
            rim=dest.add_node(px,py-108)
            portal=dest.add_node(px,py-48,3,dest='/Maps/WSEL.kpbin',this=200+world,foreign=world)
            # Keep the new foreground strip away from Mario and the level icon.
            ground=dest.tile_layer(strip(ax+vx*72,ay+vy*72,px,py),dest.import_tileset(source_hub,texture))
            pipe=dest.add_doodads([dest.pipe_doodad(source_hub,source_pipe,px-1680,py-108-1188)])
            for a,b,animation,slots in ((start['node'],approach,0,None),
                    (approach,rim,4,(0 if direction==3 else 2,3)),(rim,portal,14,(0,2))):
                edge=dest.edge(a,b,0,animation,ground,pipe,slots=slots);rules.append(dict(map=start['map'],path=edge,bit=bit))
            # The imported graphics must be above the destination's terrain.
            dest.layers.remove(pipe);dest.layers.remove(ground);dest.layers[0:0]=[pipe,ground]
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
    # Keep one shared background, with all conditional branches above it.
    hub.layers=[hub.path_layer,pipe_layer,*visual,source_hub.layers[20],source_hub.layers[21]]
    outputs=[]
    for mid in {13,*[s['map'] for s in catalogue['starts'][8:]]}:
        filename=catalogue['maps'][mid]['name'].rsplit('/',1)[1]+'.LZ'
        path=out/filename;path.write_bytes(maps[mid].finish());outputs.append(('/Maps/'+filename,path))
    marker.write_text(json.dumps(dict(signature=signature,rules=rules,files={
        path.name:hashlib.sha256(path.read_bytes()).hexdigest() for _,path in outputs}),indent=2)+'\n')
    return outputs,rules
