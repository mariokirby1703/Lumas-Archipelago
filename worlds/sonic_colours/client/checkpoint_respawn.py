import math
import struct

from .capsule_capture import control_context
from .memory import MemoryUnavailable
from .native_read import APPLICATION_GLOBAL, STAGE_VTABLE
from ..checkpoints import CHECKPOINTS, checks_locked


def current_anchor(memory, snapshot):
    row = next(iter(snapshot.evidence.get('native_data', {}).get('stage_objects', [])), {})
    stage = row.get('context', row.get('stage'))
    if not stage or not snapshot.actual_mission:
        return None
    app = memory.read_ptr_checked(APPLICATION_GLOBAL, 8)
    document = memory.read_ptr_checked(app+4, 0x20)
    module = memory.read_ptr_checked(document+0x1c, 0x38)
    if memory.read_u32(module+0x34) != stage or memory.read_u32(stage) != STAGE_VTABLE:
        raise MemoryUnavailable('Checkpoint stage changed')
    name = memory.read_ptr_checked(stage+0x4c, 6)
    if memory.read_bytes(name, 6) != snapshot.actual_mission.encode('ascii'):
        raise MemoryUnavailable('Checkpoint mission changed')
    if not memory.read_u32(stage+0xa4) & 2:
        return None
    anchor = memory.read_bytes(stage+0x17c, 20)
    position = struct.unpack('>3f', anchor[:12])
    if not all(math.isfinite(value) for value in position):
        raise MemoryUnavailable('Invalid checkpoint respawn position')
    candidates = [checkpoint for checkpoint in CHECKPOINTS.values()
                  if checkpoint['mission'] == snapshot.actual_mission
                  and all(abs(value-expected) <= 0.002
                          for value, expected in zip(position, checkpoint['position']))]
    if len(candidates) != 1:
        return None
    return stage, anchor, candidates[0]


def reconcile(runtime, memory):
    native = getattr(memory, 'native_patch', None) or {}
    if not native.get('checkpoints'):
        return
    snapshot = runtime.snapshot
    if not snapshot.scene_verified or snapshot.scene not in ('gameplay', 'paused', 'dying', 'respawning'):
        return
    if checks_locked(runtime.slot_data['options']) and not native.get('checkpoint_check_lock'):
        return
    token = control_context(memory, snapshot, runtime.guard)
    observed = current_anchor(memory, snapshot)
    if observed is None:
        return
    stage, anchor, checkpoint = observed
    code = runtime.slot_data['locations'].get(checkpoint['name'])
    if code is None or code in runtime.journal.data['pickup_checks']:
        return
    if token != control_context(memory, snapshot, runtime.guard) or current_anchor(memory, snapshot) != observed:
        raise MemoryUnavailable('Checkpoint activation changed during reconciliation')
    runtime.journal.record_pickups([{
        'kind': 'checkpoint', 'mission': checkpoint['mission'], 'instance_key': checkpoint['key'],
        'stage_epoch': snapshot.stage_epoch, 'provenance': 'native_checkpoint_respawn_anchor',
    }], {}, {code})
    runtime.checkpoint_status = {'status': 'native checkpoint activation recovered', 'location': checkpoint['name']}
