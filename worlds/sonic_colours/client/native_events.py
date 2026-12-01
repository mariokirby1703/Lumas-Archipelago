"""PAL game-thread death, jump-policy and cue-preparation boundaries.

Code is boot-patched into audited, unreferenced function alignment padding.
Only the initialized native DOL mailbox is writable at runtime.
"""
import struct
from functools import lru_cache
from .capsule_refresh import PPC
from .memory import MemoryUnavailable

MAGIC=0x41504532
SIZE=128
HOOKS={'frame':(0x8001CE60,0x800400A4),'death':(0x8001D2B8,0x2C1A0000),
       'jump_state':(0x800395B4,0x7C0802A6),
       'music_loop':(0x80125004,0x3803FFFF),'music':(0x80125378,0x981E0029),'jump':(0x80056CA0,0x5484103A)}
# Mailbox offsets. A coherent host publication disables ENABLE before changing
# ownership. Sequence/ack fields and remaining time are game-thread owned.
ENABLE,STAGE,PLAYER,SERIAL,REQUEST,ACK,DEATH_SEQ,DEATH_STAGE,DEATH_COUNT=4,8,12,16,20,24,28,32,36
REMAINING,TRAP_REQUEST,TRAP_ACK,INPUT,MUSIC_SEQ,CHANNEL,CUE,NAME=40,44,48,52,60,64,68,72
SCORE_RESET=INPUT  # Packed 16-bit request/ACK in images with native Score Reset.
JUMP_TABLE=112
LOOP_CUE=104  # host-authenticated finite donor destination, zero disables
FRAME_FENCE=56  # completed native frame callbacks, including disabled frames
JUMP_STATES=(5,6,7,8,9,11,12,18,19,29,30,36,37,39,40,46,47,58,80,106,107,115)


