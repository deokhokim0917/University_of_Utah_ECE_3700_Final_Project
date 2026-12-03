"""Game 1 front end; shared combat, AI and hardware authority stay unchanged."""
import argparse
import os
import time
from dataclasses import replace
from math import ceil
from pathlib import Path
from common import settings as S
from common.authority import LocalAuthority
from common.input_manager import KeyboardInput, Controls
from .combat import AbilityCPU, deliver_events
from .actions import ActionControls
from .professor import ProfessorFighter
from . import flow as states
from .roster import SelectedArena
from .training import TrainingArena, TRAINING_SNAPSHOT, HoldChord, MaskEdges
from .health import MatchHealth

LEAD_IN_SECONDS = 3.0      # FPGA mode: 3-2-1 + entrances shown by the PC before START_ROUND

class Session:
    """Own presentation transitions and reset selected fighters as one operation."""
    def __init__(self, authority, mode='keyboard', serial_factory=None, main_menu=False, stage_select=False,
                 easter_egg=False):
        self.authority = authority
        self.mode = mode
        self.serial_factory = serial_factory
        self.flow = states.Flow(main_menu=main_menu, stage_select=stage_select, easter_egg_story=easter_egg)
        self.pause_chord = HoldChord()
        self.mask_edges = MaskEdges()
        self.arena = None
        self.computer = AbilityCPU()
        self.pending = ActionControls()
        self.pending2 = ActionControls()
        self.accumulator = 0.0
        self.block_controls = True
        self.block_controls2 = True
        self.previous_round = None
        self.previous_state = S.READY
        self.had_combat = False
        self.health = MatchHealth()       # 200-HP ledger + delayed KO (see health.py)
        self.lead_in = None               # FPGA mode: seconds of PC countdown left (None: not starting)
        self._audio_gauges = {}
        self._audio_steps = {}

    def match_snapshot(self):
        """The authority's status, shown as COUNTDOWN while the PC countdown of a board round runs.

        The board goes straight from READY / ROUND_OVER to FIGHT, so without this the 3-2-1 and the
        entrances (Deokho's parachute, Junho's walk-in) were never seen when playing with the board.
        """
        snap = self.authority.snapshot
        if self.lead_in is None:
            return snap
        return replace(snap, state=S.COUNTDOWN, countdown=max(1,ceil(self.lead_in)),
                       round_id=(snap.round_id+1) & 65535, seconds=S.ROUND_SECONDS, hp1=100, hp2=100, winner=0)

    def begin_round(self):
        """Keyboard: the local authority counts 3 s itself.  Board: count here, then START_ROUND,
        so the board's 99 s clock starts only when the fight does."""
        if self.mode == 'fpga':
            self.lead_in = LEAD_IN_SECONDS
        else:
            self.authority.start()

    def advance_lead_in(self, dt):
        if self.lead_in is None:
            return
        if self.authority.snapshot.state == S.FIGHT:
            self.lead_in = None                           # the board has started the round
        elif self.lead_in > 0:
            self.lead_in = max(0.0, self.lead_in-dt)
            if not self.lead_in:
                self.authority.start()

    @property
    def snapshot(self):
        """What the game shows: doubled HP, and FIGHT while a KO is pending."""
        snap = self.match_snapshot()
        self.health.sync(snap)
        return self.health.presented(snap)

    def barrier(self):
        self.pending2 = ActionControls()
        self.pending = ActionControls()
        self.accumulator = 0.0
        self.block_controls = True
        self.block_controls2 = True

    def observe_audio(self, audio, dt):
        for f in self.arena.fighters:
            key = id(f)
            gauge = getattr(f, 'special_gauge', 0)
            old = self._audio_gauges.get(key, gauge)
            if old < 100 <= gauge:
                audio.play('gauge_0')
            self._audio_gauges[key] = gauge
            elapsed = self._audio_steps.get(key, 0.0) + dt
            walking = (getattr(f, 'grounded', False) and getattr(f, 'moving', 0)
                       and not getattr(f, 'reaction', '') and not getattr(f, 'attack', ''))
            if walking and elapsed >= .3:
                audio.play('step')
                elapsed = 0.0
            elif not walking:
                elapsed = .3
            self._audio_steps[key] = elapsed

    def reset_authority(self):
        self._audio_gauges.clear()
        self._audio_steps.clear()
        if self.mode == 'keyboard':
            self.authority.reset()
        else:
            # A fresh existing HELLO session clears HP/wins/timer on the board.
            # No new UART command, local countdown, or Verilog change is needed.
            old_session = self.authority.session
            self.authority.close()
            self.authority = self.serial_factory()
            self.authority.session = old_session % 65535 + 1
        self.previous_round = None
        self.previous_state = S.READY
        self.had_combat = False
        self.health = MatchHealth()
        self.lead_in = None

    def selection(self):
        self.reset_authority()
        self.flow.to_selection()
        self.arena = None
        self.computer = AbilityCPU()
        self.barrier()

    def main_menu(self):
        """Leave any match or training session completely (no stale arena/effects)."""
        self.reset_authority()
        self.flow.to_main_menu()
        self.arena = None
        self.computer = AbilityCPU()
        self.barrier()

    def start_training(self):
        """A fresh local training arena; the authority/board is never asked to start a match."""
        self.reset_authority()
        self.arena = TrainingArena(self.flow.player)
        if self.flow.state != states.TRAINING:
            self.flow.enter_training()
        self.pause_chord.reset()
        self.mask_edges.reset()
        self.barrier()

    @property
    def training(self):
        return self.flow.state == states.TRAINING and isinstance(self.arena, TrainingArena)

    def start_fight(self):
        self.reset_authority()
        self.arena = SelectedArena((self.flow.player,self.flow.cpu))
        self.computer = AbilityCPU()
        self.flow.state = states.FIGHT
        self.begin_round()      # 3 s COUNTDOWN, then FIGHT (local, or UART START_ROUND)
        self.barrier()

    def synchronize(self):
        if self.flow.state in (states.MAIN_MENU,states.CHARACTER_SELECT,states.STAGE_SELECT,states.EASTER_EGG,states.VS_INTRO,states.TRAINING) or self.arena is None:
            # Training is local-only: board/authority state never drives its flow.
            return False
        snap = self.match_snapshot()
        self.health.sync(snap)
        if self.had_combat and self.authority.snapshot.state == S.READY:
            # Physical reset, MENU, or watchdog recovery abandons the old match.
            self.selection()
            return True
        if self.lead_in is None and snap.state in (S.COUNTDOWN,S.FIGHT):
            self.had_combat = True
        new_state = {S.ROUND_OVER: states.ROUND_OVER,S.GAME_OVER: states.MATCH_OVER}.get(snap.state,states.FIGHT)
        changed = (new_state != self.flow.state or snap.state != self.previous_state or
                   snap.round_id != self.previous_round)
        self.flow.state = new_state
        if snap.round_id != self.previous_round:
            self.computer = AbilityCPU()
        self.arena.synchronize(self.health.simulation_snapshot(snap))
        self.previous_round, self.previous_state = snap.round_id, snap.state
        if changed:
            self.barrier()
        return changed

    def simulate(self, dt, real_dt, control, neutral, audio, control2=None, neutral2=True):
        if self.flow.state == states.TRAINING:
            return self.simulate_training(dt, control, neutral, audio)
        if self.mode == 'keyboard':
            # 2026-12-02: the 99 s round clock is on in keyboard mode too; it holds while a KO
            # is pending (the finisher still playing) so a time-out can never overrule the KO.
            ko_hold = self.health.pending and self.authority.snapshot.state == S.FIGHT
            self.authority.advance(0.0 if ko_hold else real_dt)
        else:
            self.advance_lead_in(real_dt)
        changed = self.synchronize()
        if self.arena is None:
            return changed
        state = self.match_snapshot().state
        if state == S.COUNTDOWN and hasattr(self.arena,'advance_entrance'):
            # Round-start entrances (presentation only) play inside the existing countdown.
            for sound in self.arena.advance_entrance(real_dt):
                audio.play(sound)
        if state != S.FIGHT:
            self.barrier()
            return changed
        if hasattr(self.arena,'complete_entrance'):
            self.arena.complete_entrance()
        if self.block_controls:
            control = Controls()
            if neutral:
                self.block_controls = False
        if self.block_controls2:
            control2 = Controls()
            if neutral2:
                self.block_controls2 = False
        self.pending.mask = control.mask
        self.pending.jump |= control.jump
        self.pending.punch |= control.punch
        self.pending.kick |= control.kick
        self.pending.skill |= getattr(control, 'skill', False)
        self.pending.skill_held = getattr(control, 'skill_held', None)
        self.pending.special |= getattr(control, 'special', False)
        if self.flow.mode == states.TWO_PLAYER_MODE and control2 is not None:
            self.pending2.mask = control2.mask
            self.pending2.jump |= control2.jump
            self.pending2.punch |= control2.punch
            self.pending2.kick |= control2.kick
            self.pending2.skill |= getattr(control2, 'skill', False)
            self.pending2.skill_held = getattr(control2, 'skill_held', None)
            self.pending2.special |= getattr(control2, 'special', False)
        self.accumulator += dt
        while self.accumulator >= S.STEP:
            self.accumulator -= S.STEP
            if self.hold_for_presentation(audio):
                continue
            raw = self.authority.snapshot
            self.health.sync(raw)
            snap = self.health.simulation_snapshot(raw)
            ko = self.health.pending
            if ko:
                # KO pending: nobody starts anything new; running moves and reactions finish.
                self.arena.set_defeated(self.health.defeated)
                player, cpu = ActionControls(), ActionControls()
            else:
                player = self.pending
                cpu = self.pending2 if self.flow.mode == states.TWO_PLAYER_MODE else self.computer.decide(self.arena,snap,S.STEP)
            hits = self.arena.step(S.STEP,[player,cpu],snap)
            self.health.deliver(self.authority,self.mode,[hits]+self.arena.extra_hits)
            if self.health.pending:
                self.arena.set_defeated(self.health.defeated)
                self.health.advance_ko(S.STEP,self.arena,self.authority,self.mode)
            self.play_step_audio(hits,audio)
            self.observe_audio(audio, S.STEP)
            self.pending = self.pending.without_edges()
            self.pending2 = self.pending2.without_edges()
        return self.synchronize() or changed

    def simulate_training(self, dt, control, neutral, audio):
        if not self.training:
            return False
        if self.flow.paused:
            self.barrier()
            return False
        if self.block_controls:
            control = Controls()
            if neutral:
                self.block_controls = False
        self.pending.mask = control.mask
        self.pending.jump |= control.jump
        self.pending.punch |= control.punch
        self.pending.kick |= control.kick
        self.pending.skill |= getattr(control, 'skill', False)
        self.pending.skill_held = getattr(control, 'skill_held', None)
        self.pending.special |= getattr(control, 'special', False)
        self.accumulator += dt
        while self.accumulator >= S.STEP:
            self.accumulator -= S.STEP
            if self.hold_for_presentation(audio):
                continue
            hits = self.arena.step(S.STEP,[self.pending,ActionControls()],TRAINING_SNAPSHOT)
            # Damage against the dummy is measured by the arena and deliberately never
            # delivered to the authority: no HP loss, KO, round result or UART HITS.
            self.play_step_audio(hits,audio)
            self.observe_audio(audio, S.STEP)
            self.pending = self.pending.without_edges()
        return False

    def hold_for_presentation(self, audio=None):
        """Explicit cut-in / hit-stop policy: skip whole fixed steps, never partial ones.

        While a blocking cut-in or a hit-stop is active the combat simulation does not
        advance at all (both fighters, CPU, cooldowns, ability timers, projectiles and
        collisions are frozen); only presentation time moves.  Hardware polling and
        rendering continue in the outer loop.  Attack/jump/skill edges pressed during a
        cut-in are discarded instead of buffered; held directions are kept so a held
        joystick aims Benoit's laser the moment the cut-in ends.  A hit-stop is shorter
        than one human tap, so its single pending press is preserved.
        """
        arena = self.arena
        if arena is None or not getattr(arena,'presentation_paused',False):
            return False
        cutin = arena.cinematics.blocking
        arena.advance_presentation(S.STEP)
        if audio is not None:
            for sound in arena.take_presentation_sounds():
                audio.play(sound)
        if cutin:
            self.pending = ActionControls(self.pending.mask)
            self.pending2 = ActionControls(self.pending2.mask)
        return True

    def active_loops(self):
        """Sustained sounds that may play now; empty on every pause/exit/cleanup path."""
        arena = self.arena
        if arena is None or self.flow.state not in (states.FIGHT, states.TRAINING) or self.flow.paused:
            return ()
        if getattr(arena,'presentation_paused',False) and arena.cinematics.blocking:
            return ()
        return tuple(sorted(getattr(arena,'loops',()) or ()))

    def play_step_audio(self,hits,audio):
        for sound in self.arena.sounds:
            audio.play(sound)


