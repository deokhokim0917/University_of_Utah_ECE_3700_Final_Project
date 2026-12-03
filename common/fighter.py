"""Deterministic movement and attack windows; rendering and serial are elsewhere."""
from dataclasses import dataclass
from .settings import *

@dataclass
class Fighter:
    x: float
    facing: int
    y: float = FLOOR
    vy: float = 0
    moving: int = 0
    attack: str = ''
    age: float = 0
    struck: bool = False
    stun: float = 0
    blocking: bool = False
    anim_time: float = 0

    @property
    def grounded(self):
        return self.y >= FLOOR - .01

    @property
    def body(self):
        return (self.x - BODY_W/2, self.y - BODY_H, BODY_W, BODY_H)

    @property
    def active(self):
        if not self.attack or self.struck:
            return False
        start, active, _, _, _ = ATTACKS[self.attack]
        return start <= self.age < start + active

    @property
    def hitbox(self):
        reach = ATTACKS[self.attack][3] if self.attack else 0
        x = self.x + BODY_W/2 if self.facing == 1 else self.x - BODY_W/2 - reach
        return (x, self.y - 113, reach, 55)

    def update(self, dt, control, opponent):
        self.anim_time += dt
        self.stun = max(0, self.stun - dt)
        if self.attack:
            self.age += dt
            if self.age >= sum(ATTACKS[self.attack][:3]):
                self.attack = ''
        if not self.attack:
            self.facing = 1 if opponent.x >= self.x else -1
        self.blocking = bool(control.mask & (BLOCK | DOWN)) and self.grounded and not self.attack and not self.stun
        direction = int(bool(control.mask & RIGHT)) - int(bool(control.mask & LEFT))
        self.moving = 0 if self.stun or self.blocking else direction
        self.x += self.moving * SPEED * dt * (.5 if self.attack else 1)
        self.x = max(48, min(WIDTH - 48, self.x))
        if control.jump and self.grounded and not self.stun and not self.blocking and not self.attack:
            self.vy = -JUMP_SPEED
        self.vy += GRAVITY * dt
        self.y += self.vy * dt
        if self.y >= FLOOR:
            self.y, self.vy = FLOOR, 0
        if not self.stun and not self.blocking and not self.attack:
            if control.punch or control.kick:
                self.attack = 'punch' if control.punch else 'kick'
                self.age, self.struck = 0, False

def overlaps(a, b):
    return a[0] < b[0]+b[2] and a[0]+a[2] > b[0] and a[1] < b[1]+b[3] and a[1]+a[3] > b[1]
