"""One menu mapping for keyboard and the existing FPGA P1 bitmap."""
from common.settings import UP, DOWN, LEFT, RIGHT, PUNCH, KICK

MENU_LEFT, MENU_RIGHT, MENU_UP, MENU_DOWN = 'left', 'right', 'up', 'down'
CONFIRM, BACK = 'confirm', 'back'
def keyboard_actions():
    import pygame as pg
    return {
        pg.K_LEFT: MENU_LEFT, pg.K_a: MENU_LEFT,
        pg.K_RIGHT: MENU_RIGHT, pg.K_d: MENU_RIGHT,
        pg.K_UP: MENU_UP, pg.K_w: MENU_UP,
        pg.K_DOWN: MENU_DOWN, pg.K_s: MENU_DOWN,
        pg.K_RETURN: CONFIRM, pg.K_SPACE: CONFIRM, pg.K_f: CONFIRM, pg.K_1: CONFIRM,
        pg.K_ESCAPE: BACK, pg.K_BACKSPACE: BACK, pg.K_g: BACK, pg.K_2: BACK,
    }

MASK_ACTIONS = {LEFT: MENU_LEFT, RIGHT: MENU_RIGHT, UP: MENU_UP,
                DOWN: MENU_DOWN, PUNCH: CONFIRM, KICK: BACK}

class MenuInput:
    def __init__(self, key_actions=None):
        import pygame as pg
        self.key_actions = keyboard_actions() if key_actions is None else key_actions
        self.release_keys = set(self.key_actions) | {pg.K_h, pg.K_r, pg.K_j, pg.K_k, pg.K_3, pg.K_4, pg.K_i, pg.K_o, pg.K_p}
        self.held = set()
        self.mask = 0
        self.armed = False
        self.back = False

    def barrier(self):
        self.armed = False

    @property
    def neutral(self):
        return not (self.held & self.release_keys) and not self.mask and not self.back

    @property
    def confirm_down(self):
        return any(self.key_actions.get(k) == CONFIRM for k in self.held) or bool(self.mask & PUNCH)

    def poll(self, events, mask=0, back=False):
        import pygame as pg
        actions = set()
        for e in events:
            if e.type == pg.WINDOWFOCUSLOST:
                self.held.clear()
                self.barrier()
            elif e.type == pg.KEYDOWN:
                if e.key not in self.held and e.key in self.key_actions:
                    actions.add(self.key_actions[e.key])
                self.held.add(e.key)
            elif e.type == pg.KEYUP:
                self.held.discard(e.key)
        rising = mask & ~self.mask
        actions.update(action for bit, action in MASK_ACTIONS.items() if rising & bit)
        self.mask = mask
        if back and not self.back:
            actions.add(BACK)
        self.back = back
        if not self.armed:
            if self.neutral:
                self.armed = True
            return set()
        return actions
