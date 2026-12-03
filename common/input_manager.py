"""Held movement plus one-shot actions; independent of the input transport."""
from dataclasses import dataclass

@dataclass
class Controls:
    mask: int = 0
    jump: bool = False
    punch: bool = False
    kick: bool = False

    def without_edges(self):
        return Controls(self.mask)

class KeyboardInput:
    """KEYDOWN events preserve taps between render frames; repeats are ignored."""
    def __init__(self, keys=None):
        import pygame as pg
        self.keys = keys or (pg.K_w, pg.K_s, pg.K_a, pg.K_d, pg.K_f, pg.K_g, pg.K_h)
        self.held = set()

    def poll(self, events):
        import pygame as pg
        edges = set()
        start = reset = False
        for e in events:
            if e.type == pg.WINDOWFOCUSLOST:
                self.held.clear()
            elif e.type == pg.KEYDOWN:
                if e.key not in self.held:
                    edges.add(e.key)
                    start |= e.key == pg.K_RETURN
                    reset |= e.key == pg.K_r
                self.held.add(e.key)
            elif e.type == pg.KEYUP:
                self.held.discard(e.key)
        keys = self.keys
        mask = sum(1 << i for i, key in enumerate(keys) if key in self.held)
        return Controls(mask, keys[0] in edges, keys[4] in edges, keys[5] in edges), start, reset

class EdgeCounters:
    """FPGA counters preserve short taps even if a status packet is lost."""
    def __init__(self):
        self.previous = None
        self.pending = [False] * 6

    def feed(self, counters, baseline=False):
        if self.previous is not None and not baseline:
            for i, (new, old) in enumerate(zip(counters, self.previous)):
                self.pending[i] |= new != old
        else:
            self.pending = [False] * 6
        self.previous = tuple(counters)

    def consume(self, masks):
        p = self.pending
        out = [Controls(masks[0], *p[:3]), Controls(masks[1], *p[3:])]
        self.pending = [False] * 6
        return out
