import struct
import pytest
from ..client.native_dol import Dol, plan, plan_for_digest, patch_dol, ARENA, SIGNATURE
from ..client.ring_pickup_latch import HOOK, ORIGINAL


@pytest.mark.parametrize('checkpoint,lock',[(False,False),(True,False),(True,True)])
@pytest.mark.parametrize('fps,luma',[(False,False),(False,True),(True,False),(True,True)])
@pytest.mark.parametrize('early',[False,True])
def test_native_latch_validates_original_bytes_and_fits_existing_arena(pal_dol_bytes,checkpoint,lock,fps,luma,early):
    patches,payload,digest,hooks=plan(checkpoints=checkpoint,checkpoint_check_lock=lock,
        include_sixty_fps=fps,include_luma_colors=luma,ring_pickup_latch=True,early_ring_restore=early)
    image=Dol(pal_dol_bytes)
    assert ARENA+len(payload)<=SIGNATURE-4
    for address,old,new in patches:
        if old is not None:assert image.read(address,len(old))==old
    assert image.read(HOOK,4)==struct.pack('>I',ORIGINAL)
    assert plan_for_digest(digest.hex())[2]==digest
    from ..client.oneup_hook import HOOK as UP,payload as oneup
    original=plan(checkpoints=checkpoint,checkpoint_check_lock=lock,include_sixty_fps=fps,include_luma_colors=luma)
    location=next(row for row in hooks if row['hook']==UP)['target']-ARENA
    assert payload[location:location+4]==original[1][location:location+4]
    offset=oneup()[1]
    assert payload[location+offset:location+offset+24]==original[1][location+offset:location+offset+24]


def cpu_image(pal_dol_bytes):
    import faulthandler
    u=pytest.importorskip('unicorn');r=pytest.importorskip('unicorn.ppc_const')
    active=faulthandler.is_enabled()
    try:
        faulthandler.disable();cpu=u.Uc(u.UC_ARCH_PPC,u.UC_MODE_32|u.UC_MODE_BIG_ENDIAN)
        cpu.mem_map(0x80000000,0x1800000)
    finally:
        if active:faulthandler.enable()
    patched,receipt=patch_dol(pal_dol_bytes,'RingPickupTest',options={})
    image=Dol(patched)
    for _,_,address,size in image.sections:cpu.mem_write(address,image.read(address,size))
    control=ARENA+receipt['native_payload_bytes']-128-12
    def stop(cpu,address,size,data):
        if address in (0x8001d41c,0x80001000):cpu.emu_stop()
    cpu.hook_add(u.UC_HOOK_CODE,stop)
    return cpu,r,control


@pytest.mark.parametrize('ownership',['match','wrong_actor','wrong_serial','unarmed','wrong_mission'])
def test_restore_runs_on_first_native_frame_without_player_or_hud(pal_dol_bytes,ownership):
    from ..client.native_events import program, FRAME_FENCE
    cpu,r,ring_control=cpu_image(pal_dol_bytes)
    control=ring_control+12
    stage,actor,name,stack,code=0x81000000,0x81010000,0x81020000,0x81700000,0x81600000
    words=program('frame',control,ring_restore=ring_control,early_ring_restore=True)
    cpu.reg_write(r.UC_PPC_REG_MSR,0x2000)
    cpu.mem_write(code,struct.pack('>'+str(len(words))+'I',*words))
    def word(address,value):cpu.mem_write(address,struct.pack('>I',value))
    # ENABLE and PLAYER remain zero: neither HUD initialization nor a live
    # Sonic input owner is needed to restore an authenticated stage bitmap.
    for saved in range(32):
        word(stage+0x114,actor);word(actor+0x38,123)
        word(stage+0x4c,name);cpu.mem_write(name,b'stg130\0' if ownership=='wrong_mission' else b'stg110\0')
        word(ring_control,0 if ownership=='unarmed' else 123)
        word(ring_control+4,actor+4 if ownership=='wrong_actor' else actor)
        word(ring_control+8,0x31313000|saved)
        if ownership=='wrong_serial':word(actor+0x38,124)
        cpu.mem_write(actor+0x91,b'\x02')
        cpu.reg_write(r.UC_PPC_REG_1,stack);cpu.reg_write(r.UC_PPC_REG_29,stage)
        cpu.reg_write(r.UC_PPC_REG_4,stage)
        cpu.emu_start(code,code+(len(words)-1)*4,count=1000)
        expected=(saved|2) if ownership=='match' else 2
        assert bytes(cpu.mem_read(actor+0x91,1))==bytes([expected])
        retained=(saved|2) if ownership=='match' else saved
        assert bytes(cpu.mem_read(ring_control+8,4))==struct.pack('>I',0x31313000|retained)
        assert struct.unpack('>I',cpu.mem_read(control+FRAME_FENCE,4))[0]==saved+1


