import asyncio
import struct
from dataclasses import replace
from types import SimpleNamespace

import pytest

from ..client import deathlink_native, native_events as n, event_controls
from ..client.deathlink import DeathLink, native_death_context, native_death_trusted
from ..client.memory import MemoryUnavailable
from .test_deathlink_events import setup, poll
from .test_force_reset import host
from .test_native_events import Machine


def test_failed_native_request_does_not_silence_local_deaths_and_retries():
    link=setup();poll(link,0,native_step=2)
    link.receive({'source':'peer','time':1},1)
    def busy():raise MemoryUnavailable('Mailbox busy')
    poll(link,1,kill=busy,native_step=2)
    assert not link.remote_cycle and len(link.queue)==1
    assert poll(link,2,2,native_step=2)
    assert not poll(link,3,2,native_step=2)
    assert link.remote_cycle and link.remote_request==7 and not link.queue


def test_remote_death_only_suppresses_one_event_even_with_no_living_poll():
    link=setup();poll(link,0,native_step=2)
    link.receive({'source':'peer','time':1},1);poll(link,1,native_step=2)
    assert not poll(link,2,2,native_state='dying',native_step=2,remote_ack=7)
    assert poll(link,3,4,native_state='dying',native_step=2,remote_ack=7)
    assert poll(link,4,6,native_state='dying',native_step=2,remote_ack=7)
    assert not poll(link,5,6,native_state='dying',native_step=2,remote_ack=7)


def test_natural_death_before_remote_ack_is_not_hidden():
    link=setup();poll(link,0,native_step=2)
    link.receive({'source':'peer','time':1},1);poll(link,1,native_step=2)
    assert poll(link,2,2,native_state='dying',native_step=2,remote_ack=0)
    assert not link.remote_witnessed
    assert not poll(link,3,4,native_state='dying',native_step=2,remote_ack=7)
    assert link.remote_witnessed


def test_batched_remote_then_three_own_deaths_send_three_times():
    link=setup();poll(link,0,native_step=2)
    link.receive({'source':'peer','time':1},1);poll(link,1,native_step=2)
    assert poll(link,2,8,native_step=2,remote_ack=7)
    assert poll(link,3,8,native_step=2,remote_ack=7)
    assert poll(link,4,8,native_step=2,remote_ack=7)
    assert not poll(link,5,8,native_step=2,remote_ack=7)


def test_distinct_remote_events_queue_across_restart_and_long_pause():
    link=setup();poll(link,0,native_step=2)
    for i in range(3):assert link.receive({'source':'peer','time':i+1},i)
    link=DeathLink(link.journal)
    for t in (100,200):assert not poll(link,t,safe=False,native_step=2)
    assert len(link.queue)==3
    for index in range(3):
        poll(link,201+index*3,index*2,native_step=2)
        assert link.remote_cycle
        poll(link,202+index*3,index*2+2,native_step=2,remote_ack=7)
    assert not link.queue and not link.remote_cycle


def test_outbound_evidence_persists_until_successful_transport_ack():
    link=setup();poll(link,0,native_context='game',native_step=2,reliable_local=True)
    assert poll(link,1,2,native_context='game',native_step=2,reliable_local=True)
    link=DeathLink(link.journal)
    assert poll(link,2,2,native_context='game',native_step=2,reliable_local=True)
    assert link.pending_local_death==1
    link.ack_local()
    assert not poll(link,3,2,native_context='game',native_step=2,reliable_local=True)


def test_consumed_remote_witness_survives_client_restart():
    link=setup();poll(link,0,native_step=2)
    link.receive({'source':'peer','time':1},1);poll(link,1,native_step=2)
    assert not poll(link,2,2,native_state='dying',native_step=2,remote_ack=7)
    link=DeathLink(link.journal)
    assert poll(link,3,4,native_state='dying',native_step=2,remote_ack=7)


