"""Emitted PAL2 regressions for the December TODOs; explicit engine doubles."""
import json
import struct
from test_native_hooks import Native, ROOT
from unicorn import ppc_const as reg


def main():
    n = Native(); cases = 0
    actor, physics, state_args = 0x81300000, 0x81310000, 0x81320000
    settings = n.address('apSettings')
    n.write(settings + 16, 262144)
    n.mask(0)
    assert n.call('APHookLakituCloud', actor, 0) == 0
    n.mask(1 << 40)
    n.call('APHookLakituCloud', actor, 0, stops=(n.address('APHookLakituCloudContinue'),))
    assert n.stopped == n.address('APHookLakituCloudContinue'); cases += 2
    # Old seed settings retain their original un-gated cloud and motion objects.
    n.mask(0); n.write(settings+16, 0)
    assert n.call('APGate', 40, actor) == 1
    n.write(settings+16, 262144); cases += 1
    manager=0x81350000;controllers=[0x81351000+i*256 for i in range(4)]
    n.write(n.address('RemoconMng'),manager)
    for i,controller in enumerate(controllers):n.write(manager+4+i*4,controller)
    for owned in (False,True):
        n.mask((1 << 41) if owned else 0)
        for controller in controllers:
            n.cpu.mem_write(controller+0x8C,b'\x01\x00\x12\x34')
        n.call('APMotionControlTick')
        for controller in controllers:
            assert bytes(n.cpu.mem_read(controller+0x8C,4)) == (b'\x01\x00\x12\x34' if owned else b'\x01\x00\0\0')
            cases+=1
    for profile in (460,463,464,465,466,509,535,590,294):
        n.cpu.mem_write(actor+8, struct.pack('>H', profile));n.mask(0)
        assert n.call('APGate',106,actor)==1;cases+=1
    # Newer's timed sprite spawner reuses a former vanilla motion profile.
    n.cpu.mem_write(actor+8,struct.pack('>H',120)); n.mask(0)
    assert n.call('APGate',106,actor) == 1; cases += 1
    # Every contact path is rejected before it can store a pending press.
    for profile, bit in ((72,31),(73,29),(74,30),(77,31),(78,29),(79,30),(498,31)):
        n.cpu.mem_write(actor+8,struct.pack('>H',profile)); n.write(physics+4,actor)
        n.cpu.mem_write(actor+0x894,b'\0'*24)
        n.mask(0)
        assert n.call('APHookSwitchContact',physics,0) == 0
        for hook in ('APHookSwitchSolidTop','APHookSwitchSolidBottom','APHookBlockContactTop',
                     'APHookBlockContactBottom','APHookBlockContactSide'):
            assert n.call(hook,actor,0) == 0; cases += 1
        assert bytes(n.cpu.mem_read(actor+0x894,24)) == b'\0'*24
        n.mask(1 << bit)
        n.call('APHookSwitchContact',physics,0,stops=(n.address('APHookSwitchContactContinue'),))
        assert n.stopped == n.address('APHookSwitchContactContinue'); cases += 2
    # Trampolines, frozen enemies and portable blocks belong to Pickup, not Grab.
    for profile in (497,412,413,414):
        n.cpu.mem_write(actor+8,struct.pack('>H',profile))
        n.mask(1 << 18); assert n.call('APGate',18,actor) == 0
        n.mask(1 << 19); assert n.call('APGate',18,actor) == 1; cases += 2
    # Penguin belly slides use Penguin+Sliding, without Crouch.
    n.cpu.mem_write(actor+8,struct.pack('>H',13)); n.write(actor+0x1090,5)
    for mask, expected in ((0,0),(1 << 13,1),((1 << 3)|(1 << 14),1)):
        n.mask(mask); assert n.call('APGate',13,actor) == expected; cases += 1
    for mask, expected in ((1 << 3,False),((1 << 3)|(1 << 14),True),(1 << 13,False)):
        n.mask(mask); n.write(state_args,n.address('APMarioPenguinSlideState')); n.write(state_args+4,0)
        n.call('APFilterPlayerState',actor,state_args,state_args+4)
        assert (n.read(state_args)==n.address('APMarioPenguinSlideState')) == expected; cases += 1
    # Shake-off climbing is Ground Spin; ordinary jump and propeller remain independent.
    n.intercepts[n.address('APPlayerIsStatus')] = lambda: int(n.cpu.reg_read(reg.UC_PPC_REG_4)==0x33)
    n.mask(0); assert n.call('APHookGridShakeJump',actor) == 0
    n.mask(1 << 11)
    n.call('APHookGridShakeJump',actor,stops=(n.address('APHookGridShakeJumpContinue'),))
    assert n.stopped == n.address('APHookGridShakeJumpContinue'); cases += 2
    n.intercepts[n.address('APPlayerIsStatus')] = lambda:0
    n.write(actor+0x1090,4)
    for grounded in (0,1):
        n.write(actor+0x10D4,grounded); n.mask(1 << 4)
        n.call('APHookSpin',actor,stops=(n.address('APHookSpinContinue'),))
        assert n.stopped==n.address('APHookSpinContinue'); cases += 1
    n.mask((1 << 9)|(1 << 10))
    n.call('APHookJumpTier',actor,stops=(n.address('APHookJumpTierContinue'),))
    assert n.stopped==n.address('APHookJumpTierContinue'); cases += 1
    # Real CANNON_PIPE entry is independent of crouch, running, spin and motion.
    n.mask(0);assert n.call('APHookCannonPipeContact',physics,actor)==0
    n.mask(1 << 33)
    n.call('APHookCannonPipeContact',physics,actor,stops=(n.address('APHookCannonPipeContactContinue'),))
    assert n.stopped==n.address('APHookCannonPipeContactContinue');cases+=2
    # Up/down are reversed in the same key fields read by native pipe entry,
    # including the grounded cannon's buttonDown requirement.
    events=n.address('events'); n.write(events+4140,1800)
    for original,expected in ((1,2),(2,1),(4,8),(8,4)):
        n.cpu.mem_write(physics,b'\0'*64)
        n.cpu.mem_write(physics+4,struct.pack('>2H',original,original))
        n.call('APAfterKeyUpdate',physics)
        assert bytes(n.cpu.mem_read(physics+4,4))==struct.pack('>2H',expected,expected); cases += 1
    # Goal-pole receipts must remain pending, survive map return, then apply once.
    save,timer=0x81330000,0x81340000; mailbox=n.address('gAPMailbox')
    n.write(n.address('Player_ID'),0); n.write(n.address('GameTimer'),timer)
    n.intercepts[n.address('GetBlock__8SaveFileFi')]=lambda:save
    n.intercepts[n.address('GetSpecificPlayerActor')]=lambda:actor
    n.write(actor+0x1090,0);n.write(actor+0x14E0,0)
    n.intercepts[n.address('APSetTimer')]=lambda:None
    n.intercepts[n.address('APEndStar')]=lambda:None
    for index,item in enumerate(range(0x4E530010,0x4E530018),1):
        n.intercepts[n.address('APPlayerIsStatus')]=lambda:int(n.cpu.reg_read(reg.UC_PPC_REG_4)==0x65)
        n.write(mailbox+96,index);n.write(mailbox+100,index);n.write(mailbox+104,item)
        before=n.read(mailbox+72)
        n.call('APHandleInbox__Fbb',1,1); assert n.read(mailbox+72)==before
        n.call('APResetLevelTraps');n.call('APHandleInbox__Fbb',1,0)
        assert n.read(mailbox+72)==before
        n.intercepts[n.address('APPlayerIsStatus')]=lambda:0
        n.intercepts[n.address('APForcedDamage')]=lambda:1
        n.call('APHandleInbox__Fbb',1,1);assert n.read(mailbox+72)==index; cases += 3
    # A live map sound handle need not have an open DVD stream yet. Retry the
    # switch next frame, without reading a null fileStream+0x28.
    for symbol in ('OSReport','Exception_Printf___Q24nw4r2dbFPCce','sprintf'):
        n.intercepts[n.address(symbol)]=lambda:0
    sound,stream=0x81400000,0x81402000
    n.byte('s_playing',1);n.write(n.address('s_handle'),sound)
    n.write(n.address('s_nextSong'),5)
    for pointer in (0,stream):
        n.write(sound+0x918,pointer)
        n.write(n.address('s_countdownToSwitch'),1)
        n.call('execute__8dKPMusicFv')
        assert n.read(n.address('s_countdownToSwitch'))==1
        assert n.read(n.address('s_nextSong'))==5;cases+=2
    print(json.dumps(dict(build_id=json.loads((ROOT/'data/game_build.json').read_text())['build_id'],
                          todo_cases_passed=cases, scope='emitted PAL2 with engine doubles; no full Dolphin playtest')))


if __name__ == '__main__': main()
