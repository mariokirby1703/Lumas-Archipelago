import struct
import pytest
from ..client.area_map_refresh import payload
from ..world_progression import available_story_stages

@pytest.mark.parametrize('mode',[0,1])
def test_terminal_velocity_remains_sequential_in_both_modes(mode):
    assert available_story_stages(6,set(),mode)=={'stg710'}
    assert available_story_stages(6,{'stg710'},mode)=={'stg710','stg790'}
    assert available_story_stages(6,{'stg710','stg790'},mode)=={'stg710','stg790','stg720'}

@pytest.mark.parametrize('zone',range(7))
@pytest.mark.parametrize('changed',[False,True])
def test_native_paths_refresh_with_only_the_worlds_real_nodes(zone,changed):
    import faulthandler
    u=pytest.importorskip('unicorn');r=pytest.importorskip('unicorn.ppc_const')
    enabled=faulthandler.is_enabled()
    try:
        faulthandler.disable();cpu=u.Uc(u.UC_ARCH_PPC,u.UC_MODE_32|u.UC_MODE_BIG_ENDIAN)
        cpu.mem_map(0x80000000,0x1800000)
    finally:
        if enabled:faulthandler.enable()
    code,actor,stack=0x81600000,0x81000000,0x81700000
    words=payload(terminal_paths=True);cpu.mem_write(code,struct.pack('>'+str(len(words))+'I',*words))
    cache=code+(len(words)-9)*4
    def word(address,value):cpu.mem_write(address,struct.pack('>I',value))
    word(actor,0x807773f8);word(actor+0xa8,zone);word(actor+0x694,0x81010000)
    word(cache,actor)
    count=3 if zone==6 else 7
    for i in range(count):
        word(actor+0x1f8+i*0x9c,2 if i==1 and changed else 1)
        word(cache+4+i*4,1)
    calls=[]
    for address in (0x802693ac,0x80269f90):cpu.mem_write(address,bytes.fromhex('4e800020'))
    def observe(machine,address,size,data):
        if address in (0x802693ac,0x80269f90):
            assert machine.reg_read(r.UC_PPC_REG_3)==actor
            calls.append(address)
    cpu.hook_add(u.UC_HOOK_CODE,observe)
    cpu.reg_write(r.UC_PPC_REG_1,stack);cpu.reg_write(r.UC_PPC_REG_3,actor)
    cpu.emu_start(code,code+(len(words)-1)*4,count=4000)
    assert cpu.reg_read(r.UC_PPC_REG_PC)==code+(len(words)-1)*4
    assert calls==([0x802693ac,0x80269f90] if changed else [])
    if changed:
        assert struct.unpack('>I',cpu.mem_read(cache+8,4))[0]==2
        assert bytes(cpu.mem_read(actor+0x690,1))==b'\1'
    assert cpu.reg_read(r.UC_PPC_REG_1)==stack

@pytest.mark.parametrize('checkpoint,lock',[(False,False),(True,False),(True,True)])
@pytest.mark.parametrize('fps,luma',[(False,False),(False,True),(True,False),(True,True)])
def test_terminal_refresh_build_profiles_fit_and_keep_previous_iso_support(checkpoint,lock,fps,luma):
    from ..client.native_dol import plan,plan_for_digest,ARENA,SIGNATURE
    options=dict(checkpoints=checkpoint,checkpoint_check_lock=lock,include_sixty_fps=fps,
                 include_luma_colors=luma,ring_pickup_latch=True,early_ring_restore=True)
    current=plan(**options,terminal_map_refresh=True)
    assert ARENA+len(current[1])<=SIGNATURE-4
    assert plan_for_digest(current[2].hex())==current
    previous=plan(**options)
    assert current[2]!=previous[2]
    assert plan_for_digest(previous[2].hex())==previous