def test_transient_save_read_does_not_erase_verified_stage_evidence():
    snap=SimpleNamespace(session='game',save_identity='save',save_identity_verified=True,
        scene='gameplay',scene_verified=True,evidence={})
    runtime=SimpleNamespace(snapshot=snap,journal=SimpleNamespace(data={'save_identity':'save'}),
        guard=SimpleNamespace(can_record=lambda s:False))
    context=native_death_context(runtime);runtime._death_allowed_stages={123}
    snap.save_identity=None;snap.save_identity_verified=False;snap.scene='unclassified'
    assert native_death_context(runtime)==context
    assert native_death_trusted(runtime,{'death_stage':123})
    snap.scene='save_select'
    assert native_death_context(runtime) is None
    assert not native_death_trusted(runtime,{'death_stage':123})


@pytest.mark.parametrize('held',[0,1,2,3,4,5,6,-1])
def test_carrying_a_wisp_does_not_prevent_deathlink(tmp_path,monkeypatch,held):
    runtime,m,b,base=host(tmp_path,monkeypatch)
    try:
        player=runtime.snapshot.evidence['native_data']['stage_objects'][0]['player']
        player['held_wisp']=held
        assert event_controls.safe_kill(runtime.snapshot)
        token=event_controls.request_kill(m,runtime.snapshot,runtime.guard)
        assert m.read_u32(base+n.REQUEST)==token
        assert runtime.journal.data['deathlink_attempt']['request']==token
    finally:runtime.journal.close()


@pytest.mark.parametrize('state',[3,24,25,26,65,82,97,112,127,-1])
def test_native_state_extension_keeps_death_and_transform_guards(state):
    machine=Machine('frame');occupied=list(n.patches(machine.control))
    extra=deathlink_native.patches(occupied)
    for address,_,raw in occupied+extra:machine.b.put(address,raw)
    machine.put(machine.machine+0x1c,state);machine.put(machine.control+n.REQUEST,1)
    machine.run()
    assert machine.calls==([(machine.machine,24)] if state in (3,97,112) else [])
    assert machine.get(machine.control+n.ACK)==int(state in (3,97,112))
    machine.run()
    assert len(machine.calls)==int(state in (3,97,112))


def test_client_transport_failure_keeps_death_and_reconnect_sends_once(tmp_path,monkeypatch):
    from ..client.client import process_deathlink
    async def run():
        runtime,m,b,base=host(tmp_path,monkeypatch)
        runtime.slot_data['options']['death_link']=1
        link=DeathLink(runtime.journal);sent=[]
        ctx=SimpleNamespace(runtime=runtime,deathlink=link,operation_status={},
            server=SimpleNamespace(socket=object()),slot=1,hud_player_name=lambda slot:'Player',
            authenticated_identity=(0,1,'Test'))
        async def send(text):
            if not sent:
                sent.append('failed');raise OSError('Disconnected')
            sent.append(text)
        ctx.send_death=send
        try:
            await process_deathlink(ctx,m)
            b.put(base+n.DEATH_SEQ,struct.pack('>I',2))
            b.put(base+n.DEATH_STAGE,struct.pack('>I',0x90010000))
            await process_deathlink(ctx,m)
            assert link.pending_local_death==1
            ctx.server=None
            await process_deathlink(ctx,m)
            assert link.pending_local_death==1
            ctx.server=SimpleNamespace(socket=object())
            await process_deathlink(ctx,m)
            await process_deathlink(ctx,m)
            assert sent==['failed','Player died.'] and link.pending_local_death==0
        finally:runtime.journal.close()
    asyncio.run(run())


def test_publication_readback_failure_keeps_native_token(tmp_path,monkeypatch):
    runtime,m,b,base=host(tmp_path,monkeypatch)
    try:
        def write_then_fail(memory,snapshot,guard,fields,**kw):
            for offset,raw in fields.items():b.put(base+offset,raw)
            raise MemoryUnavailable('Readback temporarily failed')
        monkeypatch.setattr(event_controls,'write',write_then_fail)
        token=event_controls.request_kill(m,runtime.snapshot,runtime.guard)
        assert token==m.read_u32(base+n.REQUEST)
        assert runtime.journal.data['deathlink_attempt']['request']==token
    finally:runtime.journal.close()


