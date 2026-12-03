"""Extend the original arena with independent, one-hit ability objects."""
from dataclasses import replace
from itertools import zip_longest
from common import settings as S
from common.game import Arena
from common.fighter import overlaps
from common.ai import ComputerOpponent
from .benoit import BICYCLE_DAMAGE,BENOIT_LASER_DAMAGE
from .professor import ProfessorFighter
from .actions import ActionControls
from .combat_rules import AttackProfile,Reaction,DamageEvent,DEFAULT_PROFILES
from .impact_fx import ImpactFeedback,impact_tier,NORMAL
from .cinematics import CinematicDirector
from .bhutta import (BHUTTA_CLONE_HIT_INTERVAL,
    BHUTTA_CODE_DAMAGE,BHUTTA_CLONE_DAMAGE_MULTIPLIER)

# These are Python logical events, never sent as new UART opcodes/damage codes.
SKILL_HIT, LASER_HIT, SKILL_BLOCKED, LASER_BLOCKED = 5,6,7,8
CODE_HIT,CODE_BLOCKED,CLONE_PUNCH,CLONE_KICK,CLONE_CODE,CLONE_BLOCKED = 9,10,11,12,13,14
def clone_damage(damage):
    # The unchanged board protocol cannot represent one point of damage.
    return max(2,round(damage*BHUTTA_CLONE_DAMAGE_MULTIPLIER))

DAMAGE = (*S.DAMAGE,BICYCLE_DAMAGE,BENOIT_LASER_DAMAGE,4,8,BHUTTA_CODE_DAMAGE,4,
          clone_damage(S.DAMAGE[1]),clone_damage(S.DAMAGE[2]),clone_damage(BHUTTA_CODE_DAMAGE),0)

def hardware_packets(code):
    if code <= 4:
        return [code] if code else []
    return hardware_damage_packets(DAMAGE[code])

def hardware_damage_packets(amount):
    packets = []
    # Existing board amounts: 12, 8, 3, 2. Find an exact decomposition.
    def solve(left):
        if left == 0: return []
        for value, wire_code in ((12,2),(8,1),(3,4),(2,3)):
            if left >= value:
                tail=solve(left-value)
                if tail is not None: return [wire_code]+tail
        return None
    packets = solve(amount)
    if packets is None: raise ValueError('Damage cannot be represented by existing FPGA codes')
    return packets

def deliver_hits(authority, mode, h1, h2):
    if max(h1,h2) <= 4:
        authority.hits(h1,h2)
    elif mode == 'fpga':
        # One logical collision becomes 2-3 acknowledged legacy HITS packets.
        # HP stays on the board; SerialManager owns retry/session/round filtering.
        for a,b in zip_longest(hardware_packets(h1),hardware_packets(h2),fillvalue=0):
            authority.hits(a,b)
    else:
        snap=authority.snapshot
        if snap.state != S.FIGHT: return
        authority.snapshot=replace(snap,hp1=max(0,snap.hp1-DAMAGE[h1]),hp2=max(0,snap.hp2-DAMAGE[h2]))
        if not authority.snapshot.hp1 or not authority.snapshot.hp2:
            authority.finish_round()

def deliver_events(authority,mode,events):
    events=[event for event in events if any(event)]
    if not events:return
    if len(events)==1 and not isinstance(events[0],DamageEvent):
        deliver_hits(authority,mode,*events[0])
        return
    amounts=tuple(sum(tuple(event)[i] if isinstance(event,DamageEvent) else DAMAGE[event[i]]
                      for event in events) for i in (0,1))
    if mode=='fpga':
        for a,b in zip_longest(hardware_damage_packets(amounts[0]),hardware_damage_packets(amounts[1]),fillvalue=0):
            authority.hits(a,b)
    else:
        snap=authority.snapshot
        if snap.state!=S.FIGHT:return
        authority.snapshot=replace(snap,hp1=max(0,snap.hp1-amounts[0]),hp2=max(0,snap.hp2-amounts[1]))
        if not authority.snapshot.hp1 or not authority.snapshot.hp2:authority.finish_round()

# Task 17 attack classes (Hydro Cyclone interruption).  Normal attacks resolved by the arena's
# melee pass are BASIC_MELEE; every ability hit (skills - projectiles and long-range skills
# included - and ultimates) keeps the existing rules and may interrupt a vulnerable cast.
BASIC_MELEE='basic_melee'

