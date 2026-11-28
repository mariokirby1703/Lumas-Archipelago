"""Keep native death evidence and incoming DeathLinks until they can be delivered."""
import hashlib
import json


def native_death_context(runtime):
    snap=runtime.snapshot
    bound=runtime.journal.data.get('save_identity')
    if bound is not None:
        previous=getattr(runtime,'_death_stage_context',None)
        verified=snap.save_identity_verified and snap.save_identity==bound
        transient=(previous==(snap.session,'save',bound)
                   and snap.save_identity in (None,bound)
                   and getattr(snap,'scene','unclassified') not in
                       ('title','save_select','new_game','game_land_select'))
        context=(snap.session,'save',bound) if verified or transient else None
    else:
        bootstrap=runtime.journal.data.get('bootstrap') or {}
        context=((snap.session,'intro',bootstrap.get('epoch'))
                 if bootstrap.get('epoch') and runtime.guard.can_record(snap) else None)
    if getattr(runtime,'_death_stage_context',None)!=context:
        runtime._death_stage_context=context
        runtime._death_allowed_stages=set()
    return context


def native_death_trusted(runtime, native):
    snap=runtime.snapshot
    context=native_death_context(runtime)
    stage=native.get('death_stage')
    if context is None or not stage:return False
    if stage in getattr(runtime,'_death_allowed_stages',set()):
        return True
    row=next(iter(snap.evidence.get('native_data',{}).get('stage_objects',[])),{})
    return (stage==row.get('stage') and snap.scene_verified
            and snap.scene in ('gameplay','dying','paused','respawning','results')
            and (runtime.guard.can_record(snap)
                 or getattr(runtime.guard,'can_record_pickups',lambda s:False)(snap)))


