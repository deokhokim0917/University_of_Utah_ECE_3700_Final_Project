"""Shared movement, hit reactions, timed casts and protection for all professors."""
from common.fighter import Fighter
from common.input_manager import Controls
from common.settings import FLOOR,WIDTH,GRAVITY,BLOCK,DOWN,LEFT,RIGHT,SPEED,BODY_W
from .actions import ActionControls
from .combat_rules import (MOVEMENT,STANDING_HEIGHT,KNOCKDOWN_FLOOR_SECONDS,GET_UP_SECONDS,
    WAKE_INVULNERABLE_SECONDS,TAKEN_HIT_GAUGE_GAIN,SPECIAL_GAUGE_MAX,
    CombatState,Reaction,NORMAL_ATTACKS,DEFAULT_PROFILES)

class ProfessorFighter(Fighter):
    skill_spec=None
    special_spec=None
    skill_label='SKILL'
    getup_frames=(8,0)
    normal_attacks=NORMAL_ATTACKS
    movement=MOVEMENT
    # Walk-speed multiplier (1.0 for every existing professor; a form/buff may override).
    speed_scale=1.0

    def __init__(self,x,facing):
        super().__init__(x,facing)
        self.reaction='';self.reaction_age=0.;self.reaction_duration=0.
        self.knock_vx=0.;self.invulnerable=0.;self.guard_stun=0.
        self.alive=True;self.crouching=False
        self.skill_cooldown=0.;self.special_gauge=0
        self.ability='';self.ability_age=0.;self.ability_spec=None
        self.ability_direction=facing;self.ability_origin=x;self.ability_floor=self.y
        self.attack_id=0;self.spawn_requests=[];self._cast_events=set()
        self._skill_down=self._special_down=False
        # Optional combo hooks (unused unless an ability sets them):
        # juggle_token lets the *same* combo land one scripted follow-up while airborne;
        # carry scripts the airborne knockback path; reaction_events report e.g. wall hits.
        self.juggle_token=None;self.carry=None;self.reaction_events=[]
        # Task 17: a confirmed multi-hit ultimate (Benoit's orbital strikes) holds its target in
        # hitstun under this token; only that cast's remaining strikes may connect.
        self.combo_lock=None
        # Deokho's commands (deokho_commands.py): while set, hold(self,dt) replaces this fighter's
        # own update (no move/jump/guard/attack/cast).  None for all ordinary play.
        self.command_hold=None
        # KO pending (health.py): at 0 HP, still physically reacting, never acting again.
        self.defeated=False

    @property
    def protected_casting(self):
        return bool(self.alive and self.ability_spec and
                    self.ability_age+1e-9<self.ability_spec.protected_until)

    @property
    def body_anchored(self):
        return bool(self.ability_spec and self.ability_spec.anchor_body)

    @property
    def hittable(self):
        return self.alive and not self.protected_casting and not self.reaction and self.invulnerable<=0

    @property
    def state(self):
        if not self.alive:return CombatState.DEFEATED
        if self.reaction:return CombatState(self.reaction)
        if self.ability_spec:
            if self.ability_spec.category=='special' and self.ability_age>=self.ability_spec.execution_start:
                return CombatState.SPECIAL_EXECUTION
            return CombatState.PROTECTED_CASTING if self.protected_casting else CombatState.CASTING
        if self.attack:return CombatState.ATTACKING
        if not self.grounded:return CombatState.JUMPING
        return CombatState.WALKING if self.moving else CombatState.IDLE

    @property
    def can_act(self):
        return self.alive and not self.defeated and not self.reaction and self.grounded and not self.stun and not self.attack and not self.ability and not self.blocking

    @property
    def active(self):
        if not self.alive or self.reaction or self.ability or not self.attack or self.struck:return False
        spec=self.normal_attacks[self.attack]
        return spec.startup<=self.age<spec.startup+spec.active

    @property
    def normal_hit_profile(self):
        return self.normal_attacks[self.attack].profile

    @property
    def hitbox(self):
        reach=self.normal_attacks[self.attack].reach if self.attack else 0
        x=self.x+BODY_W/2 if self.facing==1 else self.x-BODY_W/2-reach
        return (x,self.y-113,reach,55)

    def normal_attack_frame(self):
        spec=self.normal_attacks[self.attack]
        phase=0 if self.age<spec.startup else 1 if self.age<spec.startup+spec.active else 2
        return spec.frames[phase]

    def gain_gauge(self,amount):
        self.special_gauge=min(SPECIAL_GAUGE_MAX,self.special_gauge+amount)

    def reward(self,kind,blocked=False):
        if not blocked:self.gain_gauge(DEFAULT_PROFILES.get(kind,DEFAULT_PROFILES['punch']).gauge_gain)

    def ability_available(self,spec):
        return True

    def begin_ability(self,spec,opponent):
        if not spec or not self.can_act or not self.ability_available(spec):return False
        if spec.category=='skill' and self.skill_cooldown>0:return False
        if self.special_gauge<spec.gauge_cost:return False
        self.facing=1 if opponent.x>=self.x else -1
        self.ability_spec=spec;self.ability=spec.name;self.ability_age=0.
        self.ability_direction=self.facing;self.ability_origin=self.x;self.ability_floor=self.y
        self.attack_id+=1;self._cast_events.clear()
        self.special_gauge-=spec.gauge_cost
        if spec.category=='skill':self.skill_cooldown=spec.cooldown
        self.attack='';self.moving=0;self.blocking=False;self.crouching=False
        self.on_ability_begin(spec)
        self._emit_cast_events()
        return True

    def _emit_cast_events(self):
        for i,(time,event) in enumerate(self.ability_spec.events):
            if i not in self._cast_events and self.ability_age+1e-9>=time:
                self._cast_events.add(i)
                self.spawn_requests.append((event,self.attack_id,self.x,self.ability_direction))

    def finish_ability(self,cancelled=False):
        spec=self.ability_spec
        self.ability='';self.ability_age=0.;self.ability_spec=None
        self._cast_events.clear()
        if cancelled:self.spawn_requests.clear()
        if spec:self.on_ability_end(spec,cancelled)

    def cancel_ability(self):
        # Forced cancellation is reserved for death/reset, or an accepted vulnerable hit.
        self.finish_ability(cancelled=True)

    def on_ability_begin(self,spec):pass
    def on_ability_end(self,spec,cancelled):pass
    def update_cast(self,dt,control,opponent):pass
    def clear_round_effects(self):
        self.cancel_ability()
        # Never carry a scripted flight/pin or combo token across rounds or scene exits.
        self.carry=None;self.juggle_token=None;self.defeated=False;self.combo_lock=None
        self.command_hold=None
    def ability_frame(self):return 21
    def cast_controls(self,arena,owner,opponent):return ActionControls()

    def spawn_effect(self,arena,owner,event,uid,x,direction):
        raise ValueError(f'No effect handler for {event!r}')

    def can_follow_up(self,token):
        """A launched fighter accepts only the scripted follow-up of the combo that launched it."""
        if token is not None and self.alive and token==getattr(self,'combo_lock',None) and self.reaction:
            return True                                   # Task 17: a confirmed ultimate's next strike
        return token is not None and self.alive and self.reaction=='fall' and token==self.juggle_token

    def receive_hit(self,direction,kind='punch',blocked=False,clone=False,profile=None,follow_up=None):
        # This is also a guard for direct/custom effect calls, not just arena collision.
        if not self.hittable and not self.can_follow_up(follow_up):return False
        profile=profile or DEFAULT_PROFILES.get(kind,DEFAULT_PROFILES['punch'])
        if blocked:
            self.guard_stun=.12;self.stun=max(self.stun,.12)
            self.x=max(48,min(WIDTH-48,self.x+direction*7))
            return True
        if not clone:self.gain_gauge(TAKEN_HIT_GAUGE_GAIN)
        if profile.reaction==Reaction.NONE:return True
        self.guard_stun=0;self.attack='';self.moving=0;self.blocking=False
        self.cancel_ability()
        self.reaction_age=0.;self.reaction_duration=profile.hit_seconds
        self.knock_vx=direction*profile.push_speed*(.65 if clone else 1)
        self.reaction='fall' if profile.reaction==Reaction.KNOCKDOWN else 'hit'
        if self.reaction=='fall':
            self.vy=-profile.launch_speed if self.grounded else min(self.vy,-profile.launch_speed)
        # Normal hits leave grounded fighters upright; airborne hits keep their trajectory.
        self.stun=profile.hit_seconds
        return True

    def advance_reaction(self,dt):
        self.invulnerable=max(0,self.invulnerable-dt)
        self.guard_stun=max(0,self.guard_stun-dt)
        if not self.reaction:return False
        self.anim_time+=dt;self.reaction_age+=dt
        self.attack='';self.moving=0;self.blocking=False
        self.stun=max(.001,self.stun-dt)
        if self.reaction=='fall' and self.carry is not None:
            # Scripted flight (e.g. a spike into the wall); ordinary physics resume after it.
            done=self.carry.advance(self,dt)
            self.x=max(48,min(WIDTH-48,self.x))
            if not done:return True
            self.carry=None
        if self.reaction in ('hit','fall'):
            self.x=max(48,min(WIDTH-48,self.x+self.knock_vx*dt))
            self.knock_vx*=max(0,1-6*dt if self.reaction=='hit' else 1-3.2*dt)
            self.vy+=GRAVITY*dt;self.y+=self.vy*dt
            if self.y>=FLOOR:
                self.y=FLOOR;self.vy=0
                if self.reaction=='fall':
                    self.knock_vx=0;self.reaction='down';self.reaction_age=0
                    self.juggle_token=None;self.carry=None
            if self.reaction=='hit' and self.reaction_age+1e-9>=self.reaction_duration:
                self.reaction='';self.reaction_age=0;self.stun=0;self.knock_vx=0
        elif self.reaction=='down' and self.reaction_age+1e-9>=KNOCKDOWN_FLOOR_SECONDS:
            self.reaction='getup';self.reaction_age=0
        elif self.reaction=='getup' and self.reaction_age+1e-9>=GET_UP_SECONDS:
            self.reaction='';self.reaction_age=0;self.stun=0
            self.invulnerable=WAKE_INVULNERABLE_SECONDS
        return True

    def _movement(self,dt,control,opponent):
        # Preserve the original movement equations; timing/reach now come from this
        # character's normal-attack data instead of mutating shared game-mode constants.
        self.anim_time+=dt;self.stun=max(0,self.stun-dt)
        if self.attack:
            self.age+=dt
            if self.age+1e-9>=self.normal_attacks[self.attack].duration:self.attack=''
        if not self.attack:self.facing=1 if opponent.x>=self.x else -1
        self.blocking=bool(control.mask&(BLOCK|DOWN)) and self.grounded and not self.attack and not self.stun
        direction=int(bool(control.mask&RIGHT))-int(bool(control.mask&LEFT))
        self.moving=0 if self.stun or self.blocking else direction
        self.x=max(48,min(WIDTH-48,self.x+self.moving*SPEED*self.speed_scale*getattr(self,'ultimate_slow',1.0)*dt*(.5 if self.attack else 1)))
        if control.jump and self.grounded and not self.stun and not self.blocking and not self.attack:
            self.vy=-self.movement.jump_speed
        self.vy+=GRAVITY*dt;self.y+=self.vy*dt
        if self.y>=FLOOR:self.y=FLOOR;self.vy=0
        if not self.stun and not self.blocking and not self.attack and (control.punch or control.kick):
            self.attack='punch' if control.punch else 'kick'
            self.age=0.;self.struck=False;self.attack_id+=1

    def update(self,dt,control,opponent):
        if self.defeated:control=ActionControls()
        self.skill_cooldown=max(0,self.skill_cooldown-dt)
        if self.skill_cooldown<1e-9:self.skill_cooldown=0.
        skill,special=bool(getattr(control,'skill',False)),bool(getattr(control,'special',False))
        skill_edge,special_edge=skill and not self._skill_down,special and not self._special_down
        self._skill_down,self._special_down=skill,special
        if not self.alive:
            self.cancel_ability()
            # A KO in mid-air (e.g. during a knockback flight) still drops to the floor.
            self.carry=None;self.juggle_token=None;self.combo_lock=None;self.command_hold=None
            if not self.grounded:
                self.vy+=GRAVITY*dt;self.y=min(FLOOR,self.y+self.vy*dt)
                if self.y>=FLOOR:self.vy=0
            return
        hold=getattr(self,'command_hold',None)
        if hold is not None:
            if hold.hold(self,dt):return          # held by an opponent's command
            self.command_hold=None
        if self.advance_reaction(dt):return
        if self.ability_spec:
            # Only this fighter is committed; the opponent keeps its normal update.
            self.ability_age=min(self.ability_spec.duration,self.ability_age+dt)
            self.update_cast(dt,control,opponent)
            self._emit_cast_events()
            done=self.ability_age+1e-9>=self.ability_spec.duration
            self._movement(dt,Controls(),opponent)
            self.facing=self.ability_direction
            if self.body_anchored:
                self.x=self.ability_origin;self.y=self.ability_floor;self.vy=0
            if done:self.finish_ability()
            # Inputs in the completion frame are consumed, not buffered into normal attacks.
            return
        self.crouching=bool(control.mask&DOWN) and self.grounded
        self.blocking=bool(control.mask&(BLOCK|DOWN)) and self.grounded and not self.stun and not self.attack
        started=False
        if special_edge:started=self.begin_ability(self.special_spec,opponent)
        if not started and skill_edge:started=self.begin_ability(self.skill_spec,opponent)
        self._movement(dt,Controls() if started else control,opponent)
        if started:self.facing=self.ability_direction
