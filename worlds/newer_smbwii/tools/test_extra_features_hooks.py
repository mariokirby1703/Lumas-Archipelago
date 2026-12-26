"""Compiled extra locks and random stock receipts; no playable seed generation."""
import json
import struct
from test_native_hooks import Native, ROOT
from unicorn import ppc_const as reg


def main():
    n=Native();cases=0;actor=0x81300000;save=0x81310000
    for prefix, opcode in (('_savefpr_',54),('_restfpr_',50)):
        for register in range(14,32):
            n.write(n.address(prefix+str(register)),(opcode<<26)|(register<<21)|(11<<16)|((-8*(32-register))&65535))
        n.write(n.address(prefix+'31')+4,0x4e800020)
    mailbox=n.address('gAPMailbox');settings=n.address('apSettings')
    n.intercepts[n.address('GetSpecificPlayerActor')]=lambda:actor
    n.intercepts[n.address('GetBlock__8SaveFileFi')]=lambda:save
    n.intercepts[n.address('CheckIfWriting__8SaveFileFv')]=lambda:0
    n.intercepts[n.address('SaveGame__FPvb')]=lambda:None
    n.write(n.address('Player_ID'),0)
    for profile,gate,bit in ((589,106,37),):
        n.cpu.mem_write(actor+8,struct.pack('>H',profile))
        n.mask(0);n.write(settings+16,0)
        assert n.call('APGate',gate,actor)==1  # Existing seeds remain playable.
        n.write(settings+16,16384)
        assert n.call('APGate',gate,actor)==0
        n.mask(1<<bit)
        assert n.call('APGate',gate,actor)==1
        cases+=3
    n.mask(0)
    n.cpu.mem_write(actor+8,struct.pack('>H',13))
    assert n.call('APGate',106,actor)==1  # Only the coaster actor is frozen.
    rows=json.loads((ROOT/'game_patch/hooks.json').read_text())
    assert not any(row['address']==0x80052EF0 for row in rows) # Rooftop Hop's area entry remains native.
    n.write(n.address('BG_GM_ptr'),0x81000000)
    n.intercepts[n.address('APPlayerInDemo')]=lambda:0
    n.intercepts[n.address('APPlayerIsStatus')]=lambda:0
    def bound(value):n.cpu.reg_write(reg.UC_PPC_REG_FPR1,struct.unpack('>Q',struct.pack('>d',value))[0])
    n.intercepts[n.address('APWrapLeft')]=lambda:bound(100.)
    n.intercepts[n.address('APWrapRight')]=lambda:bound(900.)
    for profile in(13,14,589):
        n.cpu.mem_write(actor+8,struct.pack('>H',profile))
        for loop,enabled,owned,status in((1,1,0,2),(0,1,0,2),(1,0,0,2),(1,1,1,2),(1,1,0,1)):
            n.write(n.address('APLoopType'),loop);n.write(settings+16,16384 if enabled else 0);n.mask((1<<38)if owned else 0)
            for x,expected in((90.,108.),(910.,892.),(500.,500.)):
                n.cpu.mem_write(actor+0xAC,struct.pack('>3f',x,700.,2.))
                n.call('APBeforePlayerWrap',actor,status)
                pos=struct.unpack('>3f',bytes(n.cpu.mem_read(actor+0xAC,12)))
                locked=profile in(13,14) and loop and enabled and not owned and status==2
                assert pos==((expected if locked else x),700.,2.)
                cases+=1
    n.write(n.address('APLoopType'),1);n.write(settings+16,16384);n.mask(0)
    n.cpu.mem_write(actor+8,struct.pack('>H',13))
    n.cpu.mem_write(actor+0xAC,struct.pack('>3f',90.,700.,2.))
    n.call('APHookPlayerWrap',actor,2,stops=(n.address('APHookPlayerWrapContinue'),))
    assert struct.unpack('>f',bytes(n.cpu.mem_read(actor+0xAC,4)))[0]==108.
    assert n.cpu.reg_read(reg.UC_PPC_REG_3)==actor and n.cpu.reg_read(reg.UC_PPC_REG_4)==2
    n.write(n.address('APLoopType'),0)
    cases+=3
    # Read the complete 42-bit mask through the native commit/ack protocol.
    n.write(mailbox+108,0xFFFFFFFF);n.write(mailbox+112,1023);n.write(mailbox+116,55)
    n.call('APReadUnlocks__Fv')
    assert n.read(mailbox+120)==55 and n.read(n.address('unlocks')+4)==1023
    n.write(mailbox+112,1024);n.write(mailbox+116,56);n.call('APReadUnlocks__Fv')
    assert n.read(mailbox+120)==55  # Out-of-range bits remain rejected.
    cases+=2
    n.mask(0);n.write(actor+0x1090,2)
    n.cpu.mem_write(save+9,b'\0'*8+b'\xA5')
    for index in range(1,65):
        n.write(mailbox+96,index);n.write(mailbox+100,index);n.write(mailbox+104,0x4E530007)
        n.call('APHandleInbox__Fbb',1,index%2)
        stock=bytes(n.cpu.mem_read(save+9,8))
        assert sum(stock)==index and n.read(mailbox+72)==index
        assert n.read(actor+0x1090)==2 and not n.read(n.address('unlocks'))
        n.call('APHandleInbox__Fbb',1,index%2)
        assert bytes(n.cpu.mem_read(save+9,8))==stock
        assert bytes(n.cpu.mem_read(save+17,1))==b'\xA5'
        cases+=4
    assert all(stock)  # The seeded random selector can reach all eight slots.
    print(json.dumps(dict(build_id=json.loads((ROOT/'data/game_build.json').read_text())['build_id'],
                          extra_feature_cases_passed=cases,scope='emitted PAL2 code with engine doubles; not a Dolphin playtest')))


if __name__=='__main__':main()
