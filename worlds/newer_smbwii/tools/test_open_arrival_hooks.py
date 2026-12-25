"""Emitted Open World secret dependencies and all six added-pipe arrivals."""
import json
import struct
from test_native_hooks import Native, ROOT
from unicorn import ppc_const as reg


def main():
    n=Native();cases=0;events=n.address('events');settings=n.address('apSettings')
    data=json.loads((ROOT/'data/map_catalogue.json').read_text())
    dependencies=json.loads((ROOT/'data/open_dependencies.json').read_text())
    layer,pointers,available=0x81400000,0x81401000,0x81402000;count=400
    n.cpu.mem_write(layer,struct.pack('>6I',2,0,0,0,count,pointers))
    for i in range(count):
        p=0x81410000+i*32;n.write(pointers+i*4,p);n.cpu.mem_write(p,b'\0'*32)
    world_mask=sum(1<<i for i,row in enumerate(data['rights']) if row['kind']!='secret')
    secret_bits=[i for i,row in enumerate(data['rights']) if row['kind']=='secret']
    masks=[world_mask, (1<<len(data['rights']))-1]+[world_mask|(1<<i) for i in secret_bits]
    n.write(settings+16,256)
    for mask in masks:
        n.write(events+4144,mask&0xffffffff);n.write(events+4148,mask>>32)
        for mid in sorted({r['map'] for r in dependencies}):
            n.cpu.mem_write(available,b'\x03'*count)
            for i in range(count):n.cpu.mem_write(0x81410000+i*32+16,b'\x03')
            n.call('APApplyMapRights__FP10dKPLayer_sPUci',layer,available,mid)
            for row in dependencies:
                if row['map']!=mid:continue
                expected=3 if any(mask&term==term for term in row['terms']) else 0
                assert bytes(n.cpu.mem_read(available+row['path'],1))==bytes([expected]),(row,mask)
                cases+=1
    wm,mapfile,worlds=0x81500000,0x81502000,0x81503000
    n.write(n.address('instance__14dScKoopatlas_c'),wm)
    n.write(wm+0x110,mapfile);n.write(mapfile+0x24,worlds);n.write(mapfile+0x28,2)
    copied=[];played=[]
    copy=next(k for k in n.symbols if k.startswith('copyWorldDefToSave__'))
    n.intercepts[n.address(copy)]=lambda:copied.append(n.cpu.reg_read(reg.UC_PPC_REG_4))
    n.intercepts[n.address('play__8dKPMusicFi')]=lambda:played.append(n.cpu.reg_read(reg.UC_PPC_REG_3))
    for world,mid in((9,12),(10,8),(11,9),(12,11),(13,10),(14,1)):
        setting=0x10000000|((200+world)<<20)
        n.write(wm+4,setting);n.write(wm+0xEC,mid)
        n.cpu.mem_write(worlds+34,b'\x01')
        n.cpu.mem_write(worlds+40+33,bytes((world+100,world)))
        assert n.call('APAddedArrivalWorld',mid,setting)==world
        before=len(played);n.call('APFinishSeedMap__Fv')
        assert played[-1]==world+100 and copied[-1]==worlds+40 and len(played)==before+1
        n.write(wm+0xEC,13);n.call('APFinishSeedMap__Fv')
        assert len(played)==before+1 and n.call('APAddedArrivalWorld',mid,setting&~0x10000000)==0
        cases+=4
    print(json.dumps(dict(build_id=json.loads((ROOT/'data/game_build.json').read_text())['build_id'],open_arrival_cases_passed=cases,scope='emitted PAL2 with engine doubles; actual music playback not established')))


if __name__=='__main__':main()
