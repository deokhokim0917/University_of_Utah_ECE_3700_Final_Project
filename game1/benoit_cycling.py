"""Benoit's basic skill: three cycling passes, then a harmless ride home.

The route is locked on activation. The rider is protected until the ride ends;
damage uses the arena's existing guard and immunity checks.
"""
from common.settings import FLOOR, WIDTH
from .combat_rules import AttackProfile, Reaction

MOUNT = .14
TURN = .10
DISMOUNT = .14
SPEED = 1120.0
OVERSHOOT = 125.0
EDGE = 112.0
MAX_DURATION = 4.0
PROFILES = (
    AttackProfile(6,2,Reaction.HIT,hit_seconds=.09,push_speed=35,gauge_gain=6,impact='normal'),
    AttackProfile(6,0,Reaction.HIT,hit_seconds=.18,push_speed=35,gauge_gain=6,impact='normal'),
    AttackProfile(8,2,Reaction.KNOCKDOWN,hit_seconds=.32,push_speed=230,launch_speed=230,
                  gauge_gain=8,impact='skill'),
)


class BicycleRide:
    def __init__(self, caster, owner, cast_id, target_x):
        self.caster, self.owner, self.cast_id = caster, owner, cast_id
        self.requires_cast_id = cast_id
        self.origin = float(caster.ability_origin)
        self.direction = caster.ability_direction
        d = self.direction
        clamp = lambda x: max(EDGE,min(WIDTH-EDGE,x))
        far=clamp(target_x+d*OVERSHOOT)
        near=clamp(far-d*OVERSHOOT*2)
        self.points = (self.origin,far,near,far,self.origin)
        self.legs=[]
        now=MOUNT
        for index,(a,b) in enumerate(zip(self.points,self.points[1:])):
            duration=max(.06,abs(b-a)/SPEED)
            self.legs.append((now,now+duration,a,b))
            now+=duration+(TURN if index<3 else 0)
        self.end=now+DISMOUNT
        self.age=0.0
        self.x=self.previous_x=self.origin
        self.distance=0.0
        self.leg=-1
        self.turning=False
        self.results={}
        self.skids=set()

    @property
    def expired(self):
        return self.caster.ability!='bicycle' or self.caster.attack_id!=self.cast_id or not self.caster.alive

    def pose(self,t):
        """Exact path sampling keeps return position independent of frame size."""
        self.previous_x=self.x
        self.age=t
        self.turning=False
        self.leg=-1
        self.x=self.origin
        for i,(start,end,a,b) in enumerate(self.legs):
            if t<start:
                if i:
                    self.x=a; self.leg=i-1; self.turning=True
                    self.direction=1 if a>=self.legs[i-1][2] else -1
                break
            if t<=end:
                self.leg=i
                self.x=a+(b-a)*min(1,(t-start)/(end-start))
                self.direction=1 if b>=a else -1
                break
            self.x=b
            self.leg=i
        self.distance+=abs(self.x-self.previous_x)
        self.caster.x=self.x
        self.caster.y=FLOOR
        self.caster.vy=0
        self.caster.ability_direction=self.direction
        self.caster.facing=self.direction

    def update(self,arena,dt):
        if self.expired:
            return
        for i,(_,end,_,_) in enumerate(self.legs[:3]):
            if self.age>=end and i not in self.skids:
                self.skids.add(i)
                arena.sounds.append('benoit_skid')
                arena.fx.sprite_event('cycling_skid',self.x,FLOOR,self.direction,'professor_benoit').life=.30
        if self.leg not in (0,1,2) or self.turning or self.leg in self.results:
            return
        start,end,a,b=self.legs[self.leg]
        if not start<=self.age<=end:
            return
        # Swept contact strip at the front wheel. A fast frame cannot tunnel through.
        left=min(self.previous_x,self.x)-62
        right=max(self.previous_x,self.x)+62
        box=(left,FLOOR-92,right-left,92)
        target=arena.fighters[1-self.owner]
        from common.fighter import overlaps
        if not overlaps(box,target.body):
            return
        # Keep the incoming side for guard evaluation even when this frame crosses centre.
        contact=target.x-self.direction*30
        before=len(arena.extra_hits)
        if arena.strike(self.owner,box,PROFILES[self.leg],contact,self.direction,
                        (self.owner,'cycling',self.cast_id,self.leg)):
            self.results[self.leg]='contact'
            if len(arena.extra_hits)>before:
                arena.sounds.append('bike_hit')
                arena.fx.sprite_event('bike_hit',target.x,FLOOR-44,self.direction,'professor_benoit')
