import struct

from .capsule_refresh import PPC
from ..world_constants import load_data

HOOK = 0x8001D414
ORIGINAL = 0x38000001


def program(control):
    a = PPC()
    # At this post-call site r5/r6/r7 and CR0 are dead. The continuation
    # writes the HSM result using r28/r30 and restores the caller's saved GPRs.
    a.d(15, 6, 0, control >> 16)
    a.d(24, 6, 6, control & 65535)
    a.d(32, 7, 6, 4)
    a.emit(0x7C071800)  # cmpw r7,r3: exact stage-state owner
    a.branch('done', 0x40820000)
    a.d(32, 7, 6, 0)
    a.d(32, 5, 3, 0x38)
    a.emit(0x7C072800)
    a.branch('done', 0x40820000)
    a.d(10, 0, 4, 4)
    a.branch('done', 0x41810000)
    a.d(32, 5, 29, 0x4c)
    a.d(32, 5, 5, 2)
    a.emit(21 << 26 | 5 << 21 | 5 << 16 | 8 << 11 | 23 << 1)
    a.d(32, 7, 6, 8)
    a.emit(21 << 26 | 7 << 21 | 0 << 16 | 23 << 1)
    a.emit(0x7C002800)
    a.branch('done', 0x40820000)
    a.d(14, 5, 0, 1)
    a.emit(31 << 26 | 5 << 21 | 5 << 16 | 4 << 11 | 24 << 1)
    a.emit(31 << 26 | 7 << 21 | 7 << 16 | 5 << 11 | 444 << 1)
    a.d(36, 7, 6, 8)
    a.label('done')
    a.emit(ORIGINAL)
    a.emit(0)
    return a.finish()


def install(control, payload, hooks, occupied):
    from . import oneup_hook
    from .native_dol import ARENA, branch
    from .native_events import scatter_mixed
    oneup = next(row for row in hooks if row['hook'] == oneup_hook.HOOK)
    # Its original thunk is no longer executed: oneup_capture owns that hook.
    # Preserve the entry word checked by the handshake and all six data words.
    offset = oneup_hook.payload()[1]
    sites = [{'address': oneup['target'] + start, 'size': min(12, offset-start)}
             for start in range(4, offset, 12)]
    if any(site['size'] < 8 for site in sites):
        raise ValueError('Unexpected retired 1-Up thunk layout')
    sites += [site for site in load_data('quick_step_edge_sites.json')
              if not any(address < site['address']+site.get('size', 12)
                         and site['address'] < address+len(raw) for address, _, raw in occupied)]
    sites = sorted(sites, key=lambda site: -site.get('size', 12))
    rows, _ = scatter_mixed(program(control), sites, HOOK+4)
    data = bytearray(payload)
    external = []
    for address, old, raw in rows:
        if ARENA <= address < ARENA+len(data):
            if not oneup['target']+4 <= address < address+len(raw) <= oneup['target']+offset:
                raise ValueError('Ring pickup code overlaps live arena code/data')
            data[address-ARENA:address-ARENA+len(raw)] = raw
        else:
            external.append((address, old, raw))
    external.append((HOOK, struct.pack('>I', ORIGINAL), struct.pack('>I', branch(HOOK, rows[0][0]))))
    return data, external
