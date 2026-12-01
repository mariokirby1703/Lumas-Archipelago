import struct
from dataclasses import replace
from types import SimpleNamespace
import pytest
from ..checkpoints import BY_NATIVE_ID
from ..client import checkpoint_respawn as recovery
from ..client import capsule_capture
from ..client.memory import MemoryUnavailable
from .test_dead_weight import setup


def fixture(tmp_path,monkeypatch):
    runtime,m,b,_=setup(tmp_path,monkeypatch)
    checkpoint=BY_NATIVE_ID['stg240',566,0]
    stage,app,doc,module,name=0x90010000,0x90070000,0x90071000,0x90072000,0x90073000
    for address,value in {recovery.APPLICATION_GLOBAL:app,app+4:doc,doc+0x1c:module,
                          module+0x34:stage,stage:recovery.STAGE_VTABLE,stage+0x4c:name,stage+0xa4:2}.items():
        b.put(address,struct.pack('>I',value))
    b.put(name,b'stg240');b.put(stage+0x17c,struct.pack('>3f',*checkpoint['position'])+bytes(8))
    runtime.snapshot=replace(runtime.snapshot,actual_mission='stg240',
        evidence={'native_data':{'stage_objects':[{'context':stage}]}})
    runtime.guard.observe(runtime.snapshot)
    m.native_patch={'checkpoints':True,'checkpoint_check_lock':False}
    monkeypatch.setattr(m,'resolve_flags_ptr',lambda **kw:(app,0x90060000,0,0,0))
    runtime.slot_data['locations']={checkpoint['name']:checkpoint['code']}
    runtime.slot_data['options']['checkpoint_checks']=1
    runtime.slot_data['options']['checkpoint_check_lock']=0
    return runtime,m,b,checkpoint,stage


@pytest.mark.parametrize('scene',['gameplay','paused','dying','respawning'])
def test_activated_checkpoint_survives_a_missed_contact_event(tmp_path,monkeypatch,scene):
    runtime,m,b,cp,stage=fixture(tmp_path,monkeypatch)
    try:
        runtime.snapshot=replace(runtime.snapshot,scene=scene)
        before=len(b.writes)
        recovery.reconcile(runtime,m);recovery.reconcile(runtime,m)
        assert runtime.journal.data['pickup_checks']==[cp['code']]
        assert runtime.journal.data['checks']==[cp['code']]
        assert len(runtime.journal.data['pickup_events'])==1
        assert runtime.journal.data['pickup_events'][0]['provenance']=='native_checkpoint_respawn_anchor'
        assert len(b.writes)==before
    finally:runtime.journal.close()


@pytest.mark.parametrize('damage',['no_checkpoint','wrong_position','wrong_stage','wrong_mission','wrong_save','check_lock_unsupported'])
def test_recovery_requires_current_authenticated_activation(tmp_path,monkeypatch,damage):
    runtime,m,b,cp,stage=fixture(tmp_path,monkeypatch)
    try:
        if damage=='no_checkpoint':b.put(stage+0xa4,bytes(4))
        elif damage=='wrong_position':b.put(stage+0x17c,struct.pack('>3f',1,2,3))
        elif damage=='wrong_stage':b.put(0x90072034,struct.pack('>I',stage+4))
        elif damage=='wrong_mission':b.put(0x90073000,b'stg110')
        elif damage=='wrong_save':runtime.snapshot=replace(runtime.snapshot,save_identity='foreign')
        else:runtime.slot_data['options']['checkpoint_check_lock']=1
        try:recovery.reconcile(runtime,m)
        except MemoryUnavailable:pass
        assert not runtime.journal.data['pickup_checks']
    finally:runtime.journal.close()


def test_pausing_keeps_the_verified_capture_owner_armed(tmp_path,monkeypatch):
    runtime,m,b,_=setup(tmp_path,monkeypatch);base=0x80002d00
    monkeypatch.setattr(capsule_capture,'installed_data',lambda memory:base)
    monkeypatch.setattr(m,'resolve_flags_ptr',lambda **kw:(0x90050000,0x90060000,0,0,0))
    b.put(base,struct.pack('>II',0,capsule_capture.MAGIC)+bytes(capsule_capture.DATA_SIZE-8))
    try:
        capsule_capture.configure(m,runtime.snapshot,runtime.guard,runtime.journal)
        paused=replace(runtime.snapshot,scene='paused')
        before=len(b.writes)
        capsule_capture.configure(m,paused,runtime.guard,runtime.journal)
        assert m.read_u32(base+8)==0x90060000
        assert len(b.writes)==before
        wrong=replace(paused,save_identity='foreign')
        capsule_capture.configure(m,wrong,runtime.guard,runtime.journal)
        assert m.read_u32(base+8)==0
    finally:runtime.journal.close()