# 2026-12-02 parry system.  Holding guard never stops an ultimate (special ability) hit; only a
# FRESH guard press (BLOCK or DOWN pressed down) within PARRY_WINDOW seconds before each contact
# parries it: zero damage, no reaction, a 'PARRY!' popup.  Every hit of a multi-hit ultimate
# needs its own press (a parry consumes the press).  Mashing does not work: a press made during
# the opponent's ultimate that parries nothing locks parrying out for PARRY_WHIFF_LOCKOUT s; a
# successful parry re-arms at once, so a timed rhythm still answers every hit.
PARRY_WINDOW=.10                 # 2026-12-02: was .15 (harder)
PARRY_WHIFF_LOCKOUT=.6           # 2026-12-02: was .4 (mashing harder)
PARRY_POPUP=.6
# 2026-12-02: a KO from a staggering hit becomes this knockdown (see set_defeated).
KO_FALL_LAUNCH=280
KO_FALL_PUSH=260
KO_FALL_SECONDS=.4

class AbilityArena(Arena):
    """Use existing fighter movement with explicit hit targets and knockdown rules."""
    def reset(self):
        super().reset()
        self.bicycles=[];self.orbitals=[];self.words=[];self.clone_managers={}
        self.ability_objects=[];self.resolved_strikes=set()
        self.extra_hits=[];self.sounds=[];self.ability_impacts=[]
        self.demux_effects=[];self.clone_glitches=[]
        self.clone_hit_ready=[0.,0.]
        # Presentation state: confirmed-hit feedback and special cut-ins (never HP/timers).
        self.fx=ImpactFeedback();self.cinematics=CinematicDirector()
        self._reactions=['','']
        # Sustained sounds requested by live effects this step (synced by the app; never HP).
        self.loops=set()
        # Round-start entrance presentation clock (e.g. Deokho's airborne insertion).  It only
        # advances during the authority's existing COUNTDOWN and is complete once FIGHT begins;
        # it never delays, extends or replaces the countdown, the round or any timer.
        self.entrance_time=0.;self.entrance_done=False
        # Deokho's commands: each fighter's defence as it stood BEFORE this step's updates (so
        # the result never depends on player-slot order) and this step's controls (the defender
        # answers WRONG ANSWER with its own controls).
        self.guard_snapshot=[False,False];self.command_controls=None
        self.parries=[];self.parried_ids=set()

    # ---- presentation-only hooks (Task 2) --------------------------------
    @property
    def presentation_paused(self):
        """True while the app loop must hold the combat simulation (cut-in or hit-stop)."""
        return self.cinematics.blocking or self.fx.hitstop>0

    def advance_presentation(self,dt):
        """Advance only overlay/particle time. Safe to call while gameplay is frozen.

        A world-freezing sequence (Bellows's construction) also freezes particles and
        shake: only the sequence's own presentation clock moves.
        """
        frozen=self.cinematics.freezes_world
        self.cinematics.advance(dt)
        if not frozen:self.fx.advance(dt)

    def advance_entrance(self,dt):
        """Presentation only: called by the session while the round is in COUNTDOWN.

        Returns the entrance sound cues crossed this frame (fighters may declare
        ``entrance_cues = ((time, sound), ...)``); each plays once per round.
        """
        if self.entrance_done:return []
        before=self.entrance_time;self.entrance_time+=dt
        cues=[]
        for f in self.fighters:
            for at,name in getattr(f,'entrance_cues',()):
                if before<at<=self.entrance_time or (before==0==at):cues.append(name)
        return cues

    def complete_entrance(self):
        self.entrance_done=True

    def take_presentation_sounds(self):
        sounds=self.cinematics.cue_sounds[:];self.cinematics.cue_sounds.clear()
        return sounds

    def register_impact(self,owner,x,y,profile,kind,blocked,direction,clone=False):
        """Called only after apply_impact() accepted a hit: one effect per confirmed hit."""
        tier=impact_tier(kind,profile,blocked,clone)
        attacker=self.fighters[owner]
        self.fx.impact(x,y,tier,direction,kind,getattr(attacker,'character_id',''),
                       None if blocked else 1-owner)
        role=getattr(profile,'cinematic','')
        if role and not blocked and not clone:
            victim=self.fighters[1-owner]
            self.fx.special_contact(victim.x,victim.y-90,attacker.character_id,profile.damage,
                                    role=='final',direction)
            self.sounds.append('cinematic_finish' if role=='final' else 'cinematic_contact')
        return tier

    def clear_abilities(self):
        self.bicycles.clear();self.orbitals.clear();self.words.clear();self.ability_objects.clear();self.resolved_strikes.clear()
        for manager in self.clone_managers.values():
            if hasattr(manager, 'release_lock'): manager.release_lock()
        self.clone_managers.clear();self.demux_effects.clear();self.clone_glitches.clear()
        self.extra_hits.clear();self.ability_impacts.clear();self.sounds.clear()
        self.fx.clear();self.cinematics.clear();self.loops.clear()
        for f in self.fighters:
            if isinstance(f,ProfessorFighter):f.clear_round_effects()

    def synchronize(self,snapshot):
        super().synchronize(snapshot)
        for f,hp in zip(self.fighters,(snapshot.hp1,snapshot.hp2)):
            if isinstance(f,ProfessorFighter):
                f.alive=hp>0
                if not f.alive:f.cancel_ability()
        if snapshot.state != S.FIGHT:self.clear_abilities()

    # ---- delayed KO (see health.py) ------------------------------------------------------
    def set_defeated(self,flags):
        """A player at 0 HP stops acting (its own move is cancelled) but keeps reacting.

        2026-12-02: a lethal hit always knocks the loser down.  A finishing light punch (combo
        hit 1 / 2) only staggers ('hit'), which used to leave the loser standing until the KO
        pose; it is turned into the shared knockdown flight (fall -> lying), so the KO lands
        on the floor.  Scripted holds (carry / combo lock / command hold) are left to finish.
        """
        for index,(f,flag) in enumerate(zip(self.fighters,flags)):
            if flag and not getattr(f,'defeated',False):
                f.defeated=True
                f.attack=''
                if getattr(f,'ability',''):f.cancel_ability()
                if (isinstance(f,ProfessorFighter) and f.reaction in ('','hit')
                        and getattr(f,'carry',None) is None and getattr(f,'combo_lock',None) is None
                        and getattr(f,'command_hold',None) is None):
                    other=self.fighters[1-index]
                    away=1 if f.x>other.x else -1 if f.x<other.x else -f.facing
                    f.reaction,f.reaction_age,f.reaction_duration='fall',0.,KO_FALL_SECONDS
                    f.knock_vx=away*KO_FALL_PUSH
                    f.vy=-KO_FALL_LAUNCH if f.grounded else min(f.vy,-KO_FALL_LAUNCH)
                    f.stun=max(f.stun,KO_FALL_SECONDS);f.moving=0;f.blocking=False

    def ko_settled(self,defeated):
        """True when the finishing move, its cinematic/hit-stop and the loser's reaction are done."""
        if self.cinematics.active is not None or self.fx.hitstop>0:return False
        # Independent ability entities (e.g. Bhutta's shadow clones) finish their attacks first.
        if any(getattr(m,'busy',False) for m in self.clone_managers.values()):return False
        for f,flag in zip(self.fighters,defeated):
            if getattr(f,'ability','') or getattr(f,'attack',''):return False
            if flag and (not f.grounded or getattr(f,'reaction','') in ('hit','fall')
                         or getattr(f,'carry',None) is not None):return False
        return True

    def candidates(self,owner,box,x):
        """Opponent's original and destructible echoes; never friendly targets."""
        target=self.fighters[1-owner]
        choices=[]
        if getattr(target,'hittable',True) and overlaps(box,target.body):
            choices.append(('fighter',target,None))
        manager=self.clone_managers.get(1-owner)
        if manager and manager.active and not getattr(manager,'invulnerable',False):
            for c in manager.living:
                if overlaps(box,c.body):choices.append(('clone',c,manager))
        return sorted(choices,key=lambda entry:abs(entry[1].x-x))

    def hit_clone(self,clone,manager,hit_id):
        if manager.hit(clone,hit_id):
            self.clone_glitches.append((clone.x,clone.y,clone.color,.32))
            self.fx.burst_only(clone.x,clone.y-95,NORMAL,1,'clone',getattr(self.fighters[1-manager.owner],'character_id',''))
            self.sounds.append('digital_hit')

    def apply_impact(self,owner,target,profile,x,direction,blocked=False,clone=False,follow_up=None,category=None):
        """All damage producers use the same immunity/reaction gate before HP or gauge.

        follow_up: optional combo token; only the combo that launched a target may land
        its one scripted airborne follow-up (see ProfessorFighter.can_follow_up).
        """
        follow=follow_up is not None and getattr(target,'can_follow_up',lambda token:False)(follow_up)
        if not getattr(target,'hittable',True) and not follow:return False
        if isinstance(target,ProfessorFighter):
            extra={'follow_up':follow_up} if follow else {}
            # Task 17: the attack class (e.g. 'basic_melee' for punches / kicks / basic combos) for
            # fighters whose ability reacts to it (Junho's Hydro Cyclone); others never see it.
            if category is not None and getattr(target,'accepts_hit_category',False):extra['category']=category
            if not target.receive_hit(direction,blocked=blocked,clone=clone,profile=profile,**extra):return False
        else:
            target.stun=.12 if blocked else profile.hit_seconds
            if not blocked:target.attack=''
        if not clone and not blocked:self.fighters[owner].gain_gauge(profile.gauge_gain)
        return True

    # ---- parry (2026-12-02) ----------------------------------------------------
    def track_guard(self,index,control,dt):
        """Arm a parry on a fresh guard press (rising edge of BLOCK/DOWN); whiffs lock it out."""
        fighter=self.fighters[index]
        down=bool(getattr(control,'mask',0)&(S.BLOCK|S.DOWN))
        age=getattr(fighter,'guard_press_age',1e9)+dt
        lockout=max(0.,getattr(fighter,'parry_lockout',0.)-dt)
        ultimate=self.ultimate_active(1-index)
        if age-dt<=PARRY_WINDOW<age and ultimate:
            lockout=PARRY_WHIFF_LOCKOUT                     # armed press expired unused: a whiff
        if down and not getattr(fighter,'guard_was_down',False):
            if ultimate and age<=PARRY_WINDOW:              # re-pressed while still armed: mashing
                age,lockout=1e9,PARRY_WHIFF_LOCKOUT
            elif lockout<=0:age=0.
        fighter.guard_press_age,fighter.parry_lockout,fighter.guard_was_down=age,lockout,down

    def ultimate_active(self,owner):
        f=self.fighters[owner];spec=getattr(f,'special_spec',None)
        return spec is not None and getattr(f,'ability','')==spec.name

    def parried(self,owner,target,x,hit_id=None):
        """None for a non-ultimate hit (normal guard rules); else True when parried (press consumed)."""
        if not self.ultimate_active(owner):return None
        if getattr(target,'guard_press_age',1e9)>PARRY_WINDOW:return False
        target.guard_press_age=1e9
        if hit_id is not None:
            self.resolved_strikes.add((owner,hit_id));self.parried_ids.add((owner,hit_id))
        if isinstance(target,ProfessorFighter):target.guard_stun=.12   # block-impact pose only
        self.effects.append((x,target.y-95,True,.25))
        self.parries.append([target.x,target.y-185,PARRY_POPUP])
        self.sounds.append('block')
        fx=getattr(self,'fx',None)
        if fx is not None:fx.add_shake(5,.12)
        return True

    def strike(self,owner,box,profile,x,direction,hit_id,unblockable=False):
        """Extension API: an effect supplies geometry, an immutable profile and a unique ID.

        Returns contact consumed. The effect must stop/refrain from retrying on True.
        Invulnerable fighters are not contacts; clones can intercept the effect normally.
        """
        key=(owner,hit_id)
        if key in self.resolved_strikes:return True
        choices=self.candidates(owner,box,x)
        if not choices:return False
        category,target,manager=choices[0]
        if category=='clone':
            self.hit_clone(target,manager,hit_id)
            self.resolved_strikes.add(key)
            return True
        parry=self.parried(owner,target,x,hit_id) if getattr(target,'hittable',True) else None
        if parry:return True
        blocked=(parry is None and not unblockable and (target.blocking or getattr(target,'guard_stun',0)>0)
                 and (x-target.x)*target.facing>=0)
        if not self.apply_impact(owner,target,profile,x,direction,blocked):return False
        self.resolved_strikes.add(key)
        amount=profile.chip if blocked else profile.damage
        self.extra_hits.append(DamageEvent(0,amount) if owner==0 else DamageEvent(amount,0))
        if profile.reaction==Reaction.HIT or blocked:
            self.effects.append((x,target.y-95,blocked,.25))
        else:self.ability_impacts.append((x,target.y-75,'skill',.35))
        self.register_impact(owner,x,target.y-(95 if profile.reaction==Reaction.HIT or blocked else 80),
                             profile,'',blocked,direction)
        self.sounds.append('block' if blocked else 'hit')
        return True

    def combo_strike(self,owner,target,profile,x,direction,hit_id,follow_up=None,launch_token=None,carry=None):
        """Hit one known target as part of a scripted combo (e.g. a launch then a spike).

        Same gates and bookkeeping as strike(): protection/invulnerability, guard direction,
        one damage event per unique hit_id, gauge, impact effect.  launch_token marks a
        launched target for this combo's single follow-up; carry scripts its knockback
        flight (never applied to anchored targets such as the training dummy).
        Returns 'hit', 'blocked' or None.
        """
        key=(owner,hit_id)
        if key in self.resolved_strikes:return None
        follow=follow_up is not None and getattr(target,'can_follow_up',lambda token:False)(follow_up)
        if not follow and not getattr(target,'hittable',True):return None
        parry=self.parried(owner,target,x,hit_id)
        if parry:return 'blocked'
        blocked=(parry is None and not follow and (target.blocking or getattr(target,'guard_stun',0)>0)
                 and (x-target.x)*target.facing>=0)
        if not self.apply_impact(owner,target,profile,x,direction,blocked,follow_up=follow_up if follow else None):
            return None
        self.resolved_strikes.add(key)
        amount=profile.chip if blocked else profile.damage
        self.extra_hits.append(DamageEvent(0,amount) if owner==0 else DamageEvent(amount,0))
        if not blocked and getattr(target,'reaction','')=='fall':
            if launch_token is not None:target.juggle_token=launch_token
            if carry is not None and not getattr(target,'body_anchored',False):target.carry=carry
        self.register_impact(owner,x,target.y-90,profile,'combo',blocked,direction)
        self.sounds.append('block' if blocked else 'hit')
        return 'blocked' if blocked else 'hit'

    def zone_strike(self,owner,box,profile,x,hit_id,follow_up=None):
        """An overhead area attack (Benoit's orbital beams): one damage event per hit_id.

        Every opponent clone inside the box is destroyed; the opponent is damaged only if its body
        overlaps the box and it is hittable now (protection / invulnerability / an ongoing hit
        reaction are respected).  Guarding works from either side (an overhead beam), for chip
        damage only.  Returns 'hit', 'blocked' or None (no contact yet).
        """
        key=(owner,hit_id)
        if key in self.resolved_strikes:return None
        manager=self.clone_managers.get(1-owner)
        if manager and manager.active:
            for c in manager.living:
                if overlaps(box,c.body):self.hit_clone(c,manager,hit_id)
        target=self.fighters[1-owner]
        # Task 17: follow_up lets a confirmed cast's later strike land on its combo-locked target.
        follow=follow_up is not None and getattr(target,'can_follow_up',lambda token:False)(follow_up)
        if not (getattr(target,'hittable',True) or follow) or not overlaps(box,target.body):return None
        parry=self.parried(owner,target,target.x,hit_id)
        if parry:return 'blocked'
        blocked=parry is None and (target.blocking or getattr(target,'guard_stun',0)>0) and not follow
        direction=1 if target.x>=x else -1
        if not self.apply_impact(owner,target,profile,x,direction,blocked,follow_up=follow_up if follow else None):return None
        self.resolved_strikes.add(key)
        amount=profile.chip if blocked else profile.damage
        self.extra_hits.append(DamageEvent(0,amount) if owner==0 else DamageEvent(amount,0))
        self.effects.append((target.x,target.y-95,blocked,.25))
        self.register_impact(owner,target.x,target.y-90,profile,'special',blocked,direction)
        self.sounds.append('block' if blocked else 'laser_hit')
        return 'blocked' if blocked else 'hit'

    def handle_reaction_event(self,index,fighter,event):
        """Presentation for events reported by a fighter's reaction (e.g. a wall splat)."""
        if event[0]=='wall_impact':
            _,x,y,side,attacker,enhanced=event
            self.fx.sprite_event('wall',x,y,side,attacker,enhanced)
            self.fx.add_shake(12 if enhanced else 9,.3)
            self.sounds.append('wall')

    def add_effect(self,effect):
        """Effect contract: owner, expired, update(arena,dt), optional requires_cast_id."""
        self.ability_objects.append(effect)

    def advance_extra_effects(self,dt):
        for effect in list(self.ability_objects):
            caster=self.fighters[effect.owner]
            cast_id=getattr(effect,'requires_cast_id',None)
            if not caster.alive or (cast_id is not None and (not caster.ability or caster.attack_id!=cast_id)):
                self.ability_objects.remove(effect);continue
            effect.update(self,dt)
        self.ability_objects=[e for e in self.ability_objects if not e.expired]

    def damage_fighter(self,owner,target,kind,code,x,direction,clone=False):
        blocked=code in (3,4,SKILL_BLOCKED,LASER_BLOCKED,CODE_BLOCKED,CLONE_BLOCKED)
        profile=DEFAULT_PROFILES[kind]
        if not self.apply_impact(owner,target,profile,x,direction,blocked,clone):return False
        self.extra_hits.append((0,code) if owner==0 else (code,0))
        if profile.reaction==Reaction.HIT or blocked:
            self.effects.append((x,target.y-95,blocked,.25))
        else:self.ability_impacts.append((x,target.y-75,kind,.35))
        self.register_impact(owner,x,target.y-(95 if profile.reaction==Reaction.HIT or blocked else 80),
                             profile,kind,blocked,direction,clone)
        self.sounds.append('block' if blocked else 'laser_hit' if kind=='special' else 'digital_hit' if kind=='code' else 'bike_hit')
        return True

    def projectile_contact(self,projectile,box,kind,normal_code,blocked_code,hit_id,clone=False):
        choices=self.candidates(projectile.owner,box,projectile.x)
        if not choices:return False
        category,target,manager=choices[0]
        if category=='clone':self.hit_clone(target,manager,hit_id)
        else:
            if clone and self.clone_hit_ready[1-projectile.owner]>0:return False
            blocked=(target.blocking or getattr(target,'guard_stun',0)>0) and (projectile.x-target.x)*target.facing>=0
            self.damage_fighter(projectile.owner,target,kind,blocked_code if blocked else normal_code,
                                projectile.x,projectile.direction,clone)
            if clone:self.clone_hit_ready[1-projectile.owner]=BHUTTA_CLONE_HIT_INTERVAL
        return True

    def bicycle_contact(self,bike):
        """Benoit's bicycle passes through: one damage event per bicycle, then it keeps rolling.

        Clones each take this bicycle's unique ID once (hit_clone ignores repeats), and the
        original opponent is damaged at most once (bike.hit_fighter) however long they overlap.
        """
        hit_id=(bike.owner,'bike',bike.attack_id)
        for category,target,manager in self.candidates(bike.owner,bike.body,bike.x):
            if category=='clone':
                self.hit_clone(target,manager,hit_id);continue
            if bike.hit_fighter:continue
            blocked=(target.blocking or getattr(target,'guard_stun',0)>0) and (bike.x-target.x)*target.facing>=0
            if self.damage_fighter(bike.owner,target,'skill',SKILL_BLOCKED if blocked else SKILL_HIT,
                                   bike.x,bike.direction):
                bike.hit_fighter=True
                if not blocked:self.bicycle_impact(bike,target)

    def bicycle_impact(self,bike,target):
        """Extra presentation for a clean bicycle hit (no HP, timing or hitbox change)."""
        fx=self.fx
        fx.add_shake(9,.26)
        fx.hitstop=min(.1,max(fx.hitstop,.075))
        if 90>=fx.flash:fx.flash,fx.flash_left,fx.flash_tier=90,.09,'skill'
        x,y=target.x-bike.direction*18,target.y-70
        fx.sprite_event('bike_hit',x,y,bike.direction,'professor_benoit').life=.32
        for i in range(10):                                          # sparks
            a=(i/10)*3.1416+.2
            fx.add_debris(x,y,bike.direction*(160+60*(i%4))+(i-5)*24,-260-40*(i%3),
                          (255,220,120) if i%2 else (255,255,235),3,life=.45+.05*(i%3))
        for i in range(8):                                           # floor dust
            fx.add_debris(target.x-bike.direction*(10+i*6),S.FLOOR-4,bike.direction*(90+30*i)*(.5 if i%2 else 1),
                          -60-25*(i%3),(176,170,160),4,life=.6+.05*i)

    def advance_clones(self,dt):
        for owner,manager in list(self.clone_managers.items()):
            f=self.fighters[owner]
            # Independent clones (own state, motion and hits) update themselves; the old
            # echo interface only advanced time from the original fighter.
            if hasattr(manager,'update'):manager.update(self,dt)
            else:manager.advance(dt,f)
            if not f.alive or not manager.active:
                if hasattr(manager, 'release_lock'): manager.release_lock()
                for c in manager.living:self.clone_glitches.append((c.x,c.y,c.color,.35))
                del self.clone_managers[owner]
                f.special_locked=False;f.clones_spawned=False

    def step(self,dt,controls,snapshot):
        self.synchronize(snapshot)
        self.extra_hits=[];self.sounds=[];self.loops=set()
        if snapshot.state!=S.FIGHT:return (0,0)
        self.advance_presentation(dt)
        self.effects=[(x,y,b,t-dt) for x,y,b,t in self.effects if t>dt]
        self.ability_impacts=[(x,y,k,t-dt) for x,y,k,t in self.ability_impacts if t>dt]
        self.clone_glitches=[(x,y,c,t-dt) for x,y,c,t in self.clone_glitches if t>dt]
        self.demux_effects=[(o,x,d,t+dt) for o,x,d,t in self.demux_effects
                            if t<1.05 or (o in self.clone_managers and self.clone_managers[o].active)]
        self.clone_hit_ready=[max(0,t-dt) for t in self.clone_hit_ready]
        a,b=self.fighters
        self.parries=[[x,y,t-dt] for x,y,t in self.parries if t>dt]
        for index,control in enumerate(controls[:2]):self.track_guard(index,control,dt)
        # 2026-12-02: the Benoit / Fatemeh ultimate slow (x0.65 / x0.8) was removed again; the
        # parry system above replaces 'guaranteed' ultimates.
        audio_before=[(getattr(f,'attack_id',0), getattr(f,'grounded',False),
                       getattr(f,'skill_cooldown',0), getattr(f,'special_gauge',0),
                       getattr(f,'reaction','')) for f in self.fighters]
        self._reactions=[getattr(f,'reaction','') for f in self.fighters]
        self.guard_snapshot=[bool(getattr(f,'blocking',False) or getattr(f,'guard_stun',0)>0) for f in self.fighters]
        self.command_controls=controls
        a.update(dt,controls[0],b);b.update(dt,controls[1],a)
        for index,f in enumerate(self.fighters):
            old_id, grounded, cooldown, gauge, reaction = audio_before[index]
            if getattr(f,'attack_id',0) != old_id:
                if getattr(f,'attack','') in getattr(f,'normal_attacks',{}):
                    self.sounds.append('attack_swing')
                elif getattr(getattr(f,'ability_spec',None),'category','') == 'special':
                    self.sounds.append('special_0')
            if grounded and not getattr(f,'grounded',False) and getattr(f,'vy',0)<0:
                self.sounds.append('jump_0')
            if not grounded and getattr(f,'grounded',False):
                self.sounds.append('knockdown_0' if reaction in ('fall','down') else 'land_0')
            if cooldown > 0 and getattr(f,'skill_cooldown',0) == 0:
                self.sounds.append('cooldown_0')
            # Validated special activation -> one cut-in (the cast itself is untouched).
            if isinstance(f,ProfessorFighter):self.cinematics.observe(index,f)
            if getattr(f,'ability','')=='muscle':
                self.fx.add_shake(min(5, f.ability_age*4), .08)
            if self._reactions[index]=='fall' and getattr(f,'reaction','')=='down':
                self.fx.landed(index,f.x,S.FLOOR)
            events=getattr(f,'reaction_events',None)
            if events:
                for event in events:self.handle_reaction_event(index,f,event)
                events.clear()
        # A protected cast cannot be displaced by the opponent's body either.
        if (not getattr(a,'reaction','') and not getattr(b,'reaction','')
                and not getattr(a,'ignores_body_collision',False)
                and not getattr(b,'ignores_body_collision',False) and overlaps(a.body,b.body)):
            direction=1 if b.x>=a.x else -1
            overlap=S.BODY_W-abs(a.x-b.x)
            anchored_a=getattr(a,'body_anchored',False);anchored_b=getattr(b,'body_anchored',False)
            if anchored_a and not anchored_b:b.x=max(48,min(S.WIDTH-48,b.x+direction*overlap))
            elif anchored_b and not anchored_a:a.x=max(48,min(S.WIDTH-48,a.x-direction*overlap))
            elif not anchored_a and not anchored_b:
                a.x-=direction*overlap/2;b.x+=direction*overlap/2
                shift=max(0,48-min(a.x,b.x))-max(0,max(a.x,b.x)-(S.WIDTH-48))
                a.x+=shift;b.x+=shift
        self.advance_clones(dt)
        hits=[0,0];reactions=[]
        # Gather both originals' hits before reactions, preserving simultaneous trades.
        for owner,f in enumerate(self.fighters):
            if not f.active:continue
            choices=self.candidates(owner,f.hitbox,f.x)
            if not choices:continue
            category,target,manager=choices[0]
            f.struck=True
            uid=(owner,'melee',f.attack_id)
            if category=='clone':self.hit_clone(target,manager,uid);continue
            blocked=(target.blocking or getattr(target,'guard_stun',0)>0) and (f.x-target.x)*target.facing>0
            profile=f.normal_hit_profile
            code=S.ATTACKS[f.attack][4]+(2 if blocked else 0) if f.attack in S.ATTACKS else None
            # Custom normal damage can use the amount event without changing UART codes.
            if code is not None and DAMAGE[code]!=(profile.chip if blocked else profile.damage):code=None
            reactions.append((owner,target,profile,blocked,f.facing,code,(f.x+target.x)/2,f.attack))
        for owner,target,profile,blocked,direction,code,x,attack in reactions:
            landed=self.apply_impact(owner,target,profile,x,direction,blocked,category=BASIC_MELEE)
            # Optional per-character hook (Bhutta's hit-confirmed combo); presentation-neutral.
            note=getattr(self.fighters[owner],'note_normal_result',None)
            if note:note('blocked' if landed and blocked else 'hit' if landed else 'none')
            if not landed:continue
            # Record each confirmed melee collision separately, including simultaneous trades.
            kick = attack in ('kick', 'kick_single', 'kick_finisher', 'roundhouse')
            self.sounds.append('block' if blocked else 'kick_hit' if kick else 'punch_hit')
            if code is not None:hits[1-owner]=code
            else:
                amount=profile.chip if blocked else profile.damage
                self.extra_hits.append(DamageEvent(0,amount) if owner==0 else DamageEvent(amount,0))
            self.effects.append((x,target.y-95,blocked,.25))
            self.register_impact(owner,x,target.y-95,profile,'melee',blocked,direction)
        for owner,f in enumerate(self.fighters):
            if not isinstance(f,ProfessorFighter):continue
            requests=f.spawn_requests[:];f.spawn_requests.clear()
            for event,uid,x,direction in requests:f.spawn_effect(self,owner,event,uid,x,direction)
        # Clones replay the original's active attack window, independent of its struck flag.
        for owner,manager in self.clone_managers.items():
            f=self.fighters[owner]
            if not getattr(manager,'replays_attacks',True):continue
            if not f.attack or f.reaction or f.stun:continue
            timing=f.normal_attacks[f.attack]
            if not timing.startup<=f.age<timing.startup+timing.active:continue
            for c in manager.living:
                uid=(owner,'clone',manager.cast_id,c.slot,f.attack_id)
                if uid in c.dealt:continue
                box=f.hitbox;box=(box[0]+c.x-f.x,box[1]+c.y-f.y,box[2],box[3])
                choices=self.candidates(owner,box,c.x)
                if not choices:continue
                category,target,other=choices[0]
                if category=='clone':self.hit_clone(target,other,uid)
                else:
                    if self.clone_hit_ready[1-owner]>0:continue
                    blocked=(target.blocking or getattr(target,'guard_stun',0)>0) and (c.x-target.x)*target.facing>0
                    code=CLONE_BLOCKED if blocked else CLONE_PUNCH if f.attack=='punch' else CLONE_KICK
                    self.damage_fighter(owner,target,f.attack,code,c.x,f.facing,True)
                    self.clone_hit_ready[1-owner]=BHUTTA_CLONE_HIT_INTERVAL
                c.dealt.add(uid)
        for bike in self.bicycles:
            if not self.fighters[bike.owner].alive:bike.consumed=True;continue
            bike.advance(dt)
            if bike.active and not bike.expired:self.bicycle_contact(bike)
        self.bicycles=[b for b in self.bicycles if not b.expired]
        for word in self.words:
            if not self.fighters[word.owner].alive:word.consumed=True;continue
            if word.clone:
                manager=self.clone_managers.get(word.owner)
                if not manager or manager.cast_id!=word.attack_id[2] or not manager.clones[word.attack_id[3]].alive:
                    word.consumed=True;continue
            word.advance(dt)
            if not word.expired:
                word.consumed=self.projectile_contact(word,word.body,'code',CLONE_CODE if word.clone else CODE_HIT,
                    CLONE_BLOCKED if word.clone else CODE_BLOCKED,word.attack_id,word.clone)
        self.words=[w for w in self.words if not w.expired]
        # Benoit's Triple Orbital Strike satellites (benoit.TripleOrbitalStrike): each schedules its
        # own three locked strikes and resolves them through zone_strike().
        for beam in self.orbitals:beam.update(self,dt)
        self.orbitals=[b for b in self.orbitals if not b.expired]
        self.advance_extra_effects(dt)
        return tuple(hits)