def test_failed_publication_without_write_does_not_claim_native_request(tmp_path,monkeypatch):
    runtime,m,b,base=host(tmp_path,monkeypatch)
    try:
        def reject(*args,**kwargs):raise MemoryUnavailable('Fresh owner changed')
        monkeypatch.setattr(event_controls,'write',reject)
        with pytest.raises(MemoryUnavailable,match='owner changed'):
            event_controls.request_kill(m,runtime.snapshot,runtime.guard)
        assert 'deathlink_attempt' not in runtime.journal.data
        assert m.read_u32(base+n.REQUEST)==0
    finally:runtime.journal.close()


@pytest.mark.parametrize('fps,luma',[(False,False),(False,True),(True,False),(True,True)])
@pytest.mark.parametrize('state',[3,24,65,97,112])
def test_combined_final_dol_frame_preserves_other_hooks(fps,luma,state):
    from ..client.native_dol import plan,ARENA
    machine=Machine('frame');before=machine.read(machine.control,n.SIZE)
    patches,payload,_,_=plan(include_sixty_fps=fps,include_luma_colors=luma)
    machine.b.put(ARENA,payload)
    machine.control=ARENA+len(payload)-n.SIZE
    machine.b.put(machine.control,before)
    for address,_,raw in patches:machine.b.put(address,raw)
    machine.put(machine.machine+0x1c,state);machine.put(machine.control+n.REQUEST,5)
    machine.run()
    assert machine.calls==([(machine.machine,24)] if state in (3,97,112) else [])
    expected=machine.before[:];expected[0]=machine.get(machine.stage+0xa4)
    assert machine.r==expected and machine.f==machine.before_f
    assert machine.cr==0x12345678 and machine.ctr==0x80005678
    machine.run()
    assert len(machine.calls)==int(state in (3,97,112))


def test_real_archipelago_bounce_routes_between_two_sonic_clients_without_echo(tmp_path):
    import json
    from CommonClient import process_server_cmd
    from MultiServer import Context,Client,process_client_cmd
    from ..client.client import SonicContext
    async def run():
        server=Context('',0,'','',0,0,False)
        contexts=[];endpoints=[]
        for slot in (1,2):
            ctx=SonicContext(journal_directory=tmp_path/str(slot))
            ctx.team=0;ctx.slot=slot;ctx.player_names={1:'SonicOne',2:'SonicTwo'}
            ctx.runtime=SimpleNamespace(slot_data={'options':{'death_link':1}})
            ctx.deathlink=setup();contexts.append(ctx)
            server.games[slot]='Sonic Colours (Wii)'
            class ToClient:
                open=True;closed=False
                def __init__(self,context):self.context=context
                async def send(self,raw):
                    for message in json.loads(raw):await process_server_cmd(self.context,message)
            endpoint=Client(ToClient(ctx),server)
            endpoint.auth=True;endpoint.team=0;endpoint.slot=slot;endpoint.tags=['AP','DeathLink']
            endpoints.append(endpoint)
        server.endpoints=endpoints
        class ToServer:
            open=True;closed=False
            def __init__(self,endpoint):self.endpoint=endpoint
            async def send(self,raw):
                for message in json.loads(raw):await process_client_cmd(server,self.endpoint,message)
        for ctx,endpoint in zip(contexts,endpoints):ctx.server=SimpleNamespace(socket=ToServer(endpoint))
        try:
            await contexts[0].send_death('SonicOne died.')
            assert not contexts[0].deathlink.queue
            assert len(contexts[1].deathlink.queue)==1
            # A delayed self-echo must still be ignored after receiving another death.
            contexts[0].on_deathlink({'source':'SonicTwo','time':100,'cause':'SonicTwo died.'})
            contexts[0].on_deathlink({'source':'SonicOne','time':1,'cause':'SonicOne died.'})
            assert len(contexts[0].deathlink.queue)==1
            poll(contexts[1].deathlink,0,native_step=2)
            assert contexts[1].deathlink.remote_cycle
            assert not poll(contexts[1].deathlink,1,2,native_step=2,remote_ack=7)
        finally:
            for ctx in contexts:
                ctx.server=None;ctx.runtime=None;ctx.deathlink=None
                await ctx.shutdown()
    asyncio.run(run())



