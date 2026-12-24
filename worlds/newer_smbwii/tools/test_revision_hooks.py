"""Native regressions for save recovery, reachable markers and trap lifecycle."""
import json
import struct
from test_native_hooks import Native, ROOT
from unicorn import ppc_const as reg


def main():
    n = Native();cases = 0
    for prefix, opcode in (('_savefpr_',54),('_restfpr_',50)):
        for register in range(14,32):
            n.write(n.address(prefix+str(register)),(opcode<<26)|(register<<21)|(11<<16)|((-8*(32-register))&65535))
        n.write(n.address(prefix+'31')+4,0x4e800020)
    # A shuffled airship may finish on a slot with no native exit in the
    # hard-coded direction. Reject null/locked paths before touching the HUD,
    # player or movement state; use the emitted startMovementTo routine.
    movement = 'startMovementTo__16dWMPathManager_cFP9dKPPath_s'
    manager, closed_path = 0x81500000, 0x81501000
    n.cpu.mem_write(manager, b'\x55' * 1024)
    n.cpu.mem_write(closed_path, b'\0' * 64)
    before = bytes(n.cpu.mem_read(manager, 1024))
    n.call(movement, manager, 0)
    assert bytes(n.cpu.mem_read(manager, 1024)) == before
    n.call(movement, manager, closed_path)
    assert bytes(n.cpu.mem_read(manager, 1024)) == before
    cases += 2
    actor,save,timer=0x81300000,0x81310000,0x81320000
    events,state=n.address('events'),n.address('apTraps')
    n.intercepts[n.address('GetSpecificPlayerActor')]=lambda:actor
    n.intercepts[n.address('GetBlock__8SaveFileFi')]=lambda:save
    n.intercepts[n.address('APPlayerInDemo')]=lambda:0
    n.write(n.address('GameTimer'),timer)
    saves=[]
    n.intercepts[n.address('APRequestNativeSave__Fv')]=lambda:saves.append(True)
    assert n.call('APSkipSavePrompt')==1 and len(saves)==1
    n.byte('gameplay',0)
    assert n.call('APSkipSavePrompt')==0 and len(saves)==1
    n.byte('gameplay',1);cases+=2
    flags={}
    def key():return tuple(n.cpu.reg_read(getattr(reg,f'UC_PPC_REG_{r}')) for r in(4,5))
    n.intercepts[n.address('GetLevelCondition__9SaveBlockFii')]=lambda:flags.get(key(),0)
    def set_condition():flags[key()]=flags.get(key(),0)|n.cpu.reg_read(reg.UC_PPC_REG_6)
    n.intercepts[n.address('SetLevelCondition__9SaveBlockFiii')]=set_condition
    # Simulate the native rollback after Game Over. Only previously observed
    # facts are restored; unrelated course clears are not fabricated.
    n.write(events+16,1|8)  # course 1-1: first coin and normal clear
    before=len(saves);n.call('APRestoreLevelFacts',save)
    assert flags[(0,0)]==0x11 and len(flags)==1 and len(saves)==before+1
    n.call('APRestoreLevelFacts',save)
    assert len(saves)==before+1
    cases+=3

    # Time spent on maps and ordinary deaths preserves timed effects. Fast
    # Timer only ends on native Time Up; all effects end on an actual clear.
    n.write(state+4,3600);n.write(state+8,1800);n.write(state+12,10800)
    n.write(events+4140,900);n.cpu.mem_write(state+24,b'\x01')
    n.call('APLeaveLevelTraps')
    assert [n.read(state+off) for off in(4,8,12)]==[3600,1800,10800]
    assert n.read(events+4140)==900
    n.write(timer+4,500*4096);n.call('APTrapOnDeath')
    assert bytes(n.cpu.mem_read(state+24,1))==b'\x01'
    n.write(timer+4,0);n.call('APTrapOnDeath')
    assert bytes(n.cpu.mem_read(state+24,1))==b'\0'
    assert n.read(state+4)==3600 and n.read(events+4140)==900
    n.call('APRememberLevelOrigin__Fii',0,0);n.call('APCourseReturned',0)
    assert n.read(state+4)==3600
    n.call('APCourseReturned',1)  # subsequent hub transition is not a new clear
    assert n.read(state+4)==3600
    n.call('APRememberLevelOrigin__Fii',0,0);n.call('APCourseReturned',1)
    assert all(n.read(state+off)==0 for off in(4,8,12)) and n.read(events+4140)==0
    cases+=6

    # A disconnected island may have available internal paths. Its level
    # markers must remain locked until a connecting path is actually open.
    layer,pointers=0x81400000,0x81401000
    nodes=[0x81402000+i*64 for i in range(4)]
    paths=[0x81403000+i*32 for i in range(3)]
    n.cpu.mem_write(layer,struct.pack('>4I',2,0,4,pointers))
    for i,node in enumerate(nodes):
        n.write(pointers+i*4,node);n.cpu.mem_write(node,b'\0'*64)
        n.cpu.mem_write(node+31,b'\x02')
    for i,path in enumerate(paths):
        n.write(path,nodes[i]);n.write(path+4,nodes[i+1])
        n.cpu.mem_write(path+16,bytes([0 if i==1 else 3]))
        n.write(nodes[i]+8,path);n.write(nodes[i+1]+4,path)
    n.call('APInvalidateMapReachability')
    assert [n.call('APReachableNode',layer,node,0) for node in nodes]==[1,1,0,0]
    n.cpu.mem_write(paths[1]+16,b'\x03');n.call('APInvalidateMapReachability')
    assert [n.call('APReachableNode',layer,node,0) for node in nodes]==[1,1,1,1]
    n.cpu.mem_write(paths[1]+16,b'\0');n.call('APInvalidateMapReachability')
    assert [n.call('APReachableNode',layer,node,3) for node in nodes]==[0,0,1,1]
    cases+=12

    # Bamboo/poles and pipe cannons gate the native entry routine, before it
    # captures Mario or switches to an entrance/demo state.
    for hook,bit in(('BambooClimb',16),('PipeCannon',33)):
        n.mask(0)
        assert n.call('APHook'+hook,actor,0,0)==0
        n.mask(1<<bit)
        n.call('APHook'+hook,actor,0,0,stops=(n.address('APHook'+hook+'Continue'),))
        assert n.stopped==n.address('APHook'+hook+'Continue')
        cases+=2

    # Native camera input changes only the scrolling axis. Render/view matrices
    # remain wholly owned by the native bounds/background/culling pipeline.
    view=0x81410000
    n.write(n.address('instance__19ClassWithCameraInfo'),view)
    n.cpu.mem_write(view+0x38,struct.pack('>6f',250,-168,400,224,450,-280))
    n.cpu.mem_write(state+40,struct.pack('>2f',500,-300))
    n.cpu.mem_write(state+26,b'\x01');n.write(state+12,300)
    bg=0x81000000;source=0x81430000;target=source+16
    n.write(state+36,bg);n.write(state+28,0);n.write(state+32,0);n.write(state+48,0)
    n.cpu.mem_write(bg+0x900C6,b'\0');n.cpu.mem_write(bg+0x900E2,b'\0')
    n.cpu.mem_write(source,struct.pack('>3f',470,-220,4))
    assert n.call('APTrapScrollTarget',bg,source,target)==1
    assert struct.unpack('>3f',bytes(n.cpu.mem_read(target,12)))==(520.,-220.,4.)
    assert struct.unpack('>2f',bytes(n.cpu.mem_read(view+0x48,8)))==(450.,-280.)
    received=[]
    def native_scroll():
        received.append((n.cpu.reg_read(reg.UC_PPC_REG_3),
                         struct.unpack('>3f',bytes(n.cpu.mem_read(n.cpu.reg_read(reg.UC_PPC_REG_4),12))),
                         n.cpu.reg_read(reg.UC_PPC_REG_5)))
    n.intercepts[n.address('APTrapScrollOriginal')]=native_scroll
    n.call('APHookTrapScroll',bg,source,2)
    assert received==[(bg,(520.,-220.,4.),2)]
    del n.intercepts[n.address('APTrapScrollOriginal')]
    n.write(state+48,1);n.cpu.mem_write(state+60,b'\0')
    assert n.call('APTrapScrollTarget',bg,source,target)==1
    assert struct.unpack('>3f',bytes(n.cpu.mem_read(target,12)))==(470.,-240.,4.)
    n.cpu.mem_write(bg+0x900C6,b'\x01')
    assert n.call('APTrapScrollTarget',bg,source,target)==0
    assert bytes(n.cpu.mem_read(state+26,1))==b'\0'
    n.call('APHookTrapScroll',bg,source,2,stops=(n.address('APNativeScrollContinue'),))
    assert n.stopped==n.address('APNativeScrollContinue')
    n.cpu.mem_write(bg+0x900C6,b'\0')
    cases+=2
    for squared,alpha in ((0,0),(1600,0),(1568,0),(6400,255),(10000,255)):
        assert n.call('APDarknessAlphaSquared',squared,40)==alpha
        cases+=1
    print(json.dumps(dict(build_id=json.loads((ROOT/'data/game_build.json').read_text())['build_id'],
                          revision_cases_passed=cases,scope='emitted PAL2 code with engine doubles; not a Dolphin playtest')))


if __name__=='__main__':main()