class AbilityCPU(ComputerOpponent):
    def decide(self,arena,snapshot,dt=S.STEP):
        base=super().decide(arena,snapshot,dt)
        if snapshot.state!=S.FIGHT or not snapshot.hp1 or not snapshot.hp2:return base
        player,cpu=arena.fighters
        hold=getattr(cpu,'command_hold',None)
        if hold is not None:
            # Held by Deokho's command: answer WRONG ANSWER through ordinary controls (or wait).
            answer=getattr(hold,'cpu_controls',None)
            return answer(arena) if answer else ActionControls()
        if isinstance(cpu,ProfessorFighter) and cpu.ability:
            return cpu.cast_controls(arena,1,player)
        for beam in arena.orbitals:
            zone=beam.threat() if beam.owner==0 else None
            if zone and zone[0]-S.BODY_W/2-6<cpu.x<zone[1]+S.BODY_W/2+6 and not cpu.stun:
                # Walk out of a locked warning zone (toward the side with more room).
                centre=(zone[0]+zone[1])/2
                go_left=cpu.x<centre
                if go_left and zone[0]-S.BODY_W<48:go_left=False
                elif not go_left and zone[1]+S.BODY_W>S.WIDTH-48:go_left=True
                return ActionControls(S.LEFT if go_left else S.RIGHT)
        if not isinstance(cpu,ProfessorFighter) or not cpu.can_act:return base
        # Optional per-character strategy (positioning help); it must still go through
        # the fighter's normal eligibility checks when it requests an ability.
        strategy=getattr(cpu,'cpu_strategy',None)
        if strategy:
            planned=strategy(arena,1,player)
            if planned is not None:return planned
        manager=arena.clone_managers.get(0)
        if (manager and not getattr(manager,'invulnerable',False)
                and any(abs(c.x-cpu.x)<125 for c in manager.living) and self.cooldown==0):
            self.cooldown=.6
            return ActionControls(punch=True)
        if not getattr(player,'hittable',True) and not getattr(player,'protected_casting',False):
            return ActionControls()
        distance=abs(player.x-cpu.x)
        if cpu.special_spec and cpu.special_gauge>=cpu.special_spec.gauge_cost and distance>140 and cpu.ability_available(cpu.special_spec):
            return ActionControls(special=True)
        low,high=getattr(cpu,'cpu_skill_distance',(170,650))
        if cpu.skill_spec and cpu.skill_cooldown<=0 and cpu.ability_available(cpu.skill_spec) and low<distance<high and player.grounded:
            return ActionControls(skill=True)
        return base
