"""Computer opponent for both renderers. Decides inputs, never assigns HP/wins."""
import random
from .input_manager import Controls
from .settings import BLOCK, FIGHT, LEFT, RIGHT, STEP, ATTACKS

class ComputerOpponent:
    def __init__(self):
        self.round_id = None
        self.cooldown = 0.0
        self.jump_cooldown = 0.0
        self.reaction = 0.0
        self.guard_this_attack = False
        self.previous_attack = ''
        self.random = random.Random(3700)

    def decide(self, arena, snapshot, dt=STEP):
        if self.round_id != snapshot.round_id:
            self.round_id = snapshot.round_id
            self.cooldown = .5
            self.jump_cooldown = 2.0
            self.reaction = 0.0
            self.guard_this_attack = False
            self.previous_attack = ''
            self.random.seed(3700 + snapshot.round_id)
        if snapshot.state != FIGHT or snapshot.hp2 == 0:
            return Controls()

        player, cpu = arena.fighters
        self.cooldown = max(0.0, self.cooldown - dt)
        self.jump_cooldown = max(0.0, self.jump_cooldown - dt)
        distance = abs(player.x - cpu.x)
        toward = RIGHT if player.x > cpu.x else LEFT
        away = LEFT if toward == RIGHT else RIGHT

        # Choose once per incoming attack, and leave time for the player to land a jab.
        if player.attack != self.previous_attack:
            self.previous_attack = player.attack
            self.guard_this_attack = bool(player.attack) and self.random.random() < .42
            self.reaction = .13
        if player.attack:
            self.reaction = max(0.0, self.reaction - dt)
        threatening = (player.attack and self.guard_this_attack and
                       self.reaction == 0 and distance < 175 and cpu.grounded)
        if threatening:
            return Controls(BLOCK)

        # The CPU chases, sometimes hops while closing, and occasionally retreats
        # when its FPGA-authoritative health is low.
        if distance > 130:
            mask = toward
            jump = (distance > 240 and self.jump_cooldown == 0 and
                    cpu.grounded and self.random.random() < .018)
            if jump:
                self.jump_cooldown = 3.0
            return Controls(mask, jump=jump)
        if snapshot.hp2 <= 25 and distance < 72 and self.cooldown > 0:
            return Controls(away)
        if self.cooldown == 0 and not cpu.attack and cpu.stun == 0:
            kick = self.random.random() < .36
            self.cooldown = (.67 if kick else .52) + self.random.random() * .23
            return Controls(kick=kick, punch=not kick)
        return Controls()