def test_persistent_journal_retains_local_and_remote_evidence(tmp_path,monkeypatch):
    from ..client.journal import Journal
    runtime,m,b,base=host(tmp_path,monkeypatch)
    identity=runtime.journal.identity.copy()
    link=DeathLink(runtime.journal)
    poll(link,0,native_context=('S','save','save'),native_step=2,reliable_local=True)
    assert poll(link,1,2,native_context=('S','save','save'),native_step=2,reliable_local=True)
    link.receive({'time':3,'source':'peer'},2)
    runtime.journal.close()
    with Journal(tmp_path,identity) as journal:
        restored=DeathLink(journal)
        assert len(restored.queue)==1 and restored.pending_local_death==1
        assert poll(restored,4,2,native_context=('S','save','save'),native_step=2,reliable_local=True)
        restored.ack_local()
    with Journal(tmp_path,identity) as journal:
        restored=DeathLink(journal)
        assert restored.pending_local_death==0 and len(restored.queue)==1


def test_stage_transition_cancellation_is_retried_without_thirty_second_delay():
    link=setup();poll(link,0,native_step=2)
    link.receive({'time':1,'source':'peer'},1);poll(link,1,native_step=2)
    assert link.remote_deadline==31
    poll(link,2,native_step=2,remote_ack=0,remote_request_state=0,cancel=lambda:True,kill=lambda:8)
    assert link.remote_request==8 and link.remote_cycle and not link.queue


def test_unknown_legacy_cycle_without_token_can_be_cancelled_across_native_fence(monkeypatch):
    machine=Machine('frame');base=machine.control
    memory=SimpleNamespace(read_u32=machine.get,read_bytes=machine.read)
    monkeypatch.setattr(n,'address',lambda memory:base)
    def write(memory,snapshot,guard,fields,**kwargs):
        for offset,raw in fields.items():machine.b.put(base+offset,raw)
    monkeypatch.setattr(event_controls,'write',write)
    snapshot=SimpleNamespace(session='game')
    assert not event_controls.cancel_kill(memory,snapshot,None,None)
    machine.run()
    assert event_controls.cancel_kill(memory,snapshot,None,None)


def test_crash_between_native_publication_and_host_receipt_does_not_repeat_death():
    link=setup();poll(link,0,native_step=2)
    link.receive({'time':1,'source':'peer'},1)
    event=link.queue[0]
    # The prepared token and queued event were persisted, but the client exited
    # before moving the event from the queue into its active native cycle.
    link.journal.data.update(remote_cycle=True,deathlink_active=event,
                             deathlink_attempt={'request':7,'session':'game'})
    restored=DeathLink(link.journal)
    assert not poll(restored,2,2,native_step=2,remote_ack=7)
    assert not restored.queue and not restored.remote_cycle
    assert not poll(restored,3,2,native_step=2,remote_ack=7)



def test_retried_outgoing_packet_keeps_its_network_identity_across_restart():
    link=setup();poll(link,0,native_step=2,reliable_local=True)
    assert poll(link,1,2,native_step=2,reliable_local=True)
    first=link.outgoing_packet('Player','Player died.',100.)
    restored=DeathLink(link.journal)
    assert restored.outgoing_packet('Player','Player died.',200.)==first
    assert poll(restored,2,2,native_step=2,reliable_local=True)
    restored.ack_local()
    assert 'deathlink_outbound_packet' not in restored.journal.data
    assert poll(restored,3,4,native_step=2,reliable_local=True)
    assert restored.outgoing_packet('Player','Player died.',300.)['time']==300.



def test_native_death_request_does_not_depend_on_filler_counter_reads(tmp_path,monkeypatch):
    from ..client.state import WritePolicy
    runtime,m,b,base=host(tmp_path,monkeypatch)
    try:
        runtime.snapshot=replace(runtime.snapshot,stable_polls=1,rings_address=None,lives_address=None)
        m.write_guard=WritePolicy(m,runtime.guard,lambda memory:runtime.snapshot)
        token=event_controls.request_kill(m,runtime.snapshot,runtime.guard)
        assert token==m.read_u32(base+n.REQUEST)
        wrong=replace(runtime.snapshot,save_identity='different-save')
        with pytest.raises(MemoryUnavailable,match='attributed'):
            event_controls.check_owner(wrong,runtime.guard)
    finally:runtime.journal.close()
