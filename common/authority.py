"""Keyboard-only emulation of the FPGA's match rules. Never used in FPGA mode."""
from dataclasses import replace
from .protocol import Snapshot
from .settings import READY, COUNTDOWN, FIGHT, ROUND_OVER, GAME_OVER, DAMAGE, ROUND_SECONDS, COUNTDOWN_SECONDS

class LocalAuthority:
    def __init__(self, *, round_timer=True):
        # Pocket Fighter keeps its timer; Arcade Fighter opts out at launch.
        # Untimed snapshots retain a zero placeholder for protocol compatibility.
        self.round_timer = round_timer
        self.snapshot = Snapshot(linked=True, seconds=ROUND_SECONDS if round_timer else 0)
        self.phase = 0.0

    def reset(self):
        self.snapshot = Snapshot(round_id=(self.snapshot.round_id + 1) & 65535, linked=True,
                                 seconds=ROUND_SECONDS if self.round_timer else 0)
        self.phase = 0

    def start(self):
        s = self.snapshot
        if s.state not in (READY, ROUND_OVER, GAME_OVER):
            return
        # 3-2-1 COUNTDOWN before FIGHT, like the FPGA match engine; round-start entrances
        # (e.g. Deokho's parachute) play during it.  advance() moves it on to FIGHT.
        self.snapshot = replace(s, state=COUNTDOWN, countdown=COUNTDOWN_SECONDS,
                                seconds=ROUND_SECONDS if self.round_timer else 0,
                                hp1=100, hp2=100, winner=0,
                                wins1=0 if s.state == GAME_OVER else s.wins1,
                                wins2=0 if s.state == GAME_OVER else s.wins2,
                                round_id=(s.round_id + 1) & 65535)
        self.phase = 0

    def hits(self, h1, h2):
        s = self.snapshot
        if s.state != FIGHT:
            return
        self.snapshot = replace(s, hp1=max(0, s.hp1 - DAMAGE[h1]), hp2=max(0, s.hp2 - DAMAGE[h2]))
        self._finish_if_needed()

    def _finish_if_needed(self):
        s = self.snapshot
        local_timeout = self.round_timer and s.seconds == 0
        if s.state != FIGHT or (not local_timeout and s.hp1 and s.hp2):
            return
        self.finish_round()

    def finish_round(self):
        """Resolve HP/wins once; a future external timeout can use this boundary.

        No FPGA event or UART handler is connected here.
        """
        s = self.snapshot
        if s.state != FIGHT:
            return
        winner = 1 if s.hp1 > s.hp2 else 2 if s.hp2 > s.hp1 else 0
        w1, w2 = s.wins1 + (winner == 1), s.wins2 + (winner == 2)
        self.snapshot = replace(s, wins1=w1, wins2=w2, winner=winner,
                                state=GAME_OVER if max(w1, w2) == 2 else ROUND_OVER)

    def advance(self, dt):
        # The short pre-fight countdown is independent of the round timer.
        active_states = (COUNTDOWN, FIGHT) if self.round_timer else (COUNTDOWN,)
        if self.snapshot.state not in active_states:
            self.phase = 0
            return
        self.phase += dt
        while self.phase >= 1 - 1e-9 and self.snapshot.state in active_states:
            self.phase -= 1
            s = self.snapshot
            if s.state == COUNTDOWN:
                self.snapshot = replace(s, countdown=s.countdown - 1,
                                        state=FIGHT if s.countdown == 1 else COUNTDOWN)
            else:
                self.snapshot = replace(s, seconds=max(0, s.seconds - 1))
                self._finish_if_needed()