FRAME = 1/60


def smooth_dt(real_dt, synced=False):
    """Frame time for movement: a normal 60 fps frame always counts as exactly 1/60 s.

    The clock reports whole milliseconds (16 or 17), which against the 8.33 ms simulation step made
    some frames advance 1 or 3 steps instead of 2 - visible judder although no frame was dropped.
    Really slow (or fast) frames keep their measured time.  With display sync the monitor spaces the
    frames evenly and only the measurement wobbles, so the tolerance is wider.
    """
    return FRAME if abs(real_dt-FRAME) <= (.0075 if synced else .0045) else min(real_dt,.1)


def open_window(pg, fullscreen):
    """(window, synced): fullscreen waits for the monitor's refresh when that is ~60 Hz."""
    size = (S.WIDTH,S.HEIGHT)
    if not fullscreen:
        return pg.display.set_mode(size,pg.RESIZABLE), False
    # FULLSCREEN | SCALED = borderless at the desktop resolution (same as the menu and Tetris);
    # plain FULLSCREEN switched the monitor to 1280x720 and looked like a small window.
    flags = pg.FULLSCREEN|pg.SCALED
    try:
        window = pg.display.set_mode(size,flags,vsync=1)
        # Measure it: the sync request may be ignored, and only a ~60 Hz one suits 60 fps.
        gaps = []
        for _ in range(16):
            pg.event.pump()
            start = time.perf_counter(); pg.display.flip()
            gaps.append(time.perf_counter()-start)
        if 1/62 <= sorted(gaps)[len(gaps)//2] <= 1/58:
            return window, True
    except pg.error:
        pass
    return pg.display.set_mode(size,flags), False


def run(renderer_type, title, *, round_timer=False):
    parser = argparse.ArgumentParser(description=title)
    parser.add_argument('--mode',choices=['keyboard','fpga'],default='keyboard')
    parser.add_argument('--port')
    parser.add_argument('--p2-port', help='Player 2 Arduino serial COM port')
    parser.add_argument('--p2-protocol', choices=['partner', 'arcade'], default='partner', help='Arduino sketch format')
    parser.add_argument('--fullscreen',action='store_true')
    parser.add_argument('--mute',action='store_true')
    parser.add_argument('--debug',action='store_true')
    parser.add_argument('--smoke',type=int,default=0,metavar='FRAMES')
    parser.add_argument('--demo',action='store_true')
    parser.add_argument('--screenshot',type=Path)
    parser.add_argument('--demo-training',action='store_true',help='Keyboard-mode automated Training Mode demo')
    parser.add_argument('--demo-character',default='professor_benoit',help='Roster id used by the demos')
    args = parser.parse_args()
    if args.mode == 'fpga' and not args.port:
        parser.error('--mode fpga requires --port COMx')
    if args.p2_port and args.port and args.p2_port.lower() == args.port.lower():
        parser.error('Player 1 and Player 2 require different COM ports')
    if (args.demo or args.demo_training) and args.mode == 'fpga':
        parser.error('--demo is only available in keyboard mode')
    if args.smoke:
        os.environ['SDL_VIDEODRIVER'] = 'dummy'
        os.environ['SDL_AUDIODRIVER'] = 'dummy'
    import pygame as pg
    from . import image_cache
    from .audio import Audio
    from .ability_input import AbilityInput
    from .menu_input import MenuInput, CONFIRM, BACK, MENU_LEFT, MENU_RIGHT, MENU_UP, MENU_DOWN
    from .screens import Screens
    from .training_stage import TrainingView
    pg.display.init(); pg.font.init()
    pg.display.set_caption(title)
    window, synced = open_window(pg,args.fullscreen)
    # Fullscreen SCALED is already 1280x720: draw straight into it (no extra full-screen copy).
    direct = args.fullscreen and window.get_size() == (S.WIDTH,S.HEIGHT)
    canvas = window if direct else pg.Surface((S.WIDTH,S.HEIGHT)).convert()
    # Decode portraits (first) and every professor's sheets on a background thread while the
    # menu starts; the selected characters are then built in a few ms before the fight.
    from .roster import ROSTER
    from .renderer import asset_paths
    image_cache.prefetch(asset_paths([c for c in ROSTER if c.enabled]))
    renderer, audio = renderer_type(), Audio(not args.mute)
    renderer.round_timer = round_timer                # HUD clock + TIME UP in keyboard mode too
    keyboard = KeyboardInput((pg.K_w, pg.K_s, pg.K_a, pg.K_d, pg.K_1, pg.K_2, pg.K_h))
    keyboard2 = KeyboardInput((pg.K_UP, pg.K_DOWN, pg.K_LEFT, pg.K_RIGHT, pg.K_u, pg.K_i, pg.K_UNKNOWN))
    menu = MenuInput()
    abilities = AbilityInput((pg.K_3, pg.K_j), (pg.K_4, pg.K_k))
    abilities2 = AbilityInput((pg.K_o,), (pg.K_p,))
    p2_menu = MenuInput({pg.K_LEFT: MENU_LEFT, pg.K_RIGHT: MENU_RIGHT,
                         pg.K_UP: MENU_UP, pg.K_DOWN: MENU_DOWN,
                         pg.K_u: CONFIRM, pg.K_i: BACK})
    from .player2_serial import Player2Serial
    p2 = Player2Serial(args.p2_port, protocol=args.p2_protocol) if args.p2_port else None
    # 2026-12-01: without a P2 Arduino, FPGA mode reads Player 2 from the board's own P2 pins
    # (status mask2 + P2 tap counters), the same way Player 1 is read.
    fpga_p2 = args.mode == 'fpga' and p2 is None
    serial_factory = None
    if args.mode == 'fpga':
        from common.serial_manager import SerialManager
        serial_factory = lambda: SerialManager(args.port)
        authority = serial_factory()
    else:
        authority = LocalAuthority(round_timer=round_timer)
    session = Session(authority,args.mode,serial_factory,main_menu=True,stage_select=True,easter_egg=True)
    screens = Screens(session.flow.roster,renderer)
    training_view = TrainingView(renderer)
    # Task 13: build any missing scaled-frame cache entries (game1/frame_cache.py) on a
    # background thread while the menu is open, so the first fight loads from the small cache.
    from . import frame_cache
    from .renderer import frame_cache_plans
    frame_cache.warm(frame_cache_plans([c for c in ROSTER if c.enabled]))
    demo = args.demo or args.demo_training
    # Started from the arcade main menu (arcade_menu.py): TAB or holding KEY0 (BACK) 1 s returns to it.
    try:
        from arcade_return import enabled as menu_return_enabled, BackHold
        menu_return = menu_return_enabled()
    except ImportError:
        menu_return = False
    back_hold = BackHold() if menu_return else None
    prefetched_picks = ()                 # fighters whose art is being decoded in the background
    ko_called = False                     # 'K.O.!' was played for this round's lethal hit
    vs_built = False                      # this VS screen already built the fighters' visuals
    clock = pg.time.Clock()
    elapsed, frames = 0.0, 0
    running, focused = True, True
    try:
        while running:
            # Synced: display.flip() paces the loop; 75 is only a cap if the sync is not honoured.
            real_dt = 1/60 if args.smoke else clock.tick(75 if synced else 60)/1000
            dt = smooth_dt(real_dt,synced)
            events = pg.event.get()
            for event in events:
                if event.type == pg.QUIT:
                    running = False
                elif event.type == pg.WINDOWFOCUSLOST:
                    focused = False
                    session.barrier(); menu.barrier()
                elif event.type == pg.WINDOWFOCUSGAINED:
                    focused = True
                    # Baseline any keys held while focus was lost.
                    pressed = pg.key.get_pressed()
                    menu.held.update(k for k in menu.release_keys if pressed[k])
                    keyboard.held.update(k for k in keyboard.keys if pressed[k])
                    keyboard2.held.update(k for k in keyboard2.keys if pressed[k])
                    p2_menu.held.update(k for k in p2_menu.release_keys if pressed[k])
                    session.barrier(); menu.barrier()
                elif event.type == pg.KEYDOWN and event.key == pg.K_F1:
                    args.debug = not args.debug
                elif event.type == pg.KEYDOWN and event.key == pg.K_TAB and menu_return:
                    running = False                       # back to the arcade main menu
            if p2:
                p2.poll(time.monotonic())
                p2_control = p2.controls()
                p2_actions = p2_menu.poll([], p2.mask if focused else 0)
            elif fpga_p2:
                pass                                      # read below, after the board is polled
            else:
                keyboard2_control, _, _ = keyboard2.poll(events)
                p2_control = abilities2.poll(events, keyboard2_control, True)
                p2_actions = p2_menu.poll(events)
            control, _, reset = keyboard.poll(events)
            healthy = True
            if args.mode == 'fpga':
                if focused:
                    session.authority.poll(time.monotonic())
                healthy = focused and session.authority.healthy
                board = session.authority.controls() if healthy else (Controls(), Controls())
                control = board[0]
                if fpga_p2:
                    p2_mask = board[1].mask if focused else 0
                    p2_control = abilities2.poll(events, board[1], True, 'fpga')
                    p2_actions = p2_menu.poll([], p2_mask)
                if back_hold is not None and back_hold.update(healthy and session.authority.snapshot.back,
                                                               time.monotonic()):
                    running = False                       # KEY0 held 1 s: back to the arcade main menu
            actions = menu.poll(events, control.mask if args.mode=='fpga' else 0,
                                healthy and args.mode == 'fpga' and session.authority.snapshot.back)
            if args.mode == 'fpga' and session.flow.state == states.TRAINING:
                # The idle board reports no tap counters outside its own FIGHT state.
                control = session.mask_edges.apply(control)
            control = abilities.poll(events,control,
                session.arena is not None and isinstance(session.arena.fighters[0],ProfessorFighter),args.mode)
            if not focused or not healthy:
                session.barrier(); menu.barrier()
                actions = set()
            old_state = session.flow.state                # before the board's news: its round end must be heard too
            changed = session.synchronize() if healthy and focused else False
            if changed:
                menu.barrier(); actions = set()
            flow = session.flow
            if flow.state == states.CHARACTER_SELECT and flow.mode == states.TWO_PLAYER_MODE and flow.selecting_player == 2:
                # KEY0 still returns to P1 selection; only P2 chooses their fighter.
                actions = p2_actions | ({BACK} if args.mode == 'fpga' and session.authority.snapshot.back and BACK in actions else set())
            if focused and healthy:
                elapsed += dt
                if demo and frames % 20 == 10:
                    if flow.state == states.MAIN_MENU:
                        flow.menu_index = 1 if args.demo_training else 0
                        actions.add(CONFIRM)
                    elif flow.state == states.CHARACTER_SELECT and flow.lock_ms is None:
                        flow.index=next((i for i,c in enumerate(flow.roster) if c.id==args.demo_character),0)
                        actions.add(CONFIRM)
                    elif flow.state in (states.STAGE_SELECT, states.EASTER_EGG):
                        actions.add(CONFIRM)
                if args.demo and flow.state in (states.ROUND_OVER,states.MATCH_OVER) and frames%180 == 0:
                    actions.add(CONFIRM)
                pressed_escape = any(e.type==pg.KEYDOWN and e.key in (pg.K_ESCAPE,pg.K_BACKSPACE) for e in events)
                if reset and args.mode == 'keyboard':
                    session.selection(); menu.barrier(); actions = set()
                elif flow.state in (states.FIGHT, states.TRAINING) and args.mode == 'fpga' and session.authority.snapshot.back and BACK in actions:
                    session.selection(); menu.barrier(); actions = set()
                elif flow.state == states.FIGHT and BACK in actions:
                    # Preserve Escape-to-exit; G is still the existing kick button.
                    if any(e.type==pg.KEYDOWN and e.key==pg.K_ESCAPE for e in events):
                        running = False
                elif flow.state == states.TRAINING and not flow.paused:
                    # Fighting buttons are not menu actions here (KICK must stay an attack).
                    # Keyboard Esc pauses training. The old BLOCK+UP hardware chord
                    # is retired because physical Action 3 now activates SKILL.
                    actions = set()
                    if pressed_escape and flow.open_pause():
                        session.barrier(); menu.barrier(); audio.play('block')
                intent = flow.update(dt,actions, p2_menu.confirm_down if flow.mode == states.TWO_PLAYER_MODE and flow.selecting_player == 2 else menu.confirm_down)
                # Start decoding a fighter's art the moment it is picked, so building it for the VS
                # screen does not freeze the game (2P Junho vs Deokho stalled ~1.3 s before this).
                picks = tuple(c for c in (flow.player, flow.cpu) if c is not None)
                if picks != prefetched_picks:
                    new = [c for c in picks if c not in prefetched_picks]
                    if new: renderer.prefetch(new)
                    prefetched_picks = picks
                if intent == 'exit': running = False
                elif intent == 'selection': session.selection()
                elif intent == 'menu': session.main_menu()
                elif intent == 'training':
                    session.start_training()
                    training_view.set_character(flow.player)
                elif intent == 'resume':
                    session.pause_chord.reset()
                elif intent == 'fight':
                    session.start_fight()
                    renderer.set_characters((flow.player,flow.cpu))
                    renderer.set_stage(flow.stage)
                    renderer.versus_cpu = flow.mode != states.TWO_PLAYER_MODE   # YOU WIN / YOU LOSE art
                elif intent == 'next_round':
                    session.begin_round()
                if intent == 'navigate': audio.play('navigate_0')
                elif intent in ('cancel','resume','menu'): audio.play('cancel_0')
                elif intent == 'disabled': audio.play('end')
                elif intent in ('confirm','stage','story','vs','fight','training','selection'): audio.play('confirm_0')
                if intent:
                    session.barrier(); menu.barrier(); p2_menu.barrier()
                # Do not consume a screen-confirm input on its transition frame.
                if flow.state not in (states.MAIN_MENU,states.CHARACTER_SELECT,states.STAGE_SELECT,states.EASTER_EGG,states.VS_INTRO) and not intent:
                    if demo and flow.state in (states.FIGHT,states.TRAINING) and session.arena and not flow.paused:
                        a,b = session.arena.fighters
                        control = ActionControls(S.RIGHT if b.x-a.x>140 else 0,False,frames%38==0,frames%67==0,frames%310==0,frames%61==0)
                    if session.simulate(dt,real_dt,control,menu.neutral,audio,p2_control,not p2.mask if p2 else p2_menu.neutral):
                        menu.barrier()
            if session.health.pending != ko_called:       # the lethal hit itself, not the result screen after it
                ko_called = session.health.pending
                if ko_called: audio.announce('ko')
            if flow.state != old_state and flow.state in (states.ROUND_OVER,states.MATCH_OVER):
                audio.cleanup(keep_voice=ko_called)
                audio.play('end')
                snap = session.authority.snapshot
                if not ko_called and (snap.hp1 <= 0 or snap.hp2 <= 0): audio.announce('ko')
                if snap.winner == 0:
                    audio.announce('draw')
            elif flow.state != old_state and flow.state in (states.MAIN_MENU, states.CHARACTER_SELECT):
                audio.cleanup()
            if flow.state == states.VS_INTRO and old_state != states.VS_INTRO:
                vs_built = False
            # Build both fighters' visuals once the VS cards have landed (0.75 s): the background
            # decode started at the pick has had time to finish, and any remaining build cost
            # falls on a still frame instead of the slide-in.  Skipping is possible from 0.8 s.
            if flow.state == states.VS_INTRO and not vs_built and flow.elapsed_ms >= 750:
                renderer.preload((flow.player,flow.cpu))      # sheets ready before combat starts
                vs_built = True
            if flow.state == states.FIGHT and old_state == states.VS_INTRO:
                audio.announce('fight')
            music = {states.MAIN_MENU:'title', states.CHARACTER_SELECT:'select', states.STAGE_SELECT:'select', states.EASTER_EGG:'select', states.VS_INTRO:'select',
                     states.FIGHT:'fight', states.TRAINING:'training', states.ROUND_OVER:'result', states.MATCH_OVER:'result'}
            if flow.state in music: audio.music(music[flow.state])
            # Task 13: the frame-cache warm-up only uses CPU while a menu is on screen.
            frame_cache.allow_background(flow.state in (states.MAIN_MENU,states.CHARACTER_SELECT,states.STAGE_SELECT,states.MATCH_OVER))
            pump = getattr(audio,'pump',None)
            audio.duck('cinematic', bool(session.arena and getattr(session.arena.cinematics, 'blocking', False)))
            audio.duck('special_impact', bool(session.arena and not flow.paused
                and flow.state in (states.FIGHT, states.TRAINING) and any(
                e.final and e.age < .35 for e in session.arena.fx.special_contacts)))
            if pump:pump()                                    # build pending sound cues a few ms/frame
            # Sustained sounds (e.g. Bellows's sonic pressure) follow live gameplay state only:
            # menus, pauses, cut-ins, round end and every scene exit stop them.
            sync_loops = getattr(audio,'sync_loops',None)
            if sync_loops:
                sync_loops(session.active_loops() if focused else ())
            message = ('WINDOW INACTIVE - CLICK TO RETURN' if not focused else
                       'CONNECTING TO FPGA - CHECK USB / COM PORT' if not healthy else
                       'CONNECT PLAYER 2 ARDUINO WITH --p2-port' if flow.mode == states.TWO_PLAYER_MODE and p2 is not None and p2.error else '')
            if flow.state in (states.MAIN_MENU,states.CHARACTER_SELECT,states.STAGE_SELECT,states.EASTER_EGG,states.VS_INTRO):
                screens.draw(canvas,flow,elapsed,message)
            elif flow.state == states.TRAINING and session.training:
                training_view.draw(canvas,session.arena,flow,elapsed,args.mode,message,args.debug,
                                   session.pause_chord.progress)
            elif session.arena is not None:
                renderer.draw(canvas,session.arena,session.snapshot,elapsed,args.mode,message,args.debug)
            if not direct:
                ww,wh = window.get_size()
                scale = min(ww/S.WIDTH,wh/S.HEIGHT)
                size = max(1,int(S.WIDTH*scale)),max(1,int(S.HEIGHT*scale))
                window.fill((5,7,12))
                image = canvas if size == canvas.get_size() else pg.transform.scale(canvas,size)
                window.blit(image,((ww-size[0])//2,(wh-size[1])//2))
            pg.display.flip()
            frames += 1
            if args.smoke and frames>=args.smoke:
                if args.screenshot:
                    args.screenshot.parent.mkdir(parents=True,exist_ok=True)
                    pg.image.save(canvas,str(args.screenshot))
                running = False
    finally:
        audio.cleanup()
        if getattr(audio,'sync_loops',None):audio.sync_loops(())
        if args.mode == 'fpga': session.authority.close()
        if p2: p2.close()
        pg.quit()