@pytest.mark.parametrize('ring',range(5))
@pytest.mark.parametrize('ownership',['match','wrong_actor','wrong_serial','unarmed','wrong_mission'])
def test_actual_native_pickup_is_retained_before_death(pal_dol_bytes,ring,ownership):
    cpu,r,control=cpu_image(pal_dol_bytes)
    stage,actor,message,stack=0x81000000,0x81010000,0x81020000,0x81700000
    def word(address,value):cpu.mem_write(address,struct.pack('>I',value))
    for existing in range(32):
        word(stage+0x114,actor);word(actor+0x38,123)
        word(stage+0x4c,0x81050000);cpu.mem_write(0x81050000,b'stg130\0' if ownership=='wrong_mission' else b'stg110\0')
        cpu.mem_write(actor+0x91,bytes([0x80|existing]));word(message+0x14,ring)
        word(control,123 if ownership!='unarmed' else 0)
        word(control+4,actor if ownership!='wrong_actor' else actor+4)
        if ownership=='wrong_serial':word(actor+0x38,124)
        word(control+8,0x31313001)
        before=[0x1010+i for i in range(32)];before[1]=stack;before[4]=stage;before[29]=stage;before[30]=message
        for i,value in enumerate(before):cpu.reg_write(r.UC_PPC_REG_0+i,value)
        cpu.reg_write(r.UC_PPC_REG_LR,0x80001234);cpu.reg_write(r.UC_PPC_REG_CR,0x12345678)
        cpu.emu_start(0x8001d404,0,count=1000)
        assert cpu.reg_read(r.UC_PPC_REG_PC)==0x8001d41c
        assert bytes(cpu.mem_read(message+0x10,1))==b'\1'
        assert bytes(cpu.mem_read(actor+0x91,1))==bytes([0x80|existing|(1<<ring)])
        expected=0x31313001|((1<<ring) if ownership=='match' else 0)
        assert bytes(cpu.mem_read(control+8,4))==struct.pack('>I',expected)
        # Death can clear the live ring mask immediately; the committed bit survives.
        cpu.mem_write(actor+0x91,b'\0')
        assert bytes(cpu.mem_read(control+8,4))==struct.pack('>I',expected)
        for register in [1,2,*range(8,30),31]:
            assert cpu.reg_read(r.UC_PPC_REG_0+register)==before[register]
        assert cpu.reg_read(r.UC_PPC_REG_3)==actor
        assert cpu.reg_read(r.UC_PPC_REG_4)==ring
        assert cpu.reg_read(r.UC_PPC_REG_0)==1
        assert cpu.reg_read(r.UC_PPC_REG_CR)&0x0fffffff==0x02345678


def test_native_restoring_old_rings_never_publishes_new_pickups(pal_dol_bytes):
    cpu,r,control=cpu_image(pal_dol_bytes)
    actor,source,stack=0x81010000,0x81020000,0x81700000
    for mask in range(32):
        cpu.mem_write(actor+0x91,b'\x80');cpu.mem_write(source,bytes([mask]))
        cpu.mem_write(actor+0x38,struct.pack('>I',123))
        cpu.mem_write(control,struct.pack('>III',123,actor,0x31313000))
        cpu.reg_write(r.UC_PPC_REG_1,stack);cpu.reg_write(r.UC_PPC_REG_3,source)
        cpu.reg_write(r.UC_PPC_REG_4,actor);cpu.reg_write(r.UC_PPC_REG_LR,0x80001000)
        cpu.emu_start(0x800174a4,0,count=1000)
        assert bytes(cpu.mem_read(control+8,4))==struct.pack('>I',0x31313000)
        assert bytes(cpu.mem_read(actor+0x91,1))==bytes([0x80|mask])

@pytest.mark.parametrize('checkpoint',[False,True])
@pytest.mark.parametrize('disc',['SNCP8P','SNCE8P'])
def test_handshake_checks_new_code_and_preserves_oneup_mailbox(pal_dol_bytes,checkpoint,disc):
    from ..client.native_dol import handshake
    from ..client.memory import SonicMemory,MemoryUnavailable
    from ..client.oneup_hook import HOOK as UP,payload as oneup
    options={'checkpoint_checks':int(checkpoint)}
    patched,receipt=patch_dol(pal_dol_bytes,'RingHandshake',options=options)
    image=Dol(patched)
    class Backend:
        def read_bytes(self,address,size):
            if address==0x80000000:return (disc.encode()+bytes(2))[:size]
            if address==0x80000007:return bytes(1)
            try:return image.read(address,size)
            except ValueError:
                result=bytearray(size)
                for _,_,base,length in image.sections:
                    start,end=max(address,base),min(address+size,base+length)
                    if start<end:result[start-address:end-address]=image.read(start,end-start)
                return bytes(result)
    memory=SonicMemory(Backend());memory.required_native_seed='RingHandshake'
    from ..client.native_dol import PAL_DOL_SHA256
    assert memory.verify_revision()==PAL_DOL_SHA256
    native=memory.native_patch
    assert native['ring_pickup_latch'] and native['oneup_capture']
    assert native['checkpoints']==checkpoint
    row=next(row for row in receipt['hooks'] if row['hook']==UP)
    code=row['target']+4
    before=image.read(code,4);image.replace(code,before,bytes(4))
    with pytest.raises(MemoryUnavailable,match='Red Ring pickup entry modified'):handshake(memory)
