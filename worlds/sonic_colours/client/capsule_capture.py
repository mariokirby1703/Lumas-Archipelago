import struct
from .capsule_refresh import PPC
from .gecko import inspect_c2
from .memory import MemoryUnavailable

HOOK=0x800D4CF0
ORIGINAL=0xC3FC0104
CAPACITY=32
ENTRY_SIZE=32
DATA_SIZE=16+CAPACITY*ENTRY_SIZE
MAGIC=0x43415051


def payload():
    a=PPC();a.d(37,1,1,-0x60)
    a.d(36,0,1,8);a.emit(0x7C0802A6);a.d(36,0,1,12)
    a.emit(0x7C000026);a.d(36,0,1,16)
    for r in range(3,13):a.d(36,r,1,20+(r-3)*4)
    a.emit(0x48000005);base=len(a.words)*4;a.emit(0x7D8802A6)
    data_fix=len(a.words);a.d(14,12,12,0)
    a.d(32,3,28,0);a.d(15,4,0,0x8076);a.d(24,4,4,0x1534)
    a.emit(0x7C032000);a.branch('end',0x40820000)
    # The native committed-opening path follows all rejection branches and
    # unconditionally reaches the opened write. Capture BEFORE item spawning
    # can synchronously retire its ORC wrapper. Retain
    # the exact ORC instance while the wrapper and actor still exist.
    a.d(32,5,28,0x64);a.d(11,0,5,0);a.branch('end',0x41820000)
    a.d(32,3,5,4);a.emit(0x7C03E000);a.branch('end',0x40820000)
    a.d(32,6,5,8);a.d(32,7,5,12)
    a.d(11,0,6,0);a.branch('end',0x41820000)
    a.d(11,0,7,0);a.branch('end',0x41820000)
    a.d(32,3,7,0);a.d(15,4,0,0x8077);a.d(24,4,4,0x0fa0)
    a.emit(0x7C032000);a.branch('end',0x40820000)
    a.d(32,3,7,0x10);a.emit(0x7C033000);a.branch('end',0x40820000)
    a.d(32,3,7,0x1c);a.emit(0x7C032800);a.branch('end',0x40820000)
    # Resolve the active native document context; do not use a host's stale
    # mission or player pointer when opening coincides with a scene change.
    a.d(15,8,0,0x808f);a.d(32,8,8,0x336c)
    a.d(32,8,8,4);a.d(32,8,8,0x1c);a.d(32,8,8,0x34)
    a.d(11,0,8,0);a.branch('end',0x41820000)
    a.d(32,3,8,0);a.d(15,4,0,0x8075);a.d(24,4,4,0x9438)
    a.emit(0x7C032000);a.branch('end',0x40820000)
    a.d(32,9,8,0x4c)
    # The client arms a profile and AP-session tag only after attribution.
    # Check them before touching a queue entry, including on ring wraparound.
    from .versions import VERSION
    manager=VERSION['manager_global_candidate']
    a.d(15,10,0,manager>>16);a.d(24,10,10,manager&65535)
    a.d(32,10,10,0);a.d(32,10,10,0x30)
    a.d(32,5,12,12) # read tag before owner: disarm/tag/arm cannot relabel an old event
    a.d(32,11,12,8);a.emit(0x7C0A5800);a.branch('end',0x40820000)
    a.d(11,0,5,0);a.branch('end',0x41820000)
    a.d(34,11,10,0)
    a.d(32,3,12,0);a.d(14,3,3,1)
    a.d(28,3,4,CAPACITY-1);a.d(7,4,4,ENTRY_SIZE)
    a.emit(0x7C8C2214);a.d(14,4,4,16)
    a.d(14,0,0,0);a.d(36,0,4,0) # invalidate only an authorized publication
    a.d(36,10,4,4)
    a.d(32,10,9,0);a.d(36,10,4,8)
    a.d(40,10,9,4);a.d(36,10,4,12)
    a.d(32,10,6,0);a.emit(0x554A033E);a.d(36,10,4,16)  # low 20 bits
    a.d(32,10,7,0x14);a.d(36,10,4,20)
    a.d(32,10,28,0x114);a.d(14,10,10,1)
    a.emit(21<<26|11<<21|11<<16|8<<11|23<<1)  # slwi r11,r11,8
    a.emit(31<<26|10<<21|10<<16|11<<11|444<<1)  # or r10,r10,r11
    a.d(36,10,4,24)
    a.d(36,5,4,28) # AP session tag, not a recycled actor allocation
    a.emit(0x7C0004AC)  # sync: payload precedes sequence publication
    a.d(36,3,4,0);a.d(36,3,12,0)
    a.label('end')
    for r in range(3,13):a.d(32,r,1,20+(r-3)*4)
    a.d(32,0,1,16);a.emit(0x7C0FF120)
    a.d(32,0,1,12);a.emit(0x7C0803A6);a.d(32,0,1,8)
    a.d(14,1,1,0x60);a.emit(ORIGINAL);a.branch('return')
    offset=len(a.words)*4
    a.words[data_fix]=0x398C0000|(offset-base)
    for i in range(DATA_SIZE//4):a.emit(MAGIC if i==1 else 0)
    a.label('return');a.emit(0)
    return a.finish(),offset


def installed_data(memory):
    if (getattr(memory,'native_patch',None) or {}).get('checkpoints'):
        from .native_dol import plan_for_digest, ARENA, branch
        from .checkpoint_capture import payload as checkpoint_payload
        _,blob,_,hooks=plan_for_digest(memory.native_patch['code_sha256'])
        hook=next(row for row in hooks if row['hook']==HOOK)
        words,offset,marker_entry,_,_=checkpoint_payload(require_unlock=bool(memory.native_patch.get('checkpoint_check_lock')))
        target=hook['target'];expected=blob[target-ARENA:target-ARENA+offset]
        if (memory.read_u32(HOOK)!=branch(HOOK,target)
                or memory.read_u32(0x800A8650)!=branch(0x800A8650,target+marker_entry)
                or memory.read_u32(target+len(words)*4-4)!=branch(target+len(words)*4-4,HOOK+4)):
            raise MemoryUnavailable('Checkpoint/capsule entry or return branch differs')
        if memory.read_bytes(target,offset)!=expected:
            raise MemoryUnavailable('Checkpoint/capsule executable differs from verified native build')
        if memory.read_u32(target+offset+4)!=MAGIC:
            raise MemoryUnavailable('Checkpoint/capsule queue signature differs')
        return target+offset
    words,offset=payload()
    result=inspect_c2(memory,HOOK,ORIGINAL,{'capsule_events':words},
                      ((offset,4),(offset+8,DATA_SIZE-8)),label='capsule opening capture')
    return result['target']+offset if result['installed'] else None


def read_events(memory,after=0):
    data=installed_data(memory)
    if data is None:return None
    compact=bool((getattr(memory,'native_patch',None) or {}).get('checkpoints'))
    header,entry_size=(20,24) if compact else (16,ENTRY_SIZE)
    for _ in range(3):
        head=memory.read_u32(data)
        raw=memory.read_bytes(data+header,CAPACITY*entry_size)
        if memory.read_u32(data)==head:break
    else:raise MemoryUnavailable('capsule event producer changed during read')
    if head<after:after=0  # new native game lifetime
    start=max(after+1,head-CAPACITY+1)
    events=[]
    for sequence in range(start,head+1):
        words=struct.unpack_from('>6I' if compact else '>8I',raw,(sequence&(CAPACITY-1))*entry_size)
        if words[0]!=sequence:raise MemoryUnavailable('capsule event publication incomplete')
        if compact:
            suffix=words[2].to_bytes(3,'big')
            words=(words[0],words[1],int.from_bytes(b'stg'+suffix[:1],'big'),
                   int.from_bytes(suffix[1:],'big'),words[3]&0xfffff,words[3]>>20,words[4],words[5])
        mission=(words[2].to_bytes(4,'big')+words[3].to_bytes(2,'big')).decode('ascii')
        events.append(dict(sequence=sequence,container=words[1],save_index=words[6]>>8,mission=mission,
                           object_id=words[4],instance=words[5],raw_wisp=words[6]&255,session_tag=words[7]))
    return head,events,max(0,head-after-CAPACITY)



def control_context(memory,snapshot,guard):
    from .state import live_control_profile
    if not snapshot.scene_verified or snapshot.scene not in ('gameplay','paused','world_map','global_map','game_land_select','results','dying','respawning'):
        raise MemoryUnavailable('Capsule capture awaits an attributed scene')
    if not guard.can_record_pickups(snapshot):guard.check(snapshot)
    profile=live_control_profile(memory,snapshot,guard)
    observed=snapshot.evidence.get('chain') or snapshot.evidence.get('save_chain_trace',{}).get('chain')
    if observed and tuple(profile[:3])!=tuple(observed[:3]):
        raise MemoryUnavailable('Capsule capture profile changed after snapshot')
    return snapshot.session,profile[1],profile[2]


def configure(memory,snapshot,guard,journal):
    base=installed_data(memory)
    if base is None:return
    from .progression_hook import identity_tag
    try:token=control_context(memory,snapshot,guard)
    except MemoryUnavailable:token=None
    tag=identity_tag(journal.identity)
    if token and memory.read_bytes(base+8,8)==struct.pack('>II',token[1],tag):return
    fields={8:bytes(4)} if token is None else {8:bytes(4),12:struct.pack('>I',tag)}
    memory._capsule_event_transaction=(base,token,fields)
    try:
        for off,raw in fields.items():
            before=memory.read_bytes(base+off,4)
            if before!=raw:memory.write_bytes_verified(base+off,raw,expected=before,operation='capsule_event_controls')
        if token:
            fields[8]=struct.pack('>I',token[1])
            memory.write_bytes_verified(base+8,fields[8],expected=bytes(4),operation='capsule_event_controls')
    finally:memory._capsule_event_transaction=None
