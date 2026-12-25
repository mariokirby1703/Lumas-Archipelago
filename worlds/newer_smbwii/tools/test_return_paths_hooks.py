"""World 8's launch-star return and Minimega's World 2 return retain access locks."""
import json
import struct
from test_native_hooks import Native, ROOT


def main():
    n=Native();cases=0;layer,pointers,available=0x81400000,0x81401000,0x81402000
    n.write(n.address('apSettings')+16,0)
    for map_id,target,bit in((6,6,6),(9,16,1)):
        count=target+1;n.cpu.mem_write(layer,struct.pack('>6I',2,0,0,0,count,pointers))
        for i in range(count):
            pointer=0x81410000+i*32;n.write(pointers+i*4,pointer);n.cpu.mem_write(pointer,b'\0'*32)
        for owned in(0,1):
            n.write(n.address('events')+4144,(1<<bit)if owned else 0)
            for native in(0,3):
                n.cpu.mem_write(0x81410000+target*32+16,bytes([native]))
                n.call('APApplyMapRights__FP10dKPLayer_sPUci',layer,available,map_id)
                assert bytes(n.cpu.mem_read(available+target,1))==bytes([3 if owned and native else 0])
                cases+=1
    print(json.dumps(dict(build_id=json.loads((ROOT/'data/game_build.json').read_text())['build_id'],
                          return_route_cases_passed=cases,scope='emitted PAL2 code with engine doubles')))


if __name__=='__main__':main()
