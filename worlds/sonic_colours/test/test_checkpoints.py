import csv
import io
import json
import struct
from collections import Counter
from types import SimpleNamespace

import pytest
from BaseClasses import ItemClassification
from . import generate
from ..checkpoints import CHECKPOINTS, BY_NATIVE_ID, permissions, unlock_items
from ..Items import CHECKPOINT_ITEMS, ITEM_TABLE, classification
from ..Locations import LOCATION_TABLE
from ..client import checkpoint_capture as capture
from ..client.native_dol import plan, plan_for_digest, patch_dol, Dol, branch, ARENA, SIGNATURE


def test_catalog_frozen_identity_and_counts():
    assert len(CHECKPOINTS) == len(BY_NATIVE_ID) == 116
    assert sum(not row['world'].startswith('Game Land') for row in CHECKPOINTS.values()) == 68
    assert len({row['mission'] for row in CHECKPOINTS.values()}) == 49
    assert len({row['code'] for row in CHECKPOINTS.values()}) == 116
    assert all(LOCATION_TABLE[row['name']].code == row['code'] for row in CHECKPOINTS.values())
    assert len(set(ITEM_TABLE.values())) == len(ITEM_TABLE)


@pytest.mark.parametrize('mode,land,count', [(0,False,0),(1,False,1),(2,False,6),(2,True,7)])
def test_unlock_items_are_useful_and_seed_can_fill(mode,land,count):
    multi=generate({'checkpoint_unlocks':mode,'game_land_checks':land},seed=912,fill=True)
    world=multi.worlds[1]
    names=unlock_items(world.options)
    assert len(names)==count
    assert all(classification(name)==ItemClassification.useful for name in names)
    placed=[location.item.name for location in multi.get_filled_locations() if location.item]
    assert all(placed.count(name)==1 for name in names)
    assert all(name not in placed for name in set(CHECKPOINT_ITEMS)-set(names))
    assert not any(LOCATION_TABLE[n].kind=='checkpoint' for n in world.active_locations)


def test_checkpoint_generation_accepts_blank_csv_with_clear_logic():
    world=generate({'checkpoint_checks':True},seed=948,fill=True).worlds[1]
    assert sum(LOCATION_TABLE[n].kind=='checkpoint' for n in world.active_locations)==116


def test_permissions_cover_global_per_world_and_game_land():
    assert permissions({'checkpoint_unlocks':0}, {})==127
    assert permissions({'checkpoint_unlocks':1}, {})==0
    assert permissions({'checkpoint_unlocks':2}, {'Aquarium Park Checkpoints':1})==16
    # Runtime/boot options are dictionaries, AP generator options are objects.
    assert permissions(SimpleNamespace(checkpoint_unlocks=1), {})==0
    assert permissions(SimpleNamespace(checkpoint_unlocks=1), {'Checkpoints':1})==127
    assert permissions(SimpleNamespace(checkpoint_unlocks=2), {'Aquarium Park Checkpoints':1})==16
    assert permissions(SimpleNamespace(checkpoint_unlocks=2), {'Game Land Checkpoints':1})==64


@pytest.mark.parametrize('fps,luma',[(0,0),(0,1),(1,0),(1,1)])
def test_plan_fits_and_exact_original_bytes_are_validated(pal_dol_bytes,fps,luma):
    patches,payload,digest,_=plan(include_sixty_fps=fps,include_luma_colors=luma,checkpoints=True,ring_pickup_latch=True,early_ring_restore=True,terminal_map_refresh=True)
    assert ARENA+len(payload)<=SIGNATURE-4
    image=Dol(pal_dol_bytes)
    for address,old,new in patches:
        if old is not None:assert image.read(address,len(old))==old
    assert plan_for_digest(digest.hex())[2]==digest
    generated,receipt=patch_dol(pal_dol_bytes,'CheckpointTest',options={'checkpoint_unlocks':2,'sixty_fps':fps,'luma':luma})
    assert Dol(generated).read(capture.MARKER_HOOK,4)!=struct.pack('>I',capture.MARKER_ORIGINAL)
    assert receipt['native_sha256']==digest.hex()


@pytest.mark.parametrize('mission,mask,allowed', [('stg110',0,False),('stg110',1,True),
    ('stg510',1,False),('stg510',16,True),('stgA10',32,False),('stgA10',64,True),('stgG40',64,True)])
