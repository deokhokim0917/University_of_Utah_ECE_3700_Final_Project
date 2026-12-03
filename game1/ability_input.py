"""Four physical fighting buttons: punch, kick, skill, special.

FPGA status bit 6 was formerly BLOCK and bit 7 was formerly START. The Verilog
now publishes bit 7 for JP1 pin 7. Down on joystick still blocks. FPGA skill
and special are one-shot on rising edges, independent of cooldown/gauge logic.
"""
from common.settings import BLOCK
from .actions import ActionControls

PHYSICAL_SPECIAL = 1 << 7

class AbilityInput:
    def __init__(self, skill_keys=None, special_keys=None):
        self.skill_keys = skill_keys
        self.special_keys = special_keys
        self.held = set()
        self.previous_physical_mask = 0

    def poll(self, events, control, enabled, mode='keyboard'):
        import pygame as pg
        edges = set()
        for event in events:
            if event.type == pg.WINDOWFOCUSLOST:
                self.held.clear()
                self.previous_physical_mask = 0
            elif event.type == pg.KEYDOWN:
                if event.key not in self.held:
                    edges.add(event.key)
                self.held.add(event.key)
            elif event.type == pg.KEYUP:
                self.held.discard(event.key)

        out = ActionControls(control.mask, control.jump, control.punch, control.kick)
        if mode == 'fpga':
            rising = control.mask & ~self.previous_physical_mask
            self.previous_physical_mask = control.mask
            # Game physics must never treat the SKILL bit as the old BLOCK bit.
            out.mask &= ~(BLOCK | PHYSICAL_SPECIAL)
            if enabled:
                out.skill = bool(rising & BLOCK)
                out.skill_held = bool(control.mask & BLOCK)
                out.special = bool(rising & PHYSICAL_SPECIAL)
        elif enabled:
            out.skill = bool(edges.intersection(self.skill_keys or (pg.K_j,)))
            out.skill_held = bool(self.held.intersection(self.skill_keys or (pg.K_j,)))
            out.special = bool(edges.intersection(self.special_keys or (pg.K_k,)))
        return out
