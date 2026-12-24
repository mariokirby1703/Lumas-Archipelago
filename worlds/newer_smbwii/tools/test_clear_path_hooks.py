"""Exercise compiled clear-bundle predicates, junctions and free pipe connectors."""
import json
import random
import struct
from test_native_hooks import Native, ROOT


def main():
    n=Native();data=json.loads((ROOT/'data/map_catalogue.json').read_text())
    rules=json.loads((ROOT/'data/regular_path_rules.json').read_text())
    routes=json.loads((ROOT/'data/regular_paths.json').read_text())
    extra=json.loads((ROOT/'data/extended_hub.json').read_text())
    base=len(data['rights']);events=n.address('events');cases=0
    n.intercepts[n.address('GetBlock__8SaveFileFi')]=lambda:0x81300000
    n.intercepts[n.address('GetLevelCondition__9SaveBlockFii')]=lambda:0
    n.write(n.address('apSettings')+16,8192|4096)
    layer,pointers,available=0x81400000,0x81401000,0x81402000
    def evaluate(expr,mask):
        if 'bit' in expr:return bool(mask&(1<<expr['bit']))
        values=[evaluate(t,mask) for t in expr['terms']]
        return all(values) if expr['kind']=='and' else any(values)
    masks=[0,(1<<(base+len(routes)))-1]+[1<<i for i in range(base+len(routes))]
    rng=random.Random(23);masks += [rng.getrandbits(base+len(routes)) for _ in range(16)]
    for mid in sorted({r['map'] for r in rules}):
        all_rules=[r for r in data['paths']+extra if r['map']==mid]
        conditions=[r for r in rules if r['map']==mid]
        free={r['path'] for r in data['blue_routes']+extra if r['map']==mid and r['map']!=13}
        count=max([r['path'] for r in all_rules]+[p for r in conditions for p in r['paths']]+list(free))+1
        n.cpu.mem_write(layer,struct.pack('>6I',2,0,0,0,count,pointers))
        for i in range(count):
            path=0x81410000+i*32;n.write(pointers+i*4,path);n.cpu.mem_write(path,b'\0'*32)
        for mask in masks:
            n.write(events+4112,mask&0xFFFFFFFF);n.write(events+4116,(mask>>32)&0xFFFFFFFF)
            for word in range(16):n.write(events+4168+word*4,(mask>>(64+word*32))&0xFFFFFFFF)
            n.call('APExpansionSync__Fv')
            n.cpu.mem_write(available,b'\x03'*count)
            for i in range(count):n.cpu.mem_write(0x81410000+i*32+16,b'\x03')
            n.call('APApplyMapRights__FP10dKPLayer_sPUci',layer,available,mid)
            for row in conditions:
                expected=3 if evaluate(row['expression'],mask) else 0
                for path in row['paths']:
                    assert bytes(n.cpu.mem_read(available+path,1))==bytes([expected]),(mid,path,mask,row)
                    cases+=1
            for path in free:
                assert bytes(n.cpu.mem_read(available+path,1))==b'\x03',(mid,path,mask)
                cases+=1
    # Live redraw must combine shared artwork instead of letting the final
    # locked path/node hide a granted path. Exercise both grants and removals.
    nodes,pair,shared,private=0x81500000,0x81501000,0x81502000,0x81503000
    n.cpu.mem_write(layer,struct.pack('>6I',2,0,2,nodes,2,pointers))
    n.intercepts[n.address('isUnlocked__9dKPNode_sFv')]=lambda:0
    for i in range(2):
        node=pair+i*64;path=0x81410000+i*32
        n.cpu.mem_write(node,b'\0'*64);n.write(nodes+i*4,node)
        n.write(node+20,shared);n.cpu.mem_write(node+32,b'\x01')
        n.write(path+8,shared);n.write(path+12,private if i else 0)
    for owned in (1,0,1):
        n.cpu.mem_write(0x81410000+16,bytes([3 if owned else 0]))
        n.cpu.mem_write(0x81410000+32+16,b'\0')
        n.call('APRevealAvailableMapLayers',layer)
        assert bytes(n.cpu.mem_read(shared+4,1))==bytes([255 if owned else 0])
        assert bytes(n.cpu.mem_read(private+4,1))==b'\0'
        assert bytes(n.cpu.mem_read(pair+32,1))==b'\0'
        cases+=3
    print(json.dumps(dict(build_id=json.loads((ROOT/'data/game_build.json').read_text())['build_id'],
                          grouped_path_cases_passed=cases,routes=len(routes),
                          scope='emitted PAL2 code with engine doubles; not a Dolphin playtest')))


if __name__=='__main__':main()
