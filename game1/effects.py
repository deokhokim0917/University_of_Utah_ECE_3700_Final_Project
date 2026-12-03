"""Optional reusable effect for future characters; no roster entry is added here."""
from dataclasses import dataclass
from common.settings import WIDTH
from .combat_rules import AttackProfile

@dataclass
class ProjectileEffect:
    owner: int
    attack_id: tuple
    x: float
    y: float
    direction: int
    profile: AttackProfile
    speed: float = 520
    width: int = 112
    height: int = 32
    lifetime: float = 2.5
    age: float = 0
    consumed: bool = False
    # Set to the cast ID for a beam/channel that must disappear when casting ends.
    requires_cast_id: int | None = None

    @property
    def body(self):return (self.x-self.width/2,self.y-self.height/2,self.width,self.height)

    @property
    def expired(self):
        return self.consumed or self.age>=self.lifetime or self.x < -180 or self.x>WIDTH+180

    def update(self,arena,dt):
        self.age+=dt;self.x+=self.direction*self.speed*dt
        if not self.expired:
            self.consumed=arena.strike(self.owner,self.body,self.profile,self.x,self.direction,self.attack_id)
