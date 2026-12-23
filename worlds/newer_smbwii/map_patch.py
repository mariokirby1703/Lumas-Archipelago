"""Build extended blue-pipe maps from the user's clean Newer assets at install time."""
from pathlib import Path
import hashlib
import json
import struct

MAP_PATCH_VERSION = 2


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
        raw=bytearray(source.data[child:child+28])
        x,y=struct.unpack_from('>2f',raw);struct.pack_into('>2f',raw,0,x+dx,y+dy)
        if source is not self:
            tex=source.u(child+20);obj=bytearray(source.data[tex:tex+32]);image=source.u(tex+12)-0x10000000
            image_copy=self.append(source.data[image:],32)
            struct.pack_into('>I',obj,12,0x10000000+image_copy)
            struct.pack_into('>I',raw,20,self.append(obj,32))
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
    signature=hashlib.sha256(json.dumps([MAP_PATCH_VERSION,catalogue],sort_keys=True).encode()).hexdigest()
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
    hub=maps[13]; source_hub=MapFile((root/'Maps/WSEL.kpbin.LZ').read_bytes())
    pipe_layer=hub.layers[19]
    pipes=hub.pointers(pipe_layer+12,hub.u(pipe_layer+8)); source_pipe=pipes[0]
    # Extend the shared loop by three columns, preserving its original tile art.
    cells=hub.cells(hub.layers[18]); expanded={(x+(30 if x>=103 else 0),y):v for (x,y),v in cells.items()}
    for step in (10,20,30):
        expanded.update({(x+step,y):v for (x,y),v in cells.items() if 93<=x<=102})
    old_base=hub.layers[18]; new_base=hub.tile_layer(expanded,hub.u(old_base+8));hub.layers.pop()
    hub.layers[18]=new_base;hub.put(hub.paths[72]+8,new_base)
    for node in (9,10,11,12):hub.move(node,720,0)
    branches=[]; rules=[]
    for index,start in enumerate(catalogue['starts'][8:]):
        world=start['world']; column=index%3; row=index//3
        dx=240*(column+1);dy=336*row
        mapping={}
        for old in (7,63,62,28,8,35):
            src=source_hub.nodes[old];raw=bytearray(source_hub.data[src:src+48])
            struct.pack_into('>6I',raw,4,*([0xffffffff]*6));raw[32]=0;struct.pack_into('>I',raw,36,0)
            x,y=source_hub.xy(old);struct.pack_into('>2h',raw,0,x+dx,y+dy)
            if raw[31]==4 and raw[40]:raw[40]=world
            if raw[31]==3:
                dest=catalogue['maps'][start['map']]['name']
                struct.pack_into('>I4B',raw,40,hub.append(dest.encode()+b'\0'),world,200+world,0,0)
            hub.nodes.append(hub.append(raw));mapping[old]=len(hub.nodes)-1
        bit=next(i for i,r in enumerate(catalogue['rights']) if r['kind']=='world' and r['world']==world)
        for old in (7,27,34,61,62):
            p=source_hub.paths[old];a=source_hub.nodes.index(source_hub.u(p));b=source_hub.nodes.index(source_hub.u(p+4))
            tile=source_hub.u(p+8);doodad=source_hub.u(p+12)
            tile=hub.translate_layer(tile,dx,dy) if tile not in (0,0xffffffff) else 0xffffffff
            doodad=hub.translate_layer(doodad,dx,dy) if doodad not in (0,0xffffffff) else 0xffffffff
            slots=tuple(next(i for i in range(4) if source_hub.u(source_hub.nodes[n]+4+i*4)==p) for n in (a,b))
            edge=hub.edge(mapping[a],mapping[b],0,source_hub.u(p+24),tile,doodad,slots)
            rules.append(dict(map=13,path=edge,bit=bit))
        stop=mapping[7];x,y=hub.xy(stop)
        left=hub.add_node(x-48,y,4,world);right=hub.add_node(x+48,y,4,world)
        hub.edge(left,stop);hub.edge(stop,right);branches.append((left,right))
        pipes.append(hub.pipe_doodad(hub,source_pipe,x-1680,y-1368))
        dest=maps[start['map']]; anchor=start['node']; ax,ay=dest.xy(anchor)
        exits=[dest.u(dest.nodes[anchor]+4+i*4) for i in range(4)]
        direction=next(i for i in (2,0,1,3) if exits[i] in (0,0xffffffff))
        vx,vy=((-1,0),(1,0),(0,-1),(0,1))[direction];ox,oy=ax+vx*240,ay+vy*240
        corner=None
        if direction==3:
            corner=dest.add_node(ax,oy);ox+=240
        outside=dest.add_node(ox,oy,1);approach=dest.add_node(ox,oy-72)
        portal=dest.add_node(ox,oy-180,3,dest='/Maps/WSEL.kpbin',this=200+world,foreign=world)
        cap=dest.add_node(ox,oy-96,1)
        texture=dest.import_tileset(source_hub,source_hub.u(source_hub.layers[16]+8))
        ground={(x+(ox-1680)//24,y+(oy-1368)//24):v for (x,y),v in source_hub.cells(source_hub.layers[16]).items()}
        base=source_hub.cells(source_hub.layers[18])
        if vy==0:
            for x in range(min(ax,ox)//24,max(ax,ox)//24+1):
                for dy2 in (0,1):ground[x,ay//24-1+dy2]=base[75,56+dy2]
        else:
            for y in range(min(ay,oy)//24,max(ay,oy)//24+1):
                for dx2 in (0,1):ground[ax//24-1+dx2,y]=base[63+dx2,62]
            if corner is not None:
                for x in range(ax//24,ox//24+1):
                    for dy2 in (0,1):ground[x,oy//24-1+dy2]=base[75,56+dy2]
        tile=dest.tile_layer(ground,texture)
        links=[(anchor,corner if corner is not None else outside,0,tile)]
        if corner is not None:links.append((corner,outside,0,0xffffffff))
        links.extend(((outside,approach,0,0xffffffff),(approach,portal,4,0xffffffff),(portal,cap,14,0xffffffff)))
        for a,b,anim,visual in links:
            # Match Newer's real pipe node's jump/pipe exit slots exactly.
            slots=(2,3) if anim==4 else (0,2) if anim==14 else None
            edge=dest.edge(a,b,0,anim,visual,slots=slots);rules.append(dict(map=start['map'],path=edge,bit=bit))
        dest.add_doodads([dest.pipe_doodad(source_hub,source_pipe,ox-1680,oy-1368)])
        definition=next((raw for raw in dest.worlds if raw[34]==world),None)
        if definition is None:raise ValueError('Missing destination world definition')
        raw=bytearray(definition);name=dest.string(struct.unpack_from('>I',raw)[0])
        struct.pack_into('>I',raw,0,hub.append(name+b'\0'));raw[32]=world;raw[33]=0
        hub.worlds.append(bytes(raw))
    hub.replace_end(45,branches[0][0]);hub.edge(branches[0][1],branches[1][0]);hub.edge(branches[1][1],branches[2][0]);hub.edge(branches[2][1],9)
    hub.replace_end(11,branches[5][1]);hub.edge(47,branches[3][0]);hub.edge(branches[3][1],branches[4][0]);hub.edge(branches[4][1],branches[5][0])
    old_pipe_layer=hub.layers[19];new_pipe_layer=hub.add_doodads(pipes);hub.layers.pop();hub.layers[19]=new_pipe_layer
    outputs=[]
    for mid in {13,*[s['map'] for s in catalogue['starts'][8:]]}:
        filename=catalogue['maps'][mid]['name'].rsplit('/',1)[1]+'.LZ'
        path=out/filename;path.write_bytes(maps[mid].finish());outputs.append(('/Maps/'+filename,path))
    marker.write_text(json.dumps(dict(signature=signature,rules=rules,files={
        path.name:hashlib.sha256(path.read_bytes()).hexdigest() for _,path in outputs}),indent=2)+'\n')
    return outputs,rules
