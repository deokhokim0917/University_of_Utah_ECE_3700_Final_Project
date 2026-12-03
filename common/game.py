"""Player versus computer arena. Produces hits; never modifies authoritative HP."""
from .fighter import Fighter, overlaps
from .settings import *

class Arena:
    def __init__(self):
        self.round_id = None
        self.reset()

    def reset(self):
        self.fighters = [Fighter(360, 1), Fighter(920, -1)]
        self.effects = []

    def synchronize(self, snapshot):
        if self.round_id != snapshot.round_id:
            self.round_id = snapshot.round_id
            self.reset()

    def step(self, dt, controls, snapshot):
        self.synchronize(snapshot)
        self.effects = [(x,y,b,t-dt) for x,y,b,t in self.effects if t > dt]
        if snapshot.state != FIGHT:
            return (0, 0)
        a, b = self.fighters
        # Both players move before either collision is evaluated.
        a.update(dt, controls[0], b)
        b.update(dt, controls[1], a)
        if overlaps(a.body, b.body):
            direction = 1 if b.x >= a.x else -1
            overlap = BODY_W - abs(a.x - b.x)
            a.x -= direction * overlap / 2
            b.x += direction * overlap / 2
            # Shift both fighters away from a wall without introducing overlap.
            shift = max(0, 48-min(a.x,b.x)) - max(0, max(a.x,b.x)-(WIDTH-48))
            a.x += shift; b.x += shift
        hits = [0, 0]
        reactions = []
        for i, (attacker, target) in enumerate(((a,b),(b,a))):
            if attacker.active and overlaps(attacker.hitbox, target.body):
                attacker.struck = True
                blocked = target.blocking and (attacker.x-target.x)*target.facing > 0
                code = ATTACKS[attacker.attack][4] + (2 if blocked else 0)
                hits[1-i] = code
                reactions.append((target, attacker.facing, blocked))
                self.effects.append(((attacker.x+target.x)/2, target.y-95, blocked, .25))
        # Commit reactions after both hit tests, allowing fair simultaneous trades.
        for target, direction, blocked in reactions:
            target.stun = .08 if blocked else .17
            if not blocked:
                target.attack = ''
            target.x = max(48,min(WIDTH-48,target.x+direction*(6 if blocked else 16)))
        return tuple(hits)
