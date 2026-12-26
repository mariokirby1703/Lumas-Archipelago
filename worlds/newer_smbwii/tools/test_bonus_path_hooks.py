"""Compare emitted bonus-fortress road gates with the exported native junctions."""
import json
import random
from test_native_hooks import Native, ROOT


def main():
    n=Native();cases=0
    data=json.loads((ROOT/'data/bonus_path_rules.json').read_text())
    routes=json.loads((ROOT/'data/regular_paths.json').read_text())
    catalogue=json.loads((ROOT/'data/map_catalogue.json').read_text())
    base=len(catalogue['rights'])
    bonus={17,*(base+i for i,r in enumerate(routes) if tuple(r['source']) in ((9,4),(9,9),(9,14)))}
    events=n.address('events');layer,pointers,availability=0x81400000,0x81401000,0x81402000
    count=320
    n.write(layer+16,count);n.write(layer+20,pointers)
    for i in range(count):n.write(pointers+i*4,0x81500000+i*32)
    def evaluate(expr,mask,ordinary_free):
        if 'bit' in expr:
            bit=expr['bit']
            return bool(mask&(1<<bit)) or (ordinary_free and bit>=base and bit not in bonus)
        values=[evaluate(t,mask,ordinary_free) for t in expr['terms']]
        return all(values) if expr['kind']=='and' else any(values)
    masks=[0,(1<<324)-1,*[1<<b for b in sorted(bonus)],1<<15]
    rng=random.Random(23014);masks += [rng.getrandbits(324) for _ in range(12)]
    n.intercepts[n.address('GetBlock__8SaveFileFi')]=lambda:0x81300000
    n.intercepts[n.address('GetLevelCondition__9SaveBlockFii')]=lambda:0
    for mode in (0,1,2):
        n.write(n.address('apSettings')+16,524288|(256 if mode==1 else 12288 if mode==2 else 0))
        for mask in masks:
            n.write(events+4144,mask&0xffffffff);n.write(events+4148,(mask>>32)&0xffffffff)
            for word in range(16):n.write(events+4232+word*4,(mask>>(64+word*32))&0xffffffff)
            for mid in sorted({r['map'] for r in data}):
                n.call('APApplyMapRights__FP10dKPLayer_sPUci',layer,availability,mid)
                for row in data:
                    if row['map']!=mid:continue
                    for index in row['paths']:
                        if mode==2:
                            regular=json.loads((ROOT/'data/regular_path_rules.json').read_text())
                            replacement=next((r['expression'] for r in regular if r['map']==mid and index in r['paths']),row['expression'])
                            expected=evaluate(replacement,mask,False)
                        else: expected=evaluate(row['expression'],mask,True)
                        actual=bytes(n.cpu.mem_read(availability+index,1))[0]
                        assert bool(actual)==expected,(mode,mid,index,mask,expected,actual)
                        cases+=1
    # At the shared B-Fortress/3-Tower junction, either item can open the road.
    junction=next(r for r in data if r['map']==1 and 142 in r['paths'])
    b=next(bit for bit in bonus if bit!=17 and routes[bit-base]['source']==[9,9])
    assert evaluate(junction['expression'],1<<b,True)
    assert evaluate(junction['expression'],1<<15,True)
    assert not evaluate(junction['expression'],0,True)
    print(json.dumps(dict(bonus_path_cases_passed=cases+3,scope='emitted PAL2 plus native map-condition metadata; engine doubles')))


if __name__=='__main__':main()