def program(kind,control,ring_restore=None,score_reset=False,early_ring_restore=False):
    a=PPC()
    def const(r,v):a.d(15,r,0,v>>16);a.d(24,r,r,v&65535)
    def cmp(r,v):a.d(11,0,r,v)
    def br(label,cond=0x48000000):a.branch(label,cond)
    def equal(lhs,rhs):a.emit(0x7C000000|lhs<<16|rhs<<11)
    def call(address):const(12,address);a.emit(0x7D8903A6);a.emit(0x4E800421)
    def restore_rings(early=False):
        # The game thread owns both bitmaps. Never let a host read/write
        # overwrite a pickup made between its memory operations.
        if early:
            const(6,ring_restore)
            a.d(32,5,6,4);a.d(32,4,29,0x114);equal(5,4);br('ring_done',0x40820000)
            a.d(32,5,6,0);cmp(5,0);br('ring_done',0x41820000)
            a.d(32,3,4,0x38);equal(5,3);br('ring_done',0x40820000)
        else:
            const(6,ring_restore);a.d(32,5,6,0);equal(5,3);br('ring_done',0x40820000)
            a.d(32,5,6,4);a.d(32,4,29,0x114);equal(5,4);br('ring_done',0x40820000)
            a.d(32,5,4,0);const(7,0x8075A228);equal(5,7);br('ring_done',0x40820000)
        a.d(32,8,29,0x4c);cmp(8,0);br('ring_done',0x41820000)
        a.d(34,5,8,3);a.d(7,5,5,256);a.d(34,7,8,4)
        a.emit(0x7CA53A14);a.d(7,5,5,256);a.d(34,7,8,5)
        a.emit(0x7CA53A14);a.d(7,5,5,256)
        a.d(32,7,6,8);a.emit((21<<26)|(7<<21)|(8<<16)|(23<<1))
        equal(5,8);br('ring_done',0x40820000)
        a.d(34,5,4,0x91)
        a.emit(0x7CA73B78)  # or r7,r5,r7
        a.emit((21<<26)|(7<<21)|(5<<16)|(27<<6)|(23<<1))
        a.d(36,5,6,8)
        a.d(38,7,4,0x91)
        a.label('ring_done')

    # Full GPR/CR/LR/CTR preservation; calls may also clobber volatile FPRs.
    a.d(37,1,1,-0x120);a.d(47,0,1,16)
    for word,off in ((0x7C000026,144),(0x7C0802A6,148),(0x7C0902A6,152)):
        a.emit(word);a.d(36,0,1,off)
    if kind in ('frame','music_loop'):
        for f in range(14):a.d(54,f,1,160+f*8)
    const(31,control)
    if kind=='death':
        # After native life loss for message 5003, BEFORE the Game Land
        # Assist branch skips the normal stage-death score counter increment.
        a.d(32,3,31,DEATH_SEQ);a.d(14,3,3,1);a.d(36,3,31,DEATH_SEQ)
        a.d(36,29,31,DEATH_STAGE);a.d(32,4,29,0x468);a.d(36,4,31,DEATH_COUNT)
        a.d(36,27,31,108)  # native deceased actor ID (normal Sonic or Assist)
        a.d(14,3,3,1);a.emit(0x7C0004AC);a.d(36,3,31,DEATH_SEQ)
    elif kind=='music_loop':
        # Native channel update: r3 is the resolved CRI status, r30 the
        # still-owned channel. Status 4 is stopped (not playing/paused/error).
        a.d(32,4,31,LOOP_CUE);a.d(28,4,7,0xffff);cmp(7,0);br('done',0x41820000)
        # A Wisp/jingle can stop an old channel before the host sees its new
        # successful-start event. Only the current native playback owner may
        # arm/replay. Matching the cue alone also matches stale cached handles.
        a.d(32,5,31,CHANNEL);equal(5,30);br('done',0x40820000)
        a.d(32,5,31,CUE);equal(5,7);br('done',0x40820000)
        a.d(32,5,30,0);cmp(5,0);br('done',0x40810000) # native owners remain
        a.d(34,5,30,0x29);cmp(5,1);br('done',0x40820000) # successful start
        a.d(34,5,30,0x28);cmp(5,0);br('done',0x40820000) # no stop/fade/pause
        a.d(32,6,30,8);cmp(6,0);br('done',0x41820000)
        a.d(32,5,6,0);equal(7,5);br('done',0x40820000)
        cmp(3,2);br('loop_running',0x41820000)
        cmp(3,3);br('done',0x41820000)  # pause is not evidence of playback
        cmp(3,4);br('done',0x40820000)
        const(8,0x10000)
        a.emit(31<<26|4<<21|8<<16|8<<11|28<<1|1) # and. armed bit
        br('done',0x41820000)
        # Consume before Start: a preparing/stopped player cannot retrigger.
        a.d(36,7,31,LOOP_CUE)
        # Original opening/credits cue IDs are never eligible host policies.
        # Restart the existing descriptor/player through the original wrapper.
        # 80600470..80600494 deliberately reuse an identical cached cue,
        # including a finished one. Native Stop releases that instance first.
        a.mr(29,6);a.mr(3,30);a.d(14,4,0,0);call(0x801251EC)
        a.mr(3,30);a.mr(4,29);call(0x80125310)
        # 80123830 prepares the cue; the handle's separate Play wrapper at
        # 80123714 calls 80125390. Preparation alone never starts the stream.
        a.mr(3,30);a.d(14,4,0,0);a.d(48,1,2,-0x615c);call(0x80125390)
        br('done')
        a.label('loop_running');const(8,0x10000)
        a.emit(31<<26|7<<21|8<<16|8<<11|444<<1) # or r8,r7,r8
        a.d(36,8,31,LOOP_CUE)
    elif kind=='music':
        # 80125360 prepares the CRI cue; this is NOT proof of audible playback.
        # The separate Play request is 80125390. Native
        # status at stack+8 must be zero to reach this successful-start site.
        # r31 is the cue descriptor, preceded by the tree's 32-byte cue key.
        a.d(32,3,1,16+31*4)  # original r31, before using it as control
        a.d(32,4,3,-32);const(5,0x62676D5F);equal(4,5);br('done',0x40820000)
        # A new native start invalidates any end latch from the previous
        # playback. Never inherit its armed flag across temporary music.
        a.d(32,4,31,LOOP_CUE);a.d(28,4,4,0xffff);a.d(36,4,31,LOOP_CUE)
        a.d(32,4,31,MUSIC_SEQ);a.d(14,4,4,1);a.d(36,4,31,MUSIC_SEQ)
        a.d(32,4,1,16+30*4);a.d(36,4,31,CHANNEL)
        a.d(32,4,3,0);a.d(36,4,31,CUE)
        for i in range(8):a.d(32,4,3,-32+i*4);a.d(36,4,31,NAME+i*4)
        a.d(32,3,31,MUSIC_SEQ);a.d(14,3,3,1);a.emit(0x7C0004AC);a.d(36,3,31,MUSIC_SEQ)
    elif kind in ('jump','jump_state'):
        if kind=='jump':
            cmp(5,0);br('done',0x40820000)  # Jump action; other actions unchanged
        else:
            cmp(4,0);br('done',0x41800000);cmp(4,127);br('done',0x41810000)
            a.emit(0x5486D97E);a.emit(0x54C6103A);a.d(14,6,6,JUMP_TABLE)
            a.emit(31<<26|6<<21|31<<16|6<<11|23<<1)  # lwzx r6,r31,r6
            a.d(28,4,8,31);a.d(14,7,0,1);a.emit(31<<26|7<<21|7<<16|8<<11|24<<1)
            a.emit(31<<26|6<<21|6<<16|7<<11|28<<1|1);br('done',0x41820000)
        a.d(32,6,31,ENABLE);cmp(6,1);br('done',0x40820000)
        # Validate against the player's fresh input owner below. Its cached
        # mailbox pointer may be stale after respawn/controller replacement.
        a.d(32,6,31,REMAINING);cmp(6,0);br('done',0x40810000)
        # Only the attributed living gameplay context can suppress input.
        const(7,0x808F336C);a.d(32,7,7,0);a.d(32,7,7,4);a.d(32,7,7,0x1c);a.d(32,7,7,0x34)
        a.d(32,6,31,STAGE);equal(6,7);br('done',0x40820000)
        a.d(32,8,31,PLAYER);cmp(8,0);br('done',0x41820000)
        a.d(32,9,8,0);const(10,0x8075AEF8);equal(9,10);br('done',0x40820000)
        a.d(32,9,8,12);a.d(32,10,31,SERIAL);equal(9,10);br('done',0x40820000)
        a.d(32,10,7,0x114);cmp(10,0);br('done',0x41820000)
        a.d(32,10,10,0x38);equal(9,10);br('done',0x40820000)
        if kind=='jump':
            a.d(32,8,8,0x88);equal(3,8);br('done',0x40820000)
        else:
            a.d(32,8,8,0x70);cmp(8,0);br('done',0x41820000)
            a.d(32,8,8,8);a.d(14,8,8,0x14);equal(3,8);br('done',0x40820000)
        a.d(32,6,7,0x44);const(7,0x8001CDB4);equal(6,7);br('done',0x40820000)
        # Early boolean false return, before native held/pressed/released test.
        if kind=='jump':a.d(14,3,0,0);a.d(36,3,1,16+3*4)
        br('blocked')
    else:
        if ring_restore is not None and early_ring_restore:restore_rings(True)
        a.d(32,3,31,ENABLE);cmp(3,1);br('done',0x40820000)
        a.d(32,3,31,STAGE);equal(3,29);br('done',0x40820000)
        # A stage object can survive into results/menus. Only its actual
        # gameplay handler is allowed to consume the retained trap duration.
        a.d(32,3,29,0x44);const(4,0x8001CDB4);equal(3,4);br('done',0x40820000)
        a.d(32,3,29,0xa4);a.d(28,3,3,0xc00);br('done',0x40820000)
        a.d(32,30,31,PLAYER);cmp(30,0);br('done',0x41820000)
        a.d(32,3,30,0);const(4,0x8075AEF8);equal(3,4);br('done',0x40820000)
        a.d(32,3,30,12);a.d(32,4,31,SERIAL);equal(3,4);br('done',0x40820000)
        a.d(32,4,29,0x114);cmp(4,0);br('done',0x41820000)
        a.d(32,4,4,0x38);equal(3,4);br('done',0x40820000)
        if score_reset:
            a.d(32,3,31,SCORE_RESET)
            a.emit((21<<26)|(3<<21)|(5<<16)|(16<<11)|(16<<6)|(31<<1))
            a.d(28,3,6,0xffff);equal(5,6);br('score_done',0x41820000)
            a.d(32,7,29,0x80)
            for offset in range(0x19c,0x1f0,4):
                a.d(32,6,29,offset);a.emit((31<<26)|(7<<21)|(7<<16)|(6<<11)|(444<<1))
            cmp(7,0);br('score_done',0x41820000)
            a.d(14,6,0,0);a.d(36,6,29,0x80)
            for offset in range(0x19c,0x1f0,4):a.d(36,6,29,offset)
            a.emit((21<<26)|(5<<21)|(6<<16)|(16<<11)|(15<<1))
            a.emit((31<<26)|(6<<21)|(6<<16)|(5<<11)|(444<<1))
            a.emit(0x7C0004AC);a.d(36,6,31,SCORE_RESET)
            a.label('score_done');a.d(32,3,30,12)
        if ring_restore is not None and not early_ring_restore:restore_rings()
        # Native frame delta; countdown never advances in menus/pause/loading.
        a.d(32,4,1,16+30*4)  # original r30 is the stage event, not player
        a.d(48,1,4,4);a.d(48,0,31,REMAINING);a.emit(0xEC000828)  # fsubs f0,f0,f1
        a.d(48,2,2,-0x6580);a.emit(0xFC001040);br('positive',0x41810000)
        a.emit(0xFC001090)  # fmr f0,f2 (native zero)
        a.label('positive');a.d(52,0,31,REMAINING)
        a.d(32,3,31,TRAP_REQUEST);a.d(36,3,31,TRAP_ACK)
        # A remote kill is accepted only for a stable normal-Sonic state.
        a.d(32,3,31,REQUEST);a.d(32,4,31,ACK);equal(3,4);br('done',0x41820000)
        a.d(32,4,30,0x70);cmp(4,0);br('done',0x41820000)
        a.d(32,4,4,8);cmp(4,0);br('done',0x41820000)
        a.d(32,5,4,0);const(6,0x8075A0F8);equal(5,6);br('done',0x40820000)
        a.d(32,5,4,0x28);equal(5,30);br('done',0x40820000)
        a.d(32,5,4,0x1c);cmp(5,0);br('done',0x41800000);cmp(5,63);br('done',0x41810000)
        cmp(5,24);br('done',0x41820000);cmp(5,25);br('done',0x41820000);cmp(5,26);br('done',0x41820000)
        # Consume BEFORE invoking the ordinary forced state transition. 24 is
        # registered as CStateDead at 80034460, with entry at 800685DC.
        a.d(36,3,31,ACK);a.mr(3,4);a.d(14,4,0,24);call(0x800338E8)
    a.label('done')
    if kind=='frame':
        a.d(32,3,31,FRAME_FENCE);a.d(14,3,3,1);a.emit(0x7C0004AC);a.d(36,3,31,FRAME_FENCE)
    if kind in ('frame','music_loop'):
        for f in range(14):a.d(50,f,1,160+f*8)
    def restore():
        for word,off in ((0x7C0FF120,144),(0x7C0803A6,148),(0x7C0903A6,152)):
            a.d(32,0,1,off);a.emit(word)
        a.d(46,2,1,24);a.d(32,0,1,16);a.d(14,1,1,0x120)
    restore();a.emit(HOOKS[kind][1]);br('return')
    if kind in ('jump','jump_state'):
        a.label('blocked');restore()
        if kind=='jump_state':a.d(14,1,1,0xc0)  # unwind native dispatcher's displaced prologue
        a.emit(0x4E800020)
    a.label('return');a.emit(0)
    return a.finish()


