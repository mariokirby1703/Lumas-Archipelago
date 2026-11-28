import struct
from dataclasses import replace

import pytest

from ..Items import ITEM_TABLE, classification
from ..client import force_reset as reset, native_events as n, event_controls
from ..client.memory import MemoryUnavailable
from ..client.native_dol import plan, plan_for_digest
from ..client.state import WritePolicy
from . import generate
from .test_dead_weight import setup
from .test_native_events import Machine


def host(tmp_path, monkeypatch):
    runtime, memory, backend, base = setup(tmp_path, monkeypatch)
    memory.native_patch = {'force_reset': True}
    player = runtime.snapshot.evidence['native_data']['stage_objects'][0]['player']
    player.update(movement={'current_id': 3}, held_wisp=-1)
    memory.write_guard = WritePolicy(memory, runtime.guard, lambda memory: runtime.snapshot)
    return runtime, memory, backend, base


def test_default_off_and_append_only_id():
    from ..world_constants import BASE_ID
    assert ITEM_TABLE['Force Reset Trap'] == BASE_ID + 60
    assert classification('Force Reset Trap').trap
    assert generate().worlds[1].options.force_reset_trap_weight.value == 0
    multi = generate({'trap_percentage': 100, 'ring_loss_trap_weight': 0,
                      'score_reset_trap_weight': 0, 'dead_weight_trap_weight': 0,
                      'force_reset_trap_weight': 'high'})
    assert any(i.name == 'Force Reset Trap' for i in multi.itempool)
    assert all(i.name == 'Force Reset Trap' for i in multi.itempool if i.trap)
    assert len(multi.itempool) == len(multi.worlds[1].active_locations)


def test_restart_receipts_require_ack_serialize_and_never_replay(tmp_path, monkeypatch):
    runtime, memory, backend, base = host(tmp_path, monkeypatch)
    try:
        item = ITEM_TABLE['Force Reset Trap']
        reset.deliver(runtime, memory, 0, item)
        request = memory.read_u32(base+n.REQUEST)
        assert request == reset.TAG | 1
        assert runtime.journal.data['effects']['0']['state'] == 'verifying'
        count = len(backend.writes)
        reset.deliver(runtime, memory, 0, item)
        reset.deliver(runtime, memory, 1, item)
        assert len(backend.writes) == count
        with pytest.raises(MemoryUnavailable, match='pending'):
            event_controls.request_kill(memory, runtime.snapshot, runtime.guard)
        with pytest.raises(MemoryUnavailable, match='owns the mailbox'):
            event_controls.cancel_kill(memory, runtime.snapshot, runtime.guard, 123)
        assert memory.read_u32(base+n.REQUEST) == request
        backend.put(base+n.ACK, struct.pack('>I', request))
        reset.deliver(runtime, memory, 0, item)
        assert runtime.journal.data['effects']['0']['state'] == 'confirmed'
        kill = event_controls.request_kill(memory, runtime.snapshot, runtime.guard)
        assert kill == 2 and not kill & reset.TAG
        backend.put(base+n.ACK, struct.pack('>I', kill))
        reset.deliver(runtime, memory, 1, item)
        assert memory.read_u32(base+n.REQUEST) == reset.TAG | 3
        # A restart of the client cancels a pending publication, never repeats it.
        del runtime._event_owner
        event_controls.configure(runtime, memory)
        count = len(backend.writes)
        reset.deliver(runtime, memory, 1, item)
        assert len(backend.writes) == count
        assert runtime.journal.data['effects']['1']['state'] == 'uncertain'
    finally:
        runtime.journal.close()


@pytest.mark.parametrize('scene', ['world_map', 'results', 'paused', 'unclassified'])
def test_unsafe_scene_defers_without_writing(tmp_path, monkeypatch, scene):
    runtime, memory, backend, base = host(tmp_path, monkeypatch)
    try:
        runtime.snapshot = replace(runtime.snapshot, scene=scene)
        count = len(backend.writes)
        with pytest.raises(MemoryUnavailable):
            reset.deliver(runtime, memory, 0, ITEM_TABLE['Force Reset Trap'])
        assert len(backend.writes) == count
    finally:
        runtime.journal.close()


def test_old_native_iso_defers_and_old_seed_identity_is_unchanged(tmp_path, monkeypatch):
    from ..client.client import slot_identity_digest
    runtime, memory, backend, base = host(tmp_path, monkeypatch)
    try:
        memory.native_patch = {}
        reset.deliver(runtime, memory, 0, ITEM_TABLE['Force Reset Trap'])
        assert runtime.journal.data['effects']['0']['state'] == 'deferred'
        data = generate().worlds[1].fill_slot_data()
        data['options_revision'] = 15
        old = {**data, 'options': {k:v for k,v in data['options'].items() if k != 'force_reset_trap_weight'}}
        assert slot_identity_digest(data) == slot_identity_digest(old)
    finally:
        runtime.journal.close()


