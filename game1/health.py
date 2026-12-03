"""Arcade Fighter health: doubled maximum HP and a KO that waits for the finishing move.

Hardware compatibility
----------------------
The DE10-Lite match engine (health_system.v) keeps 0..100 HP per player and ends the round
when one reaches 0.  The Verilog, UART frames and packet codes are unchanged.  Game 1 now
uses MAX_HP = 200 and maps it onto the board's 100 *units* (1 unit = 2 HP):

* Damage stays exactly as before; the ledger subtracts it from the 200-HP pool.
* The board is kept at ceil(HP / 2) units.  Legacy packets carry 2, 3, 8 or 12 units, so a
  1-unit remainder is carried until it can be sent (the board never shows a KO early).
* Keyboard mode uses the same ledger against LocalAuthority (also 100 units), so both
  modes behave identically.  The FPGA's own 7-segment/LED health readout therefore shows
  units (half of the on-screen HP); the round result and win counting are unaffected.

Delayed KO
----------
When a hit brings a player to 0 the damage is registered and shown immediately, but the
lethal units are held back: the round stays in FIGHT ("KO pending") while the finishing
attack, its cinematic/effects and the loser's hit reaction or knockdown play out.  Inputs
become neutral, further damage is ignored and the defeated player cannot act.  The KO is
then sent once (KO_MIN_HOLD after the hit, when ``AbilityArena.ko_settled`` reports that
everything has finished, or after KO_TIMEOUT as a safety fallback).
"""
from dataclasses import replace
from itertools import zip_longest
from math import ceil
from common import settings as S

MAX_HP = 200                     # every professor (was 100): +100 %
HARDWARE_HP = 100                # board units (health_system.v)
HP_SCALE = MAX_HP // HARDWARE_HP
KO_MIN_HOLD = .6                 # let the impact flash / burst be seen before the KO
KO_TIMEOUT = 4.0                 # safety fallback if something never settles


def event_amounts(events):
    """Total HP per player for one step's events (legacy codes or DamageEvent amounts)."""
    from .combat import DAMAGE                 # Game 1's extended code -> amount table
    totals = [0, 0]
    for event in events:
        values = tuple(event)
        legacy = not hasattr(event, 'hp1')
        for i in (0, 1):
            totals[i] += DAMAGE[values[i]] if legacy else values[i]
    return totals


class MatchHealth:
    def __init__(self):
        self.round_id = None
        self.reset()

    def reset(self, round_id=None):
        self.round_id = round_id
        self.hp = [MAX_HP, MAX_HP]
        self.sent = [0, 0]           # board units removed by this ledger this round
        self.pending = False         # a player is at 0 and the KO transition is being held
        self.pending_age = 0.0
        self.finalized = False       # the lethal units were sent (exactly once)
        self.final_age = 0.0
        self.defeated = (False, False)
        self.ko_events = 0

    # ---- authority boundary ----------------------------------------------------------------
    def sync(self, snapshot):
        """Follow round boundaries; never trust stale HP from a previous round."""
        if snapshot.round_id != self.round_id or snapshot.state in (S.READY, S.COUNTDOWN):
            self.reset(snapshot.round_id)
            return
        units = (snapshot.hp1, snapshot.hp2)
        for i in (0, 1):
            # Defensive: if the board ever reports fewer units than this ledger expects,
            # follow it (it remains the authority for the round result).
            if units[i] < HARDWARE_HP - self.sent[i] and units[i] * HP_SCALE < self.hp[i]:
                self.hp[i] = units[i] * HP_SCALE

    def presented(self, snapshot):
        """The snapshot the game shows and simulates: 200-HP values, FIGHT while KO is pending."""
        if snapshot.state in (S.READY, S.COUNTDOWN) or snapshot.round_id != self.round_id:
            return replace(snapshot, hp1=MAX_HP, hp2=MAX_HP)
        return replace(snapshot, hp1=self.hp[0], hp2=self.hp[1])

    def simulation_snapshot(self, snapshot):
        """For the arena: a pending-KO player is still 'alive' so its knockdown can finish."""
        shown = self.presented(snapshot)
        if self.pending and not self.finalized and snapshot.state == S.FIGHT:
            return replace(shown, hp1=max(1, shown.hp1), hp2=max(1, shown.hp2))
        return shown

    def deliver(self, authority, mode, events):
        """Apply one step's damage (in 200-HP units) and mirror it onto the authority."""
        events = [e for e in events if any(e)]
        snapshot = authority.snapshot
        if not events or snapshot.state != S.FIGHT or self.pending or self.finalized:
            return False
        if snapshot.round_id != self.round_id:
            self.reset(snapshot.round_id)
        amounts = event_amounts(events)
        for i in (0, 1):
            self.hp[i] = max(0, self.hp[i] - amounts[i])
        if not all(self.hp):
            self.pending = True
            self.pending_age = 0.0
            self.defeated = (self.hp[0] == 0, self.hp[1] == 0)
        self.push(authority, mode)
        return True

    def push(self, authority, mode, final=False):
        deltas = []
        board = (authority.snapshot.hp1, authority.snapshot.hp2)
        for i in (0, 1):
            target = ceil(self.hp[i] / HP_SCALE)
            if self.pending and not final:
                target = max(1, target)                  # hold the lethal unit back
            remaining = HARDWARE_HP - self.sent[i]
            if final and target == 0:
                remaining = max(remaining, board[i])     # whatever the board still shows (e.g. a lost packet)
            delta = max(0, remaining - target)
            if mode == 'fpga' and delta == 1:
                # Legacy packets cannot carry 1 unit: defer it, or (lethal) send 2 — the
                # board saturates at 0 HP (health_system.v).
                delta = 2 if final and target == 0 else 0
            deltas.append(delta)
        if not any(deltas):
            return
        for i in (0, 1):
            self.sent[i] += deltas[i]
        if mode == 'fpga':
            from .combat import hardware_damage_packets
            packets = [hardware_damage_packets(d) if d else [] for d in deltas]
            for a, b in zip_longest(*packets, fillvalue=0):
                authority.hits(a, b)
        else:
            s = authority.snapshot
            authority.snapshot = replace(s, hp1=max(0, s.hp1 - deltas[0]), hp2=max(0, s.hp2 - deltas[1]))
            if final and (not authority.snapshot.hp1 or not authority.snapshot.hp2):
                authority.finish_round()

    # ---- delayed KO --------------------------------------------------------------------------
    def advance_ko(self, dt, arena, authority, mode):
        """Called every simulated step while pending; returns True when the KO was sent."""
        if not self.pending:
            return False
        if self.finalized:
            # FPGA: if the board has not reported the round end yet (e.g. a dropped packet),
            # re-send the remaining lethal units once per second (the board saturates at 0).
            self.final_age += dt
            if mode == 'fpga' and self.final_age >= 1.0 and authority.snapshot.state == S.FIGHT:
                self.final_age = 0.0
                self.push(authority, mode, final=True)
            return False
        self.pending_age += dt
        settled = arena is not None and getattr(arena, 'ko_settled', lambda d: True)(self.defeated)
        if (self.pending_age + 1e-9 >= KO_MIN_HOLD and settled) or self.pending_age >= KO_TIMEOUT:
            self.finalize(authority, mode)
            return True
        return False

    def finalize(self, authority, mode):
        if self.finalized:
            return
        self.finalized = True
        self.ko_events += 1
        self.push(authority, mode, final=True)