def scatter(words,sites,return_to,compact=False):
    """One instruction per 12-byte site; conditional long branches stay local."""
    if compact:
        # Two ordinary instructions fit before a site's outgoing branch.
        # Keep branches and the final return in separate packets, and map
        # every original word (including the second word) to its real PC.
        # This frees audited padding without changing any policy or mailbox.
        from .native_dol import branch
        packets=[];i=0;addresses={}
        while i<len(words):
            pair=(i+1<len(words)-1 and words[i]>>26 not in (16,18)
                  and words[i+1]>>26 not in (16,18))
            packets.append((i,2 if pair else 1));i+=2 if pair else 1
        if len(packets)>len(sites):raise ValueError('native event padding exhausted')
        for packet,(index,count) in enumerate(packets):
            for j in range(count):addresses[index+j]=sites[packet]['address']+j*4
        result=[]
        for packet,(index,count) in enumerate(packets):
            address=sites[packet]['address'];following=sites[packet+1]['address'] if packet+1<len(packets) else return_to
            word=words[index]
            if index==len(words)-1:chunk=[branch(address,return_to),0x60000000,0x60000000]
            elif word>>26 in (16,18):
                op=word>>26;mask,sign=(0xfffc,0x8000) if op==16 else (0x3fffffc,0x2000000)
                delta=word&mask
                if delta&sign:delta-=sign*2
                target=addresses[index+delta//4]
                chunk=([(word&0xffff0000)^0x01000000|8,branch(address+4,target),branch(address+8,following)]
                       if op==16 else [branch(address,target)|(word&1),0x60000000,0x60000000])
            elif count==2:chunk=[word,words[index+1],branch(address+8,following)]
            else:chunk=[word,branch(address+4,following),0x60000000]
            result.append((address,bytes(12),struct.pack('>3I',*chunk)))
        return result
    from .native_dol import branch
    if len(words)>len(sites):raise ValueError('native event padding exhausted')
    result=[]
    for i,word in enumerate(words):
        address=sites[i]['address'];next_address=sites[i+1]['address'] if i+1<len(words) else return_to
        if i==len(words)-1:chunk=[branch(address,return_to),0x60000000,0x60000000]
        elif word>>26 in (16,18):
            op=word>>26;mask=0xfffc if op==16 else 0x3fffffc;sign=0x8000 if op==16 else 0x2000000
            delta=word&mask
            if delta&sign:delta-=2*sign
            target=sites[i+delta//4]['address']
            if op==16:chunk=[(word&0xffff0000)^0x01000000|8,branch(address+4,target),branch(address+8,next_address)]
            else:chunk=[branch(address,target)|(word&1),0x60000000,0x60000000]
        else:chunk=[word,branch(address+4,next_address),0x60000000]
        result.append((address,bytes(12),struct.pack('>3I',*chunk)))
    return result


def scatter_mixed(words,sites,return_to,pool=False,returns=None):
    from .native_dol import branch
    packets=[];addresses={};i=0;slot=0;available=list(sites);returns=returns or {}
    while i<len(words):
        conditional=words[i]>>26==16
        if pool:
            preferred=12 if conditional else 8
            index=next((k for k,s in enumerate(available) if s.get('size',12)==preferred),None)
            if index is None and not conditional and available:index=0
            if index is None:raise ValueError('native event padding exhausted')
            site=available.pop(index)
        else:
            while slot<len(sites) and conditional and sites[slot].get('size',12)<12:slot+=1
            if slot>=len(sites):raise ValueError('native event padding exhausted')
            site=sites[slot]
        size=site.get('size',12)
        pair=(size>=12 and i not in returns and i+1 not in returns and i+1<len(words)-1 and words[i]>>26 not in (16,18)
              and words[i+1]>>26 not in (16,18))
        count=2 if pair else 1
        packets.append((i,count,site))
        for j in range(count):addresses[i+j]=site['address']+j*4
        i+=count;slot+=1
    result=[]
    for k,(i,count,site) in enumerate(packets):
        a=site['address'];size=site.get('size',12)
        following=packets[k+1][2]['address'] if k+1<len(packets) else return_to
        word=words[i];op=word>>26
        if i in returns:chunk=[branch(a,returns[i])]
        elif i==len(words)-1:chunk=[branch(a,return_to)]
        elif op in (16,18):
            mask,sign=(0xfffc,0x8000) if op==16 else (0x3fffffc,0x2000000)
            delta=word&mask
            if delta&sign:delta-=2*sign
            target=addresses[i+delta//4]
            chunk=([(word&0xffff0000)^0x01000000|8,branch(a+4,target),branch(a+8,following)]
                   if op==16 else [branch(a,target)|(word&1)])
        else:chunk=words[i:i+count]+[branch(a+count*4,following)]
        chunk += [0x60000000]*(size//4-len(chunk))
        result.append((a,bytes(size),struct.pack('>'+'I'*len(chunk),*chunk)))
    return result,available if pool else slot


@lru_cache(maxsize=8)
def patches(control,ring_restore=None,score_reset=False,early_ring_restore=False):
    from ..world_constants import load_data
    from .native_dol import branch
    from .ap_hud_publisher import patches as hud_patches
    # The publisher may grow into previously unused audited padding. Keep
    # native event allocation disjoint rather than relying on old list order.
    occupied={address for address,_,_ in hud_patches(native_registry=True)}
    if ring_restore is not None:
        for name in ('active_movement_sites.json','rail_action_sites.json','water_drill_turbo_sites.json',
                     'drift_input_sites.json','wisp_activation_sites.json','random_wisp_spawn_sites.json',
                     'white_capsule_open_sites.json','wisp_hud_sites.json'):
            for site in load_data(name):
                occupied.update(range(site['address'],site['address']+site.get('size',12),4))
    if score_reset:
        from .native_dol import plan
        from .sixty_fps import patches as fps_patches
        for address,old,new in fps_patches(plan(include_physical_restore=False)[0]):
            occupied.update(range(address,address+len(new),4))
        from .native_dol import ARENA
        for accessible in (True,False):
            prior=plan(include_physical_restore=False,include_accessible_colors=accessible)
            control_base=ARENA+len(prior[1])-SIZE
            event_sites={a for a,o,n in patches(control_base)}
            for address,old,new in prior[0]:
                if address not in event_sites:
                    occupied.update(range(address,address+len(new),4))
    sites=[s for s in load_data('native_event_sites.json') if not any(
        s['address']+offset in occupied for offset in (0,4,8))]
    if ring_restore is not None:
        extras=[s for s in load_data('physical_ring_restore_sites.json')
                if not any(s['address']+i in occupied for i in range(0,s['size'],4))]
        sites=sorted(sites+extras,key=lambda s:s['address'])
    result=[];used=0
    for kind,(hook,old) in HOOKS.items():
        words=program(kind,control,ring_restore=ring_restore,score_reset=score_reset,early_ring_restore=early_ring_restore)
        selected=(load_data('native_music_loop_sites.json') if kind=='music_loop' else sites[used:])
        entry=selected[0]['address']
        if score_reset and kind!='music_loop':
            entry=next((s['address'] for s in selected if s.get('size',12)==8),entry)
        result.append((hook,old.to_bytes(4,'big'),branch(hook,entry).to_bytes(4,'big')))
        if ring_restore is not None and kind!='music_loop':
            chunks,consumed=scatter_mixed(words,selected,hook+4,pool=score_reset)
            if score_reset:sites=consumed
        else:
            chunks=scatter(words,selected,hook+4,compact=True);consumed=len(chunks)
        result.extend(chunks)
        if kind!='music_loop' and not score_reset:used+=consumed
    return result


def address(memory):
    from .native_dol import plan,plan_for_digest,ARENA
    if not getattr(memory,'native_patch',None):raise MemoryUnavailable('Native event ISO required')
    digest=memory.native_patch.get('code_sha256')
    selected=plan_for_digest(digest) if digest else plan()
    base=ARENA+len(selected[1])-SIZE
    if memory.read_u32(base)!=MAGIC:raise MemoryUnavailable('Native event mailbox signature differs')
    expected=struct.pack('>4I',*(sum(1<<(s%32) for s in JUMP_STATES if s//32==i) for i in range(4)))
    if memory.read_bytes(base+JUMP_TABLE,16)!=expected:raise MemoryUnavailable('Native Jump policy table differs')
    return base


def status(memory):
    base=address(memory)
    for _ in range(3):
        raw=memory.read_bytes(base,SIZE)
        death,music=struct.unpack_from('>I',raw,DEATH_SEQ)[0],struct.unpack_from('>I',raw,MUSIC_SEQ)[0]
        if not (death&1 or music&1) and memory.read_u32(base+DEATH_SEQ)==death and memory.read_u32(base+MUSIC_SEQ)==music:break
    else:raise MemoryUnavailable('Native event publication in progress')
    return {'installed':True,'address':base,'death_sequence':struct.unpack_from('>I',raw,DEATH_SEQ)[0],
            'death_stage':struct.unpack_from('>I',raw,DEATH_STAGE)[0],
            'death_count':struct.unpack_from('>I',raw,DEATH_COUNT)[0],
            'score_request':struct.unpack_from('>I',raw,INPUT)[0]>>16,
            'score_ack':struct.unpack_from('>I',raw,INPUT)[0]&0xffff,
            'remote_request':struct.unpack_from('>I',raw,REQUEST)[0],
            'remote_ack':struct.unpack_from('>I',raw,ACK)[0],
            'frame_fence':struct.unpack_from('>I',raw,FRAME_FENCE)[0],
            'trap_request':struct.unpack_from('>I',raw,TRAP_REQUEST)[0],
            'trap_ack':struct.unpack_from('>I',raw,TRAP_ACK)[0],
            'remaining':max(0.,struct.unpack_from('>f',raw,REMAINING)[0]),
            'finite_loop_cue':struct.unpack_from('>I',raw,LOOP_CUE)[0]&0xffff,
            'finite_loop_armed':bool(struct.unpack_from('>I',raw,LOOP_CUE)[0]&0x10000),
            'music_sequence':struct.unpack_from('>I',raw,MUSIC_SEQ)[0],
            'music_channel':struct.unpack_from('>I',raw,CHANNEL)[0],
            'cue_id':struct.unpack_from('>I',raw,CUE)[0],
            'cue_name':raw[NAME:NAME+32].split(b'\0')[0].decode('ascii',errors='replace')}