class DeathLink:
    def __init__(self, journal):
        self.journal = journal
        self.state = 'GAME_NOT_READY'
        self.pending = None
        self.remote_cycle = journal.data.get('remote_cycle', False)
        if self.remote_cycle:
            # New host configuration cancels outstanding old native requests.
            # Require fresh living observations before releasing suppression.
            self.state = 'RESPAWN_WAIT'
        self.alive_polls = 0
        cursor=journal.data.get('deathlink_cursor') or {}
        self.sequence = cursor.get('sequence')
        self.native_context = cursor.get('context')
        if isinstance(self.native_context,list):self.native_context=tuple(self.native_context)
        self.pending_local_death = cursor.get('pending',0)
        self._reliable_local=False
        self.queue=list(journal.data.get('deathlink_pending',[]))
        if self.queue:self.pending=float('inf')
        self.active_event=journal.data.get('deathlink_active')
        attempt=journal.data.get('deathlink_attempt') or {}
        self.remote_request = journal.data.get('remote_request',attempt.get('request'))
        self.remote_deadline = None
        self.last_action = 'idle'
        self.last_error = None
        self.remote_witnessed = journal.data.get('deathlink_remote_witnessed',False)
        self.retry_at=0.

    def receive(self, event, now):
        key = hashlib.sha256(json.dumps(event, sort_keys=True).encode()).hexdigest()
        if key in self.journal.data['remote_deaths'] or key in self.queue or key==self.active_event:
            return False
        self.journal.data['remote_deaths'].append(key)
        self.journal.data['remote_deaths'] = self.journal.data['remote_deaths'][-256:]
        # One event per native restart cycle; queue other distinct events.
        self.queue.append(key)
        self.pending=now+30
        self.journal.data['deathlink_pending']=self.queue[:]
        self.journal.save()
        self.last_action = 'remote event queued'
        return True

    def save_cursor(self):
        value={'context':self.native_context,'sequence':self.sequence,'pending':self.pending_local_death}
        if self.journal.data.get('deathlink_cursor')!=value:
            self.journal.data['deathlink_cursor']=value
            self.journal.save()

    def outgoing_packet(self,source,cause,now):
        packet=self.journal.data.get('deathlink_outbound_packet')
        if packet is None:
            packet={'source':source,'cause':cause,'time':now}
            self.journal.data['deathlink_outbound_packet']=packet
            self.journal.save()
        return dict(packet)

    def ack_local(self):
        if self._reliable_local and self.pending_local_death:
            self.pending_local_death-=1
            self.journal.data.pop('deathlink_outbound_packet',None)
            self.save_cursor()

    def clear_remote(self):
        if self.remote_witnessed and self.active_event in self.queue:
            self.queue.remove(self.active_event)
            self.journal.data['deathlink_pending']=self.queue[:]
            self.pending=float('inf') if self.queue else None
        self.remote_cycle=False;self.remote_request=None;self.remote_deadline=None
        self.remote_witnessed=False
        for key in ('remote_request','deathlink_attempt','deathlink_active','deathlink_remote_witnessed'):
            self.journal.data.pop(key,None)
        self.active_event=None
        self.journal.data['remote_cycle']=False
        self.journal.save()

    def poll(self, *, safe, native_state, now, kill, native_sequence=None, remote_ack=None, cancel=None, kill_safe=True, native_trusted=None, native_context=None, native_step=None, reliable_local=False, remote_request_state=None):
        self._reliable_local=reliable_local
        event=False
        event_count=0
        if native_context != self.native_context:
            self.native_context = native_context
            self.sequence = None
            if not reliable_local:self.pending_local_death = 0
        if native_sequence is not None:
            if self.sequence is not None and native_sequence < self.sequence:
                if not reliable_local:self.pending_local_death = 0
            event=self.sequence is not None and native_sequence>self.sequence
            if event:
                event_count=(max(1,(native_sequence-self.sequence)//native_step)
                             if native_step else 1)
            self.sequence=native_sequence
        # Native requests wait through maps, pauses and transformations. The
        # old scene-only fallback still has its bounded wait policy.
        if native_sequence is None and self.pending is not None and now >= self.pending:
            self.pending=None;self.queue.clear()
            self.journal.data['deathlink_pending']=[];self.journal.save()
            self.last_action='remote event expired'
        if (self.remote_cycle and self.remote_request is not None and remote_request_state is not None
                and remote_request_state!=self.remote_request and remote_ack!=self.remote_request):
            self.remote_deadline=None
        if self.remote_deadline is not None and now >= self.remote_deadline:
            try:
                if cancel:cancel()
            except Exception as error:
                # The guest may have executed the request already. A failed
                # cancellation is not proof that it did not die later.
                self.last_error = f'cancel not verified: {error}'
                self.last_action = 'remote request cancellation uncertain'
            else:
                self.last_action = 'remote request expired/cancellation attempted'
            self.remote_deadline = None
            self.state = 'RESPAWN_WAIT'
            # remote_cycle remains sticky until a witnessed native death.
        if event:
            trusted = safe if native_trusted is None else native_trusted
            remote_event=(trusted and self.remote_cycle and not self.remote_witnessed
                          and (remote_ack is None or self.remote_request is None
                               or remote_ack==self.remote_request))
            if remote_event:
                self.remote_witnessed=True
                self.journal.data['deathlink_remote_witnessed']=True
            # The retained native counter is already a distinct death proof.
            # A fast respawn/death can happen before three living host samples;
            # do not discard that proof because the scene fallback is unarmed.
            if trusted:
                self.pending_local_death += max(0,event_count-int(remote_event))
            self.state='DEAD';self.alive_polls=0
            self.last_action='remote death witnessed' if remote_event else 'local death witnessed'
        self.save_cursor()
        if self.pending_local_death and (safe or reliable_local):
            if not reliable_local:
                self.pending_local_death -= 1
                self.save_cursor()
            self.last_action = 'local death ready for transport'
            return True
        if not safe:
            self.alive_polls = 0
            return False
        if (self.remote_cycle and not self.remote_witnessed and self.remote_deadline is None
                and native_state=='alive' and cancel):
            try:recovered=cancel() is True
            except Exception as error:
                self.last_error=f'cancel not verified: {error}'
                recovered=False
            if recovered:
                if self.active_event and self.active_event not in self.queue:
                    self.queue.insert(0,self.active_event)
                    self.journal.data['deathlink_pending']=self.queue[:]
                    self.pending=float('inf')
                self.clear_remote()
                self.state='COOLDOWN';self.alive_polls=0
                self.last_action='unconsumed request cancelled across native frame fence'
        if self.pending is not None and native_state == 'alive' and not self.remote_cycle and kill_safe and now>=self.retry_at:
            self.remote_cycle = True  # Suppress echo BEFORE native invocation.
            self.journal.data['remote_cycle'] = True
            self.active_event=self.queue[0] if self.queue else None
            self.journal.data['deathlink_active']=self.active_event
            self.state = 'REMOTE_DYING'
            self.remote_witnessed=False
            self.journal.data['deathlink_remote_witnessed']=False
            try:
                request=kill()
                self.last_error=None
            except Exception as error:
                self.last_error=str(error);self.last_action='native request deferred'
                self.retry_at=now+.25
                request=getattr(error,'request',None)
                if request is None:
                    self.clear_remote()
                    self.state='GAME_NOT_READY'
                    return False
                self.state='RESPAWN_WAIT'
            # Keep settlement outside the publication exception handler. A
            # journal failure after a successful native write is not a failed
            # kill and must never roll back echo suppression or pop two events.
            self.remote_request=request
            self.journal.data['remote_request']=request
            if self.queue:self.queue.pop(0)
            self.journal.data['deathlink_pending']=self.queue[:]
            self.pending=float('inf') if self.queue else None
            self.remote_deadline=now+30
            self.journal.save()
            self.last_action='native remote kill requested'
            return False
        if native_state in ('dying', 'dead'):
            if self.remote_cycle and native_sequence is None:self.remote_witnessed=True
            # With a native counter, a dying scene is preliminary: its life-loss
            # callback may arrive on a later poll. Reporting both duplicates the
            # same death. Scene-edge detection is only the legacy fallback.
            local_event = (native_sequence is None and self.state == 'ALIVE'
                           and not self.remote_cycle)
            self.state = 'DEAD'
            self.alive_polls = 0
            return local_event
        if native_state == 'respawning':
            self.state = 'RESPAWN_WAIT'
            self.alive_polls = 0
            return False
        if native_state == 'alive':
            if self.remote_cycle and not self.remote_witnessed:
                # ACK / timeout / three alive polls do NOT prove that an
                # interrupted native death request cannot execute later.
                # Fail closed until a native death sequence is observed.
                self.alive_polls = 0
                return False
            self.alive_polls += 1
            if self.alive_polls >= (1 if native_sequence is not None and self.remote_witnessed else 3):
                self.state = 'ALIVE'
                if self.remote_cycle:self.clear_remote()
            else:
                self.state = 'COOLDOWN'
        return False

    def status(self):
        return {'state':self.state,'pending_deadline':None if self.pending==float('inf') else self.pending,'remote_cycle':self.remote_cycle,
                'queued_remote_deaths':len(self.queue),'local_sequence':self.sequence,'pending_local_death':self.pending_local_death,'remote_request':self.remote_request,
                'remote_deadline':self.remote_deadline,'last_action':self.last_action,'last_error':self.last_error}
