from .capsule_refresh import PPC

# Registered player states used by normal underwater Sonic and skydiving.
EXTRA_STATES = (97, 112)


def patches(occupied):
    from .native_dol import branch
    from .native_events import scatter_mixed
    from ..world_constants import load_data
    original=bytes.fromhex('2c05003f')
    matches=[(i,address+offset) for i,(address,_,raw) in enumerate(occupied)
             for offset in range(0,len(raw)-3,4) if raw[offset:offset+4]==original]
    if len(matches)!=1:raise ValueError('Native DeathLink state boundary differs')
    index,address=matches[0]
    # A logical instruction can straddle alignment packets. Follow the
    # outgoing packet branch to find the conditional being bypassed.
    def word(at):
        for start,_,raw in occupied:
            if start<=at and at+4<=start+len(raw):
                return int.from_bytes(raw[at-start:at-start+4],'big')
        raise ValueError('Native DeathLink continuation is unmapped')
    conditional=address+4
    for _ in range(4):
        value=word(conditional)
        if value>>26!=18:break
        delta=value&0x3fffffc
        if delta&0x2000000:delta-=0x4000000
        conditional+=delta
    check=word(conditional)
    if check&0xffff0000==0x41810000:
        accepted=conditional+4
    elif check&0xffff0000==0x40810000:
        delta=check&0xfffc
        if delta&0x8000:delta-=0x10000
        accepted=conditional+delta
    else:raise ValueError('Native DeathLink upper-bound guard differs')
    a=PPC();returns={}
    for state in EXTRA_STATES:
        a.d(11,0,5,state)
        a.branch('accepted',0x41820000)
    a.d(11,0,5,63)
    returns[len(a.words)]=address+4;a.emit(0)
    a.label('accepted');returns[len(a.words)]=accepted;a.emit(0)
    sites=[s for s in load_data('quick_step_edge_sites.json') if not any(
        start<s['address']+s.get('size',12) and s['address']<start+len(raw)
        for start,_,raw in occupied)]
    code,_=scatter_mixed(a.finish(),sites,address+4,pool=True,returns=returns)
    start,old,raw=occupied[index];offset=address-start
    occupied[index]=(start,old,raw[:offset]+branch(address,code[0][0]).to_bytes(4,'big')+raw[offset+4:])
    return code
