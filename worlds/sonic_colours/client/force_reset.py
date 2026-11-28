"""Invoke the ordinary pause-menu Restart message on the game thread."""
import struct

from .capsule_refresh import PPC
from .memory import MemoryUnavailable

TAG = 0x80000000
MESSAGE_CONSTRUCTOR = 0x80083DE0
PAUSE_HANDLER = 0x8001DF78


def program(normal_return, done):
    from .native_events import ACK
    a=PPC()
    def call(address):
        a.d(15,12,0,address>>16);a.d(24,12,12,address&65535)
        a.emit(0x7D8903A6);a.emit(0x4E800421)
    a.emit(0x74608000)  # andis. r0,r3,0x8000: tagged Restart request
    a.branch('death',0x41820000)
    a.d(32,0,29,0x108);a.d(11,0,0,0);a.branch('wait',0x41820000)
    a.d(36,3,31,ACK)  # consume before requesting the stage transition
    a.d(37,1,1,-0x60)
    a.d(14,3,1,0x20);a.d(14,4,0,2)
    a.d(48,1,2,-0x76f8)  # same fade argument as the pause menu
    call(MESSAGE_CONSTRUCTOR)
    a.d(14,0,0,1);a.d(36,0,1,8)
    a.d(14,0,1,0x20);a.d(36,0,1,12)
    a.d(14,3,1,0x10);a.mr(4,29);a.d(14,5,1,8)
    call(PAUSE_HANDLER)
    a.d(14,1,1,0x60)
    a.label('wait');wait=len(a.words);a.emit(0)
    a.label('death');a.d(36,3,31,ACK)
    normal=len(a.words);a.emit(0)
    return a.finish(),{wait:done,normal:normal_return}


def patches(occupied):
    from .native_dol import branch
    from .native_events import scatter_mixed
    from ..world_constants import load_data
    ack=bytes.fromhex('907f0018');fence=bytes.fromhex('807f0038')
    matches=[(i,a+offset) for i,(a,_,raw) in enumerate(occupied)
             for offset in range(0,len(raw)-3,4) if raw[offset:offset+4]==ack]
    ends=[a+offset for a,_,raw in occupied for offset in range(0,len(raw)-3,4)
          if raw[offset:offset+4]==fence]
    if len(matches)!=1 or len(ends)!=1:raise ValueError('Native request boundary differs')
    index,address=matches[0]
    words,returns=program(address+4,ends[0])
    sites=[s for s in load_data('quick_step_edge_sites.json') if not any(
        a<s['address']+s.get('size',12) and s['address']<a+len(raw) for a,_,raw in occupied)]
    code,_=scatter_mixed(words,sites,ends[0],pool=True,returns=returns)
    a,old,raw=occupied[index];offset=address-a
    occupied[index]=(a,old,raw[:offset]+branch(address,code[0][0]).to_bytes(4,'big')+raw[offset+4:])
    return code


def deliver(runtime,memory,index,item):
    from . import native_events as n
    from .event_controls import safe_kill,write
    journal=runtime.journal
    effect=journal.data['effects'].get(str(index),{})
    if effect.get('state') in ('confirmed','skipped_by_operator'):return
    if not (getattr(memory,'native_patch',None) or {}).get('force_reset'):
        journal.defer(index,item,'Force Reset requires an ISO patched with the current APWorld');return
    state=n.status(memory)
    request=effect.get('native_request')
    if request is not None:
        if state['remote_ack']==request:
            runtime.guard.check(runtime.snapshot)
            effect.update(state='verifying',confirmation_source='native Restart ACK')
            journal.confirm(index,verified_delivery=True)
        elif state['remote_request']!=request:
            effect.update(state='uncertain',reason='Restart request no longer present; no automatic replay')
            journal.save()
        return
    runtime.guard.check_stats(runtime.snapshot)
    if not safe_kill(runtime.snapshot):
        journal.defer(index,item,'Force Reset awaits active normal-Sonic gameplay');return
    if state['remote_request']!=state['remote_ack']:
        journal.defer(index,item,'Another native stage request is pending');return
    used={e.get('native_request') for e in journal.data['effects'].values() if e.get('family')=='force_reset'}
    serial=((state['remote_ack']&~TAG)+1)&~TAG or 1
    while (TAG|serial) in used:serial=(serial+1)&~TAG or 1
    request=TAG|serial
    context=[runtime.snapshot.session,runtime.snapshot.stage_epoch]
    journal.prepare(index,item,context,0,1)
    effect=journal.data['effects'][str(index)]
    effect.update(family='force_reset',native_request=request)
    journal.save()
    try:
        write(memory,runtime.snapshot,runtime.guard,{n.REQUEST:struct.pack('>I',request)})
        effect.update(state='verifying');journal.save()
    except MemoryUnavailable as error:
        effect.update(state='uncertain',reason=str(error));journal.save()