@pytest.mark.parametrize('token', [1, reset.TAG | 1])
@pytest.mark.parametrize('plugin', [0, 0x900a0000])
def test_actual_scattered_frame_routes_restart_and_preserves_deathlink(token, plugin):
    machine = Machine('frame')
    patches = n.patches(machine.control)
    # Use the same patch boundaries and trampoline as the final DOL plan.
    occupied = list(patches)
    added = reset.patches(occupied)
    for address, _, raw in occupied + added:
        machine.b.put(address, raw)
    machine.put(machine.control+n.REQUEST, token)
    machine.put(machine.stage+0x108, plugin)
    def native(address):
        if address == reset.MESSAGE_CONSTRUCTOR:
            assert machine.r[4] == 2
            machine.put(machine.r[3]+4, 0x3002)
            machine.put(machine.r[3]+0x14, 2)
        elif address == reset.PAUSE_HANDLER:
            assert machine.r[4] == machine.stage
            event = machine.r[5]
            assert machine.get(event) == 1
            message = machine.get(event+4)
            assert machine.get(message+4) == 0x3002
            assert machine.get(message+0x14) == 2
        else:
            assert address == 0x800338e8 and machine.r[4] == 24
    machine.native_call = native
    machine.run()
    expected = ([reset.MESSAGE_CONSTRUCTOR, reset.PAUSE_HANDLER] if plugin else []) if token & reset.TAG else [0x800338e8]
    assert machine.call_targets == expected
    assert machine.get(machine.control+n.ACK) == (token if expected else 0)
    saved = machine.before[:];saved[0] = machine.get(machine.stage+0xa4)
    assert machine.r == saved and machine.f == machine.before_f
    assert machine.cr == 0x12345678 and machine.ctr == 0x80005678
    machine.run()
    assert machine.call_targets == expected


def test_previous_native_signature_still_recognized():
    digest = '549c441d7855da9b5519c2c0688bc13a650cbb764e8a3030af6c233922cc99ac'
    assert plan_for_digest(digest)[2].hex() == digest
    assert plan()[2].hex() != digest


@pytest.mark.parametrize('multi_stage', [0, 1])
def test_original_pause_restart_handler_with_generated_trampoline(pal_dol_bytes, multi_stage):
    import faulthandler
    from ..client.native_dol import Dol
    u = pytest.importorskip('unicorn')
    r = pytest.importorskip('unicorn.ppc_const')
    enabled = faulthandler.is_enabled()
    try:
        faulthandler.disable()
        cpu = u.Uc(u.UC_ARCH_PPC, u.UC_MODE_32 | u.UC_MODE_BIG_ENDIAN)
        cpu.mem_map(0x80000000, 0x1800000)
    finally:
        if enabled: faulthandler.enable()
    cpu.reg_write(r.UC_PPC_REG_MSR, 0x2000)
    image = Dol(pal_dol_bytes)
    for _, _, address, size in image.sections:
        cpu.mem_write(address, image.read(address, size))
    normal, done = 0x80001000, 0x80001004
    from ..client.native_events import scatter_mixed
    from ..world_constants import load_data
    words, returns = reset.program(normal, done)
    code, _ = scatter_mixed(words, load_data('quick_step_edge_sites.json'), done, pool=True, returns=returns)
    for address, _, raw in code: cpu.mem_write(address, raw)
    stage, plugin, control, stack = 0x81000000, 0x81002000, 0x81003000, 0x81700000
    def word(address, value): cpu.mem_write(address, struct.pack('>I', value))
    word(stage+0x108, plugin)
    cpu.mem_write(stage+0x6a, bytes([multi_stage]))
    for register, value in ((r.UC_PPC_REG_1, stack), (r.UC_PPC_REG_2, 0x808fc5c0),
                            (r.UC_PPC_REG_3, reset.TAG|1), (r.UC_PPC_REG_29, stage),
                            (r.UC_PPC_REG_31, control)):
        cpu.reg_write(register, value)
    calls = []
    def hook(cpu, address, size, data):
        if address in (normal, done): cpu.emu_stop()
        if address in (0x801f8738, 0x801f81f4, 0x8001a374):
            calls.append((address, cpu.reg_read(r.UC_PPC_REG_3), cpu.reg_read(r.UC_PPC_REG_4), cpu.reg_read(r.UC_PPC_REG_5)))
            cpu.reg_write(r.UC_PPC_REG_PC, cpu.reg_read(r.UC_PPC_REG_LR))
    cpu.hook_add(u.UC_HOOK_CODE, hook)
    try:
        cpu.emu_start(code[0][0], 0, count=10000)
    except u.UcError as error:
        raise AssertionError(f'Native PC {cpu.reg_read(r.UC_PPC_REG_PC):#x}: {error}') from error
    assert cpu.reg_read(r.UC_PPC_REG_PC) == done
    assert cpu.reg_read(r.UC_PPC_REG_1) == stack
    assert bytes(cpu.mem_read(control+n.ACK, 4)) == struct.pack('>I', reset.TAG|1)
    assert calls[0] == (0x801f8738, plugin, 1, 1)
    assert calls[1][:3] == (0x801f81f4, plugin, 0)
    assert calls[2][:2] == (0x8001a374, stage)
    table = 0x80759010+(0x180 if multi_stage else 0x18c)
    assert bytes(cpu.mem_read(calls[2][2], 12)) == image.read(table, 12)
    assert len(calls) == 3
    if multi_stage: assert bytes(cpu.mem_read(stage+0x460, 4)) == struct.pack('>I', 2)
