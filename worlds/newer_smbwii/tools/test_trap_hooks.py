"""Exercise emitted PAL2 trap code with engine doubles; no playable seed output."""
import json
import struct
import math
from test_native_hooks import Native, ROOT, STACK
from unicorn import ppc_const as reg


def main():
    n = Native()
    # Explicit CodeWarrior ABI helpers; synthesize their standard ISA operations
    # instead of reading any proprietary executable into this test.
    for prefix, opcode in (('_savefpr_', 54), ('_restfpr_', 50)):
        for register in range(14, 32):
            address = n.address(prefix + str(register))
            instruction = (opcode << 26) | (register << 21) | (11 << 16) | ((-8 * (32 - register)) & 0xFFFF)
            n.write(address, instruction)
        n.write(n.address(prefix + '31') + 4, 0x4E800020)
    cases = 0
    actor, save, timer = 0x81300000, 0x81310000, 0x81320000
    mailbox, state = n.address('gAPMailbox'), n.address('apTraps')
    n.write(n.address('Player_ID'), 0)
    n.write(n.address('GameTimer'), timer)
    n.write(timer + 4, 500 * 4096)
    n.intercepts[n.address('GetBlock__8SaveFileFi')] = lambda: save
    n.intercepts[n.address('GetSpecificPlayerActor')] = lambda: actor
    n.intercepts[n.address('APPlayerInDemo')] = lambda: 0
    n.intercepts[n.address('APPlayerIsStatus')] = lambda: 0
    # APTrapState: six u32s, three bools, then aligned camera ownership fields.
    FAST, SAMPLE, OWNED = 24, 25, 26
    def byte(address):
        return bytes(n.cpu.mem_read(address, 1))[0]
    def floats(address, *values):
        n.cpu.mem_write(address, struct.pack('>' + 'f' * len(values), *values))
    def f(address):
        return struct.unpack('>f', bytes(n.cpu.mem_read(address, 4)))[0]
    def form(power):
        n.write(actor + 0x1090, power)
        n.write(actor + 0x14E0, power)
        n.write(actor + 0x1074, 0)
        n.write(actor + 0x1078, 0)
    def receipt(index, item, course=True):
        n.write(mailbox + 96, index)
        n.write(mailbox + 100, index)
        n.write(mailbox + 104, item)
        n.call('APHandleInbox__Fbb', 1, int(course))
    def applied():
        return n.read(mailbox + 72)
    form(0)

    # Every new consumable waits on the map, accepts once in playable gameplay,
    # and preserves the current form. Busy/dead/paused players retain the receipt.
    damage_calls = []
    def damage():
        damage_calls.append(tuple(n.cpu.reg_read(getattr(reg, f'UC_PPC_REG_{r}')) for r in (3, 4, 5)))
        return 1
    n.intercepts[n.address('APForcedDamage')] = damage
    items = (0x4E530006, *range(0x4E530013, 0x4E530018))
    index = 0
    for item in items:
        for power in range(8):
            form(power)
            index += 1
            before = applied()
            receipt(index, item, False)
            assert applied() == before
            n.intercepts[n.address('APPlayerInDemo')] = lambda: 1
            receipt(index, item)
            assert applied() == before
            n.intercepts[n.address('APPlayerInDemo')] = lambda: 0
            n.write(actor + 0x14E0, 99)
            receipt(index, item)
            assert applied() == before
            n.write(actor + 0x14E0, power)
            n.cpu.mem_write(timer + 12, b'\x01')
            receipt(index, item)
            assert applied() == before
            n.cpu.mem_write(timer + 12, b'\0')
            receipt(index, item)
            assert applied() == index
            assert n.read(actor + 0x1090) == power
            snapshot = bytes(n.cpu.mem_read(state, 52))
            count = len(damage_calls)
            receipt(index, item)
            assert bytes(n.cpu.mem_read(state, 52)) == snapshot
            assert len(damage_calls) == count
            if item == 0x4E530013:
                assert damage_calls[-1] == (actor, 0, 16)
            cases += 6
    index += 1
    n.intercepts[n.address('APForcedDamage')] = lambda: 0
    receipt(index, 0x4E530013)
    assert applied() == index - 1
    n.intercepts[n.address('APForcedDamage')] = damage
    receipt(index, 0x4E530013)
    assert applied() == index
    cases += 2

    # Extra Hit works as Small/Mini Mario too. It leaves form unchanged, applies
    # native 127-frame damage immunity, and bypasses exactly one native hit.
    for power in range(8):
        for kind in (0, 1, 2, 8, 15):
            form(power)
            n.write(state, 2)
            assert n.call('APHookExtraHit', actor, 0, kind) == 1
            assert n.read(state) == 1 and n.read(actor + 0x1074) == 127
            assert n.read(actor + 0x1090) == power and n.read(actor + 0x14E0) == power
            assert n.cpu.reg_read(reg.UC_PPC_REG_1) == STACK
            cases += 4
    for kind in (3, 4, 5, 6, 7, 9, 10, 11, 12, 13, 14, 16, 17, 18):
        form(2); n.write(state, 2)
        n.call('APHookExtraHit', actor, 0, kind, stops=(n.address('APHitContinue'),))
        assert n.stopped == n.address('APHitContinue')
        assert n.read(state) == 2 and n.read(actor + 0x1074) == 0
        assert n.cpu.reg_read(reg.UC_PPC_REG_1) == STACK - 32
        assert [n.cpu.reg_read(getattr(reg, f'UC_PPC_REG_{r}')) for r in (3, 4, 5)] == [actor, 0, kind]
        cases += 3
    for cooldown in (0x1074, 0x1078):
        form(2); n.write(actor + cooldown, 10); n.write(state, 2)
        assert not n.call('APInterceptHit', actor, 0, 0)
        assert n.read(state) == 2
        cases += 1
    form(2); n.write(state, 0)
    assert not n.call('APInterceptHit', actor, 0, 0)
    cases += 1

    # Quadruple only native fractional countdown, preserving pause, scripted clock
    # changes and hurry/death processing in the original timer routine.
    n.call('APResetLevelTraps')
    n.cpu.mem_write(state + FAST, b'\x01')
    n.write(timer + 4, 100000)
    n.call('APFastTimerTick')
    assert n.read(timer + 4) == 100000
    for _ in range(120):
        previous = n.read(timer + 4)
        n.write(timer + 4, previous - 64)
        n.call('APFastTimerTick')
        assert n.read(timer + 4) == previous - 256
        cases += 1
    n.cpu.mem_write(timer + 12, b'\x01')
    before = n.read(timer + 4)
    n.call('APFastTimerTick')
    assert n.read(timer + 4) == before and not byte(state + SAMPLE)
    n.cpu.mem_write(timer + 12, b'\0')
    n.write(timer + 4, 100 * 4096)
    n.call('APFastTimerTick')
    assert n.read(timer + 4) == 100 * 4096
    n.write(timer + 4, 300 * 4096)
    n.call('APFastTimerTick')
    assert n.read(timer + 4) == 300 * 4096
    n.write(timer + 4, 80); n.write(state + 20, 144)
    n.call('APFastTimerTick')
    assert n.read(timer + 4) == 1
    n.write(state + 20, 48)
    n.write(timer + 4, 8)
    n.call('APFastTimerTick')
    assert n.read(timer + 4) == 1  # native update must still emit its Time Up event
    n.write(timer + 4, 0)
    n.call('APFastTimerTick')
    assert n.read(timer + 4) == 0
    cases += 6

    # Duration countdown is paused on pause/demo and reset on exit; repeated
    # receipts refresh durations, never multiply the timer rate/scroll speed.
    n.call('APResetLevelTraps')
    n.write(state + 4, 3600); n.write(state + 8, 1800)
    shakes = []
    n.write(n.address('StageScreen'), 0x81400000)
    n.intercepts[n.address('ShakeScreen')] = lambda: shakes.append(tuple(
        n.cpu.reg_read(getattr(reg, f'UC_PPC_REG_{r}')) for r in range(3, 8)))
    n.cpu.mem_write(timer + 12, b'\x01')
    n.call('APTickLevelTraps', actor)
    assert (n.read(state + 4), n.read(state + 8)) == (3600, 1800) and not shakes
    n.cpu.mem_write(timer + 12, b'\0')
    for tick in range(1800):
        n.call('APTickLevelTraps', actor)
    assert n.read(state + 4) == 1800 and n.read(state + 8) == 0
    assert len(shakes) == 60 and all(call[1:] == (0, 1, 0, 0) for call in shakes)
    for tick in range(1800):
        n.call('APTickLevelTraps', actor)
    assert n.read(state + 4) == 0
    for radius in (0, 1, 32, 64):
        for distance in (0, radius, radius + 1, 2 * radius, 10000):
            value = n.call('APDarknessAlpha', distance, radius)
            assert 0 <= value <= 255
            if radius and distance <= radius: assert value == 0
            if radius and distance >= 2 * radius: assert value == 255
            cases += 1
    cases += 4

    # Native course/camera doubles: do not generate or replace any seed patch.
    camera, course, zone, bg = 0x81400000, 0x81410000, 0x81411000, 0x81000000
    n.write(n.address('instance__19ClassWithCameraInfo'), camera)
    n.write(n.address('instance__13dCourseFull_c'), course)
    n.write(course + 44, zone)
    n.write(course + 156, 1)  # zoneCount after the course block/size tables
    n.write(n.address('BG_GM_ptr'), bg)
    n.cpu.mem_write(0x81010000 + 0x120E, b'\0\0')
    n.cpu.mem_write(bg + 0x900C6, b'\0')
    n.cpu.mem_write(bg + 0x900E2, b'\0')
    def setup_zone(width, height, x, y):
        n.call('APResetLevelTraps')
        n.cpu.mem_write(zone, struct.pack('>4h', 0, 0, width, height))
        floats(camera + 0x38, x - 200, y + 112, 400, 224, x, y)
        floats(actor + 0xAC, x, y, 0)
        n.write(state + 12, 10800)
    for width, height, x, y, axis in ((4000, 512, 500, -256, 0), (512, 2400, 256, -500, 1)):
        setup_zone(width, height, x, y)
        n.call('APTickLevelTraps', actor)
        assert byte(n.address('CameraLockEnabled')) == 0 and byte(state + OWNED)
        assert n.call('APTrapScrollAxis', width, height) == axis
        assert f(n.address('CameraLockPosition') + axis * 4) == (x if axis == 0 else y) + (1.0 if axis == 0 else 0.5)
        assert n.read(state + 12) == 10799
        before = len(damage_calls)
        if axis == 0: floats(actor + 0xAC, x - 400, y, 0)
        else: floats(actor + 0xAC, x, y - 300, 0)
        n.call('APTickLevelTraps', actor)
        assert len(damage_calls) == before + 1 and damage_calls[-1] == (actor, 0, 11)
        # Camera bounds clamp instead of scrolling past the end of the zone.
        floats(actor + 0xAC, x, y, 0)
        floats(state + (40 if axis == 0 else 44), 99999)
        n.call('APTickLevelTraps', actor)
        limit = width - 200 if axis == 0 else -112
        assert f(n.address('CameraLockPosition') + axis * 4) == limit
        n.write(state + 12, 1)
        n.call('APTickLevelTraps', actor)
        assert n.read(state + 12) == 0 and not byte(n.address('CameraLockEnabled'))
        cases += 7
    # The native centre injector runs after smoothing, without advancing time.
    setup_zone(4000,512,500,-256)
    n.call('APTickLevelTraps',actor)
    for _ in range(8):
        floats(bg+0x8FE84,123,0,456,789)
        assert n.call('APApplyTrapCamera')==1
        assert f(bg+0x8FE88)==501 and f(bg+0x8FE84)==123 and f(bg+0x8FE8C)==456 and f(bg+0x8FE90)==789
    n.intercepts[n.address('APPlayerInDemo')]=lambda:1
    frames=n.read(state+12);x=f(state+40)
    n.call('APTickLevelTraps',actor)
    assert byte(state+OWNED) and n.read(state+12)==frames and f(state+40)==x
    assert n.call('APApplyTrapCamera')==1
    n.intercepts[n.address('APPlayerInDemo')]=lambda:0
    # Bowser's Keep's downward zone yields and retains the remaining duration.
    n.cpu.mem_write(n.address('APStartInfo')+12,bytes((7,23)))
    n.cpu.mem_write(0x81010000+0x120F,b'\x01');n.cpu.mem_write(zone+12,b'\x01')
    n.call('APTickLevelTraps',actor)
    assert not byte(state+OWNED) and n.read(state+12)==frames
    n.cpu.mem_write(n.address('APStartInfo')+12,b'\0\0')
    n.cpu.mem_write(0x81010000+0x120F,b'\0');n.cpu.mem_write(zone+12,b'\0')
    cases+=13
    # Native autoscrollers, external locks, tiny rooms and zone transitions.
    setup_zone(4000,512,500,-256)
    n.call('APTickLevelTraps',actor);first=f(state+40)
    floats(camera+0x4C,-196)
    n.call('APTickLevelTraps',actor);second=f(state+40)
    assert second-first==1.0 and f(state+44)==-196
    for _ in range(120):
        before=f(state+40);n.call('APTickLevelTraps',actor)
        assert f(state+40)-before==1.0
        cases+=1
    n.call('APTrapOnDeath')
    assert n.read(state+52)==0 and n.read(state+12)>0
    floats(camera+0x48,500,-196)
    n.call('APTickLevelTraps',actor)
    assert f(state+40)==501.0
    cases+=3
    setup_zone(4000, 512, 500, -256)
    n.cpu.mem_write(n.address('CameraLockEnabled'), b'\x01')
    n.call('APTickLevelTraps', actor)
    assert not byte(state + OWNED) and byte(n.address('CameraLockEnabled')) == 1
    n.cpu.mem_write(n.address('CameraLockEnabled'), b'\0')
    for off in (0x900C6, 0x900E2):
        n.cpu.mem_write(bg + off, b'\x01')
        remaining=n.read(state+12)
        n.call('APTickLevelTraps', actor)
        assert not byte(state + OWNED) and not byte(n.address('CameraLockEnabled'))
        assert n.read(state+12)==remaining
        n.call('APLeaveLevelTraps')
        n.write(state + 12, 10800)
        n.cpu.mem_write(bg + off, b'\0')
        cases += 1
    setup_zone(320, 224, 160, -112)
    n.call('APTickLevelTraps', actor)
    assert not byte(state + OWNED)
    # The ordinary calcScroll runs after the earlier BG smoothing hook. Apply
    # the fixed target again on its return so vertical tracking cannot jitter
    # back to the real player's height on alternating update paths.
    for width,height,x,y,axis in ((4000,512,500,-256,0),(512,2400,256,-500,1)):
        setup_zone(width,height,x,y);n.call('APTickLevelTraps',actor)
        wanted=f(state+40+axis*4)
        def native_scroll():
            floats(bg+0x8FE88+axis*4,wanted-37.0)
            return 0
        n.intercepts[n.address('APTrapScrollOriginal')]=native_scroll
        for _ in range(4):
            n.call('APHookTrapScroll',bg,actor+0xAC,0)
            assert f(bg+0x8FE88+axis*4)==wanted;cases+=1
        del n.intercepts[n.address('APTrapScrollOriginal')]
    setup_zone(4000, 512, 500, -256)
    n.call('APTickLevelTraps', actor)
    n.cpu.mem_write(0x81010000 + 0x120F, b'\x01')
    n.cpu.mem_write(zone + 12, b'\x01')
    floats(camera + 0x48, 900, -256)
    floats(actor + 0xAC, 900, -256, 0)
    n.call('APTickLevelTraps', actor)
    assert f(n.address('CameraLockPosition')) == 901.0
    assert n.read(state + 32) == 1
    n.intercepts[n.address('APPlayerInDemo')] = lambda: 1
    duration = n.read(state + 12)
    n.call('APTickLevelTraps', actor)
    assert not byte(n.address('CameraLockEnabled')) and n.read(state + 12) == duration
    n.intercepts[n.address('APPlayerInDemo')] = lambda: 0
    n.write(state, 3)
    n.write(state + 4, 3600); n.write(state + 8, 1800)
    n.cpu.mem_write(state + FAST, b'\x01')
    n.call('APResetLevelTraps')
    assert n.read(state) == 3
    assert all(n.read(state + off) == 0 for off in (4, 8, 12, 16, 20))
    assert not byte(state + FAST) and not byte(state + OWNED) and not byte(n.address('CameraLockEnabled'))
    cases += 6
    # Execute the renderer too. GX and camera calls are doubles and the FIFO is
    # just mapped memory; this checks emitted mesh submission, not its appearance.
    n.cpu.mem_map(0xCC008000, 0x1000)
    for name, address in n.symbols.items():
        if name.startswith('GX') and address < 0x80300000:
            n.intercepts[address] = lambda: None
    n.intercepts[n.address('GetCurrentCameraID__Fv')] = lambda: 0
    n.intercepts[n.address('GetCameraByID__Fi')] = lambda: 0x81420000
    n.intercepts[n.address('__ct__Q34nw4r3g3d6CameraFPQ34nw4r3g3d10CameraData')] = lambda: None
    camera_matrix = next(name for name in n.symbols if name.startswith('GetCameraMtx__'))
    n.intercepts[n.address(camera_matrix)] = lambda: None
    def trig(function):
        value=struct.unpack('>d',struct.pack('>Q',n.cpu.reg_read(reg.UC_PPC_REG_FPR1)))[0]
        n.cpu.reg_write(reg.UC_PPC_REG_FPR1,struct.unpack('>Q',struct.pack('>d',function(value)))[0])
    n.intercepts[n.address('sin')] = lambda: trig(math.sin)
    n.intercepts[n.address('cos')] = lambda: trig(math.cos)
    submissions = []
    n.intercepts[n.address('GXBegin')] = lambda: submissions.append(tuple(
        n.cpu.reg_read(getattr(reg, f'UC_PPC_REG_{r}')) for r in (3, 4, 5)))
    n.write(state + 4, 3600)
    n.call('drawXlu__18APDarknessRendererFv', n.address('apDarknessRenderer'))
    assert len(submissions) == 13 * 96 and all(args[2] == 4 for args in submissions)
    n.intercepts[n.address('APPlayerInDemo')] = lambda: 1
    n.call('drawXlu__18APDarknessRendererFv', n.address('apDarknessRenderer'))
    assert len(submissions) == 13 * 96
    n.intercepts[n.address('APPlayerInDemo')] = lambda: 0
    n.write(state + 4, 0)
    n.call('drawXlu__18APDarknessRendererFv', n.address('apDarknessRenderer'))
    assert len(submissions) == 13 * 96
    cases += 3
    print(json.dumps(dict(build_id=json.loads((ROOT/'data/game_build.json').read_text())['build_id'],
                          trap_cases_passed=cases, active_duration_ticks=3600,
                          scope='emitted PAL2 code with engine doubles; rendering and Dolphin playtest not established')))


if __name__ == '__main__':
    main()
