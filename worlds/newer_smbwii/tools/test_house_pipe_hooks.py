"""Emitted PAL2 success-only house completion, coloured pipes and secret tails."""
import json
import struct
from test_native_hooks import Native, ROOT
from unicorn import ppc_const as reg


def main():
    n=Native();cases=0;save=0x81310000;actor=0x81300000
    flags={};saves=[]
    for prefix, opcode in (('_savefpr_',54),('_restfpr_',50)):
        for register in range(14,32):
            n.write(n.address(prefix+str(register)),(opcode<<26)|(register<<21)|(11<<16)|((-8*(32-register))&65535))
        n.write(n.address(prefix+'31')+4,0x4e800020)
    def key():return tuple(n.cpu.reg_read(getattr(reg,f'UC_PPC_REG_{r}')) for r in(4,5))
    n.intercepts[n.address('GetBlock__8SaveFileFi')]=lambda:save
    n.intercepts[n.address('GetLevelCondition__9SaveBlockFii')]=lambda:flags.get(key(),0)
    def change(remove=False):
        k=key();value=n.cpu.reg_read(reg.UC_PPC_REG_6)
        flags[k]=(flags.get(k,0)&~value) if remove else (flags.get(k,0)|value)
    n.intercepts[n.address('SetLevelCondition__9SaveBlockFiii')]=lambda:change()
    n.intercepts[n.address('UnsetLevelCondition__9SaveBlockFiii')]=lambda:change(True)
    n.intercepts[n.address('APRequestNativeSave__Fv')]=lambda:saves.append(True)
    events=n.address('events');settings=n.address('apSettings')
    def has(index):return bool(n.read(events+16+(index//32)*4)&(1<<(index%32)))
    def course(w,l,area=0,zone=0):
        n.cpu.mem_write(n.address('APStartInfo')+12,bytes((w,l)))
        n.cpu.mem_write(0x81010000+0x120E,bytes((area,zone)))
    for w,l in ((0,32),(0,33)):
        course(w,l);index=(w*42+l)*64+5
        flags[w,l]=0x230  # Native failed return must not close the house.
        n.call('APRestoreLevelFacts',save)
        assert flags[w,l]==0x200 and not has(index)
        n.call('APRecordHouse__Fv')
        assert has(index) and flags[w,l]==0x600
        # Native clear facts survive restart even with sanity disabled.
        n.write(events+16+(index//32)*4,0)
        n.call('APRestoreLevelFacts',save)
        assert flags[w,l]==0x610
        n.call('APObserveSave__FP9SaveBlock',save)
        assert has(index)
        cases+=4
    n.write(settings+16,131072)
    for room,(x,y,bit) in enumerate(((1792,1440,27),(1904,1392,28),(2016,1344,25),(2128,1296,26))):
        course(0,40)
        n.cpu.mem_write(actor+0xAC,struct.pack('>3f',x,-y,0))
        n.mask(1<<33)
        assert n.call('APGate',33,actor)==0
        n.mask((1<<33)|(1<<bit))
        assert n.call('APGate',33,actor)==1
        n.call('APRecordYoshiPipe');assert not has(40*64+6+room)
        course(0,40,1,room)
        n.call('APRecordYoshiPipe');assert has(40*64+6+room)
        cases+=4
    # New path bit is beyond every old transport bit and overrides grouped paths.
    layer,pointers,available=0x81400000,0x81401000,0x81402000
    count=300;n.cpu.mem_write(layer,struct.pack('>6I',2,0,0,0,count,pointers))
    for i in range(count):
        p=0x81410000+i*32;n.write(pointers+i*4,p);n.cpu.mem_write(p,b'\0'*32)
    for owned in (0,1,0):
        n.write(settings+16,131072|8192|4096)
        n.write(events+4232+((323-64)//32)*4,(1<<(323%32)) if owned else 0)
        n.call('APApplyMapRights__FP10dKPLayer_sPUci',layer,available,0)
        assert bytes(n.cpu.mem_read(available+1,3))==bytes([3 if owned else 0])*3
        cases+=3
    for owned in (0,1,0):
        n.write(settings+16,256)
        n.write(events+4144,(1<<5)|(1<<19) if owned else 1<<5)
        for i in (127,128,129,157,164,167,183,218,225,226,227):
            n.cpu.mem_write(0x81410000+i*32+16,b'\x03');n.cpu.mem_write(available+i,b'\x03')
        n.call('APApplyMapRights__FP10dKPLayer_sPUci',layer,available,1)
        for i in (127,128,129,157,164,167,183,218,225,226,227):assert bytes(n.cpu.mem_read(available+i,1))==bytes([3 if owned else 0])
        cases+=11
    print(json.dumps(dict(build_id=json.loads((ROOT/'data/game_build.json').read_text())['build_id'],house_pipe_cases_passed=cases,scope='emitted PAL2 with engine doubles')))


if __name__=='__main__':main()
