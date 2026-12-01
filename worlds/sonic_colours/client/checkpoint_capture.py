import struct
from .capsule_refresh import PPC
from .capsule_capture import HOOK, ORIGINAL, CAPACITY, MAGIC

MARKER_HOOK = 0x800A8650
MARKER_ORIGINAL = 0x7FC3F378
MARKER_BLOCKED = 0x800A869C
HEADER_SIZE = 20
ENTRY_SIZE = 24
DATA_SIZE = HEADER_SIZE + CAPACITY * ENTRY_SIZE

def payload(require_unlock=False):
    a=PPC()
    def save():
        a.d(37,1,1,-0xa0);a.d(36,0,1,8)
        a.emit(0x7C0802A6);a.d(36,0,1,12)
        a.emit(0x7C000026);a.d(36,0,1,16);a.d(47,3,1,20)
    def restore():
        a.d(46,3,1,20);a.d(32,0,1,16);a.emit(0x7C0FF120)
        a.d(32,0,1,12);a.emit(0x7C0803A6);a.d(32,0,1,8);a.d(14,1,1,0xa0)
    save();a.d(14,27,0,0);a.d(14,26,0,0);a.branch('common')
    marker_entry=len(a.words)*4
    save();a.mr(28,30);a.d(14,27,0,128);a.d(14,26,0,1)
    a.label('common')
    a.emit(0x48000005);base=len(a.words)*4;a.emit(0x7D8802A6)
    data_fix=len(a.words);a.d(14,12,12,0)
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
    a.d(32,3,6,4);a.d(11,0,27,0);a.branch('capsule_class',0x41820000)
    a.d(15,4,0,0x286f);a.d(24,4,4,0xca5c);a.emit(0x7C032000);a.branch('end',0x40820000)
    a.branch('class_valid')
    a.label('capsule_class')
    a.d(32,3,28,0);a.d(15,4,0,0x8076);a.d(24,4,4,0x1534)
    a.emit(0x7C032000);a.branch('end',0x40820000)
    a.label('class_valid')
    # Resolve the active native document context; do not use a host's stale
    # mission or player pointer when opening coincides with a scene change.
    a.d(15,8,0,0x808f);a.d(32,8,8,0x336c)
    a.d(32,8,8,4);a.d(32,8,8,0x1c);a.d(32,8,8,0x34)
    a.d(11,0,8,0);a.branch('end',0x41820000)
    a.d(32,3,8,0);a.d(15,4,0,0x8075);a.d(24,4,4,0x9438)
    a.emit(0x7C032000);a.branch('end',0x40820000)
    a.d(32,9,8,0x4c)
    a.d(11,0,27,0);a.branch('permission_done',0x41820000)
    # Main worlds use bits 0..5; all Game Land missions use bit 6.
    a.d(34,3,9,3);a.d(14,3,3,-49);a.d(10,0,3,5)
    a.branch('world_bit',0x40810000);a.d(14,3,0,6)
    a.label('world_bit');a.d(14,4,0,1)
    a.emit(31<<26|4<<21|4<<16|3<<11|24<<1) # slw r4,r4,r3
    a.d(32,3,12,16);a.emit(31<<26|3<<21|3<<16|4<<11|28<<1) # and
    a.d(11,0,3,0);a.branch('permission_done',0x41820000);a.d(14,26,0,0)
    a.label('permission_done')
    if require_unlock:
        a.d(11,0,27,0);a.branch('capture_authorized',0x41820000)
        a.d(11,0,26,0);a.branch('end',0x40820000)
        a.label('capture_authorized')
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
    a.emit(0x7C8C2214);a.d(14,4,4,HEADER_SIZE)
    a.d(14,0,0,0);a.d(36,0,4,0) # invalidate only an authorized publication
    a.d(36,10,4,4)
    a.d(32,10,9,2);a.emit(0x554A023E);a.d(36,10,4,8) # mission suffix, 24 bits
    a.d(32,10,6,0);a.emit(0x554A033E)
    a.d(32,8,7,0x14)
    a.d(10,0,8,4095);a.branch('end',0x41810000)
    a.emit(21<<26|8<<21|8<<16|20<<11|11<<1) # slwi r8,r8,20
    a.emit(31<<26|10<<21|10<<16|8<<11|444<<1);a.d(36,10,4,12)
    a.d(32,10,28,0x114);a.d(14,10,10,1)
    a.d(11,0,27,0);a.branch('wisp_value',0x41820000);a.mr(10,27)
    a.label('wisp_value')
    a.emit(21<<26|11<<21|11<<16|8<<11|23<<1)
    a.emit(31<<26|10<<21|10<<16|11<<11|444<<1)
    a.d(36,10,4,16);a.d(36,5,4,20)
    a.emit(0x7C0004AC)  # sync: payload precedes sequence publication
    a.d(36,3,4,0);a.d(36,3,12,0)
    a.label('end')
    a.d(11,0,27,0);a.branch('capsule_return',0x41820000)
    a.d(11,0,26,0);a.branch('marker_allowed',0x41820000)
    restore();blocked_return=len(a.words)*4;a.emit(0)
    a.label('marker_allowed');restore();a.emit(MARKER_ORIGINAL)
    allowed_return=len(a.words)*4;a.emit(0)
    a.label('capsule_return');restore();a.emit(ORIGINAL);a.branch('return')
    offset=len(a.words)*4;a.words[data_fix]=0x398C0000|(offset-base)
    for i in range(DATA_SIZE//4):a.emit(MAGIC if i==1 else 0)
    a.label('return');a.emit(0)
    return a.finish(),offset,marker_entry,blocked_return,allowed_return


def configure(memory, snapshot, guard, journal, owned, options):
    from .capsule_capture import installed_data, control_context
    from ..checkpoints import permissions
    from .progression_hook import identity_tag
    base = installed_data(memory)
    if base is None:
        return
    token = control_context(memory, snapshot, guard)
    mask = permissions(options, owned['counts'])
    fields = {16: struct.pack('>I', mask)}
    if memory.read_u32(base+8) != token[1] or memory.read_u32(base+12) != identity_tag(journal.identity):
        from .memory import MemoryUnavailable
        raise MemoryUnavailable('Checkpoint permissions await authenticated capture owner')
    before = memory.read_bytes(base+16,4)
    if before == fields[16]:
        return
    memory._capsule_event_transaction = (base, token, fields)
    try:
        memory.write_bytes_verified(base+16, fields[16], expected=before, operation='capsule_event_controls')
    finally:
        memory._capsule_event_transaction = None