@pytest.mark.parametrize('authorized',[True,False])
def test_native_contact_captures_even_when_locked_and_preserves_registers(mission,mask,allowed,authorized):
    run_native('checkpoint',mission,mask,authorized,allowed)


@pytest.mark.parametrize('raw_wisp', range(8))
def test_compact_queue_preserves_existing_capsule_events(raw_wisp):
    run_native('capsule','stg110',0,True,True,raw_wisp)


def run_native(kind,mission,mask,authorized,allowed,raw_wisp=0,require_unlock=False):
    import faulthandler
    u=pytest.importorskip('unicorn');r=pytest.importorskip('unicorn.ppc_const')
    enabled=faulthandler.is_enabled()
    try:
        faulthandler.disable();cpu=u.Uc(u.UC_ARCH_PPC,u.UC_MODE_32|u.UC_MODE_BIG_ENDIAN)
        cpu.mem_map(0x80000000,0x1800000)
    finally:
        if enabled:faulthandler.enable()
    cpu.reg_write(r.UC_PPC_REG_MSR,0x2000)
    target=0x80002000;actor=0x81010000;wrapper=actor+0x1000;record=actor+0x2000;descriptor=actor+0x3000
    app,doc,module,stage,name,manager,profile=[0x81020000+i*0x1000 for i in range(7)]
    words,offset,entry,blocked,accepted=capture.payload(require_unlock=require_unlock)
    words[blocked//4]=branch(target+blocked,capture.MARKER_BLOCKED)
    words[accepted//4]=branch(target+accepted,capture.MARKER_HOOK+4)
    words[-1]=branch(target+len(words)*4-4,capture.HOOK+4)
    cpu.mem_write(target,struct.pack('>'+str(len(words))+'I',*words))
    from ..client.versions import VERSION
    fields={actor:0x80761534,actor+0x64:wrapper,actor+0x114:(raw_wisp-1)&0xffffffff,
            wrapper+4:actor,wrapper+8:record,wrapper+12:descriptor,descriptor:0x80770fa0,
            descriptor+0x10:record,descriptor+0x1c:wrapper,descriptor+0x14:0,
            record:0xff00007c,record+4:0x286fca5c,0x808f336c:app,app+4:doc,
            doc+0x1c:module,module+0x34:stage,stage:0x80759438,stage+0x4c:name,
            VERSION['manager_global_candidate']:manager,manager+0x30:profile,
            target+offset+8:profile if authorized else profile+4,target+offset+12:123,
            target+offset+16:mask}
    for address,value in fields.items():cpu.mem_write(address,struct.pack('>I',value))
    cpu.mem_write(profile,b'\x03');cpu.mem_write(name,mission.encode()+b'\0\0')
    registers=[r.UC_PPC_REG_0+i for i in range(32)]
    before=[100+i for i in range(32)];before[1]=0x81700000;before[28]=actor;before[30]=actor
    for register,value in zip(registers,before):cpu.reg_write(register,value)
    cpu.reg_write(r.UC_PPC_REG_LR,0x80001234);cpu.reg_write(r.UC_PPC_REG_CR,0x12345678)
    exits=(capture.MARKER_BLOCKED,capture.MARKER_HOOK+4,capture.HOOK+4)
    def stop(cpu,address,size,data):
        if address in exits:cpu.emu_stop()
    cpu.hook_add(u.UC_HOOK_CODE,stop)
    cpu.emu_start(target+(entry if kind=='checkpoint' else 0),0,count=1000)
    expected_exit=capture.HOOK+4 if kind=='capsule' else capture.MARKER_HOOK+4 if allowed else capture.MARKER_BLOCKED
    assert cpu.reg_read(r.UC_PPC_REG_PC)==expected_exit
    after=[cpu.reg_read(register) for register in registers]
    if kind=='checkpoint' and allowed:before[3]=actor
    assert after==before
    assert cpu.reg_read(r.UC_PPC_REG_LR)==0x80001234
    assert cpu.reg_read(r.UC_PPC_REG_CR)==0x12345678
    head=struct.unpack('>I',cpu.mem_read(target+offset,4))[0]
    publishes=authorized and (kind!='checkpoint' or not require_unlock or allowed)
    assert head==int(publishes)
    if publishes:
        event=struct.unpack('>6I',cpu.mem_read(target+offset+capture.HEADER_SIZE+capture.ENTRY_SIZE,24))
        assert event==(1,profile,int.from_bytes(mission[3:].encode(),'big'),124,
                       (3<<8)|(128 if kind=='checkpoint' else raw_wisp),123)


def test_import_validates_routes_and_keeps_advanced_separate(tmp_path):
    from ..tools.checkpoint_logic import COLUMNS, import_logic, routes
    assert routes('swim + breathing:2 | drill:1')==[['swim','breathing:2'],['drill:1']]
    assert routes('none')==[[]]
    assert routes('') is None
    with pytest.raises(ValueError):routes('made_up_move')
    source=tmp_path/'checkpoints.csv'
    with source.open('w',newline='',encoding='utf-8') as stream:
        writer=csv.DictWriter(stream,fieldnames=COLUMNS);writer.writeheader()
        for row in CHECKPOINTS.values():
            writer.writerow({'Checkpoint ID':row['key'],'Mission':row['mission'],'Layer':row['layer'],
                'Object ID':row['object_id'],'Instance':row['instance'],'Normal Logic':'none',
                'Movement Logic':'stomp | drill:1','Advanced Normal Logic':'hover:2'})
    destination=tmp_path/'manifest.json';result=import_logic(source,destination)
    assert len(result['checkpoints'])==116
    assert all(row['normal']==[[]] and row['movement']==[['stomp'],['drill:1']]
               and row['advanced_normal']==[['hover:2']] for row in result['checkpoints'])

@pytest.mark.parametrize('mode,land', [(0,False),(1,False),(2,False),(2,True)])
def test_completed_checkpoint_routes_generate_and_fill(monkeypatch,mode,land):
    for row in CHECKPOINTS.values():
        monkeypatch.setitem(row,'normal',[[]]);monkeypatch.setitem(row,'movement',[['stomp']])
    multi=generate({'checkpoint_checks':True,'checkpoint_unlocks':mode,'game_land_checks':land},seed=914,fill=True)
    locations=[location for location in multi.get_locations() if location.address
               and LOCATION_TABLE[location.name].kind=='checkpoint']
    assert len(locations)==(116 if land else 68)
    from BaseClasses import CollectionState
    state=CollectionState(multi)
    first=multi.get_location('Tropical Resort Act 1 - Checkpoint 28',1)
    from ..Rules import can_complete
    assert first.access_rule(state)==can_complete(multi.worlds[1],state,'stg110')
    state.collect(multi.worlds[1].create_item('Stomp'))
    assert first.access_rule(state)==can_complete(multi.worlds[1],state,'stg110')


def test_game_land_master_toggle_leaves_its_checkpoints_vanilla():
    assert permissions({'checkpoint_unlocks':1,'game_land_checks':0},{})==64
    assert permissions({'checkpoint_unlocks':2,'game_land_checks':0},{})==64
    assert permissions({'checkpoint_unlocks':2,'game_land_checks':0},{'Aquarium Park Checkpoints':1})==80


def test_new_optional_defaults_do_not_invalidate_old_iso_registry_or_journal():
    from ..client.generated_iso import seed_identity, seed_data
    from ..client.client import slot_identity_digest
    old=generate().worlds[1].fill_slot_data();old['options_revision']=16
    old['options']={key:value for key,value in old['options'].items() if not key.startswith('checkpoint_')}
    normalized={**old,'options':{**old['options'],'checkpoint_checks':0,'checkpoint_unlocks':0}}
    assert slot_identity_digest(old)==slot_identity_digest(normalized)
    assert seed_identity({'slot_data':old})==seed_identity({'slot_data':normalized})
    patch=SimpleNamespace(game='Sonic Colours (Wii)',player=1,player_name='P',slot_data=normalized)
    assert seed_data(patch)['slot_data']==old
    current={**normalized,'options_revision':17}
    assert seed_identity({'slot_data':current})!=seed_identity({'slot_data':old})


def test_checkpoint_event_is_credited_once_after_stage_is_gone(monkeypatch):
    from ..client.runtime import Runtime
    from ..client import capsule_capture as capsule
    from ..client.progression_hook import identity_tag
    row=BY_NATIVE_ID['stg110',28,0]
    runtime=Runtime.__new__(Runtime)
    runtime.snapshot=SimpleNamespace(actual_mission='stg130',scene='gameplay',scene_verified=True,session='S',evidence={})
    runtime.guard=SimpleNamespace(can_record_pickups=lambda s:True)
    runtime._capsule_memory=SimpleNamespace(native_patch={'checkpoints':True},resolve_flags_ptr=lambda **kw:(0,0x90010000,0,0))
    runtime.slot_data={'locations':{row['name']:row['code']}}
    data={'pickup_checks':[],'pickup_events':[]}
    def record(events,masks,checks):
        data['pickup_checks'].extend(checks);data['pickup_events'].extend(events)
    runtime.journal=SimpleNamespace(identity={'seed':'Test','team':0,'slot':1},data=data,record_pickups=record)
    entry=dict(sequence=1,container=0x90010000,save_index=0,mission='stg110',object_id=28,
               instance=0,raw_wisp=128,session_tag=identity_tag(runtime.journal.identity))
    monkeypatch.setattr(capsule,'read_events',lambda memory,after:(1,[entry],0))
    runtime.observe_capsules(set());runtime.observe_capsules(set())
    assert data['pickup_checks']==[row['code']]
    assert data['pickup_events'][0]['kind']=='checkpoint'


def test_compact_reader_decodes_checkpoint_and_capsule_without_losing_authentication(monkeypatch):
    from ..client import capsule_capture as capsule
    base=0x80002000;raw=bytearray(capture.DATA_SIZE)
    struct.pack_into('>II',raw,0,2,capture.MAGIC)
    for seq,mission,obj,instance,wisp in [(1,'stg110',28,0,128),(2,'stgA30',938,6,3)]:
        struct.pack_into('>6I',raw,capture.HEADER_SIZE+seq*capture.ENTRY_SIZE,seq,0x90010000,
                         int.from_bytes(mission[3:].encode(),'big'),obj|(instance<<20),(5<<8)|wisp,123)
    monkeypatch.setattr(capsule,'installed_data',lambda memory:base)
    memory=SimpleNamespace(native_patch={'checkpoints':True},
        read_bytes=lambda address,size:raw[address-base:address-base+size],
        read_u32=lambda address:struct.unpack_from('>I',raw,address-base)[0])
    head,events,overflow=capsule.read_events(memory)
    assert head==2 and overflow==0
    assert [(row['mission'],row['object_id'],row['instance'],row['raw_wisp'],row['session_tag'],row['save_index'])
            for row in events]==[('stg110',28,0,128,123,5),('stgA30',938,6,3,123,5)]

@pytest.mark.parametrize('options,initial,mask', [({'checkpoint_unlocks':1},[],0),
    ({'checkpoint_checks':1},[],127),({'checkpoint_unlocks':2},['Aquarium Park Checkpoints'],16),
    ({'checkpoint_unlocks':2,'game_land_checks':0},[],64),
    ({'checkpoint_unlocks':1},['Checkpoints'],127)])
def test_checkpoint_policy_is_initialized_in_iso_before_client_connects(pal_dol_bytes,options,initial,mask):
    generated,receipt=patch_dol(pal_dol_bytes,'CheckpointBoot',options=options,
                               initial_items=[ITEM_TABLE[name] for name in initial])
    hook=next(row for row in receipt['hooks'] if row['hook']==capture.HOOK)
    address=hook['target']+capture.payload()[1]+16
    assert Dol(generated).read(address,4)==struct.pack('>I',mask)

@pytest.mark.parametrize('damage',[None,'entry','marker','return','code'])
def test_compact_inspector_checks_executable_and_all_return_branches(damage):
    from .test_memory import FakeBackend
    from ..client.capsule_capture import installed_data, HOOK
    from ..client.memory import MemoryUnavailable
    patches,payload,digest,hooks=plan(checkpoints=True)
    backend=FakeBackend();backend.put(ARENA,payload)
    for address,old,new in patches:
        if address in (HOOK,capture.MARKER_HOOK):backend.put(address,new)
    hook=next(row for row in hooks if row['hook']==HOOK)
    target=hook['target'];offset=capture.payload()[1]
    damage_address={'entry':HOOK,'marker':capture.MARKER_HOOK,'return':target+hook['size']-4,'code':target+4}
    if damage:backend.put(damage_address[damage],bytes(4))
    memory=SimpleNamespace(native_patch={'checkpoints':True,'code_sha256':digest.hex()},
                           read_bytes=backend.read_bytes,
                           read_u32=lambda address:int.from_bytes(backend.read_bytes(address,4),'big'))
    if damage:
        with pytest.raises(MemoryUnavailable):installed_data(memory)
    else:assert installed_data(memory)==target+offset


@pytest.mark.parametrize('authorized',[True,False])
def test_runtime_unlock_updates_only_authenticated_permission_word(monkeypatch,authorized):
    from ..client import capsule_capture
    from ..client.memory import MemoryUnavailable
    from ..client.progression_hook import identity_tag
    base=0x80002000;token=('S',0x90001000,3);identity={'seed':'Test','team':0,'slot':1}
    words={8:token[1] if authorized else 0,12:identity_tag(identity),16:0}
    writes=[]
    monkeypatch.setattr(capsule_capture,'installed_data',lambda memory:base)
    monkeypatch.setattr(capsule_capture,'control_context',lambda *args:token)
    def write(address,raw,**kwargs):
        assert memory._capsule_event_transaction==(base,token,{16:raw})
        assert address==base+16 and kwargs['operation']=='capsule_event_controls'
        writes.append((address,raw));words[16]=int.from_bytes(raw,'big')
    memory=SimpleNamespace(read_u32=lambda address:words[address-base],
        read_bytes=lambda address,size:struct.pack('>I',words[address-base]),write_bytes_verified=write)
    arguments=(memory,None,None,SimpleNamespace(identity=identity),
               {'counts':Counter({'Aquarium Park Checkpoints':1})},{'checkpoint_unlocks':2})
    if authorized:
        capture.configure(*arguments);capture.configure(*arguments)
        assert writes==[(base+16,struct.pack('>I',16))]
        assert memory._capsule_event_transaction is None
    else:
        with pytest.raises(MemoryUnavailable):capture.configure(*arguments)
        assert not writes

@pytest.mark.parametrize('mission,mask,allowed',[('stg110',0,False),('stg110',1,True),
    ('stg510',1,False),('stg510',16,True),('stgA10',0,False),('stgA10',64,True)])
def test_check_lock_does_not_publish_locked_touches(mission,mask,allowed):
    run_native('checkpoint',mission,mask,True,allowed,require_unlock=True)


def test_check_lock_does_not_block_capsule_events():
    run_native('capsule','stg110',0,True,True,3,require_unlock=True)


@pytest.mark.parametrize('mode',[1,2])
@pytest.mark.parametrize('lock',[False,True])
@pytest.mark.parametrize('land',[False,True])
def test_check_lock_items_and_logic_follow_selected_mode(monkeypatch,mode,lock,land):
    from ..checkpoints import required_item
    from BaseClasses import CollectionState
    for row in CHECKPOINTS.values():
        monkeypatch.setitem(row,'normal',[[]]);monkeypatch.setitem(row,'movement',[[]])
    multi=generate({'checkpoint_checks':True,'checkpoint_unlocks':mode,'checkpoint_check_lock':lock,
                    'game_land_checks':land},seed=922,fill=True)
    world=multi.worlds[1];state=CollectionState(multi)
    first=world.get_location('Tropical Resort Act 1 - Checkpoint 28')
    from ..Rules import can_complete
    assert first.access_rule(state)==(not lock and can_complete(world,state,'stg110'))
    name='Checkpoints' if mode==1 else 'Tropical Resort Checkpoints'
    assert world.create_item(name).classification==(ItemClassification.progression if lock else ItemClassification.useful)
    state.collect(world.create_item(name))
    assert first.access_rule(state)==can_complete(world,state,'stg110')
    complete=multi.get_all_state(False)
    assert first.access_rule(complete)
    if lock:
        while complete.has(name,world.player):
            complete.remove(world.create_item(name))
        assert not first.access_rule(complete)
    for location in multi.get_filled_locations():
        if location.address and location.item.name in CHECKPOINT_ITEMS and LOCATION_TABLE[location.name].kind=='checkpoint':
            assert required_item(world.options,LOCATION_TABLE[location.name].mission)!=location.item.name
    assert multi.can_beat_game()


def test_check_lock_without_unlock_mode_is_rejected():
    with pytest.raises(ValueError,match='requires global or per_world'):
        generate({'checkpoint_checks':True,'checkpoint_check_lock':True})


def test_check_lock_without_checkpoint_checks_keeps_respawn_item_useful():
    world=generate({'checkpoint_unlocks':1,'checkpoint_check_lock':True}).worlds[1]
    assert world.create_item('Checkpoints').classification==ItemClassification.useful


@pytest.mark.parametrize('fps,luma',[(0,0),(0,1),(1,0),(1,1)])
def test_check_lock_native_plan_and_boot_policy(pal_dol_bytes,fps,luma):
    options={'checkpoint_checks':1,'checkpoint_unlocks':2,'checkpoint_check_lock':1,'sixty_fps':fps,'luma':luma}
    image,receipt=patch_dol(pal_dol_bytes,'CheckLockBoot',options=options)
    _,payload,digest,hooks=plan(checkpoints=True,checkpoint_check_lock=True,include_sixty_fps=fps,include_luma_colors=luma,ring_pickup_latch=True,early_ring_restore=True,terminal_map_refresh=True)
    assert ARENA+len(payload)<=SIGNATURE-4 and receipt['native_sha256']==digest.hex()
    assert plan_for_digest(digest.hex())[2]==digest
    hook=next(row for row in hooks if row['hook']==capture.HOOK)
    address=hook['target']+capture.payload(require_unlock=True)[1]+16
    assert Dol(image).read(address,4)==bytes(4)


def test_revision_17_seed_keeps_identity_and_iso_cache_without_new_lock_toggle():
    from ..client.runtime import validate_slot
    from ..client.client import slot_identity_digest
    from ..client.generated_iso import seed_identity
    import hashlib
    old=generate().worlds[1].fill_slot_data();old['options_revision']=17
    old['options'].pop('checkpoint_check_lock')
    expected=hashlib.sha256(json.dumps(old,sort_keys=True).encode()).hexdigest()
    normalized=validate_slot(old)
    assert normalized['options']['checkpoint_check_lock']==0
    assert slot_identity_digest(normalized)==expected
    assert seed_identity({'slot_data':normalized})==seed_identity({'slot_data':old})





@pytest.mark.parametrize('land',[False,True])
@pytest.mark.parametrize('movement',[False,True])
@pytest.mark.parametrize('mode,lock',[(0,False),(1,False),(1,True),(2,False),(2,True)])
def test_normal_checkpoint_checks_use_clear_rules_and_allow_progression(land,movement,mode,lock):
    from ..Rules import can_complete
    from ..checkpoints import required_item
    from ..client.runtime import validate_slot
    from BaseClasses import CollectionState
    multi=generate({'checkpoint_checks':True,'checkpoint_unlocks':mode,'checkpoint_check_lock':lock,
                    'game_land_checks':land,'movement_unlocks':movement},seed=949,fill=True)
    world=multi.worlds[1];state=CollectionState(multi);complete=multi.get_all_state(False)
    assert validate_slot(world.fill_slot_data())['options']['checkpoint_checks']==1
    locations=[location for location in multi.get_locations() if location.address
               and LOCATION_TABLE[location.name].kind=='checkpoint']
    assert len(locations)==(116 if land else 68)
    for location in locations:
        mission=LOCATION_TABLE[location.name].mission
        item=required_item(world.options,mission)
        assert location.access_rule(state)==(can_complete(world,state,mission)
                    and (item is None or state.has(item,1)))
        assert location.access_rule(complete)
        assert location.item_rule(world.create_item('Homing Attack'))
    assert multi.can_beat_game()


@pytest.mark.parametrize('land',[False,True])
@pytest.mark.parametrize('lock',[False,True])
def test_clear_logic_checkpoint_checks_fill_small_check_sets(land,lock):
    multi=generate({'checkpoint_checks':True,'checkpoint_unlocks':2,'checkpoint_check_lock':lock,
                    'game_land_checks':land,'red_ring_checks':'per_level','rank_checks':[],
                    'one_up_sanity':False,'wisp_discovery_checks':False,'eggman_heart_sanity':False,
                    'chaos_emerald_checks':False,'super_sonic':True,'game_land_requirement_reduction':0},
                    seed=950,fill=True)
    assert multi.can_beat_game()


def test_clear_logic_does_not_depend_on_csv_requirements(monkeypatch):
    from ..Rules import can_complete
    for row in CHECKPOINTS.values():
        monkeypatch.setitem(row,'normal',None);monkeypatch.setitem(row,'movement',None)
    multi=generate({'checkpoint_checks':True},seed=951,fill=True)
    state=multi.get_all_state(False);world=multi.worlds[1]
    for row in CHECKPOINTS.values():
        assert world.get_location(row['name']).access_rule(state)==can_complete(world,state,row['mission'])
