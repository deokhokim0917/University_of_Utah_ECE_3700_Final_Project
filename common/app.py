"""Shared executable loop. Each game supplies its own renderer."""
import argparse
import os
import time
from pathlib import Path
from .settings import *
from .input_manager import KeyboardInput, Controls
from .authority import LocalAuthority
from .game import Arena
from .ai import ComputerOpponent

def run(renderer_type, title, *, round_timer=True):
    parser = argparse.ArgumentParser(description=title)
    parser.add_argument('--mode', choices=['keyboard','fpga'], default='keyboard')
    parser.add_argument('--port', help='COM5, /dev/ttyUSB0, etc.; required for FPGA mode')
    parser.add_argument('--fullscreen', action='store_true')
    parser.add_argument('--mute', action='store_true')
    parser.add_argument('--debug', action='store_true', help='Show collision rectangles')
    parser.add_argument('--smoke', type=int, default=0, metavar='FRAMES', help='Headless renderer smoke test')
    parser.add_argument('--demo', action='store_true', help='Keyboard-mode automated visual demo')
    parser.add_argument('--screenshot', type=Path, help='Save last frame when smoke test ends')
    args = parser.parse_args()
    if args.mode == 'fpga' and not args.port:
        parser.error('--mode fpga requires --port COMx')
    if args.demo and args.mode == 'fpga':
        parser.error('--demo is only available in keyboard mode')
    if args.smoke:
        os.environ['SDL_VIDEODRIVER'] = 'dummy'
        os.environ['SDL_AUDIODRIVER'] = 'dummy'
    import pygame as pg
    from .audio import Audio
    pg.display.init(); pg.font.init()
    pg.display.set_caption(title)
    flags = pg.FULLSCREEN if args.fullscreen else pg.RESIZABLE
    window = pg.display.set_mode((WIDTH, HEIGHT), flags)
    canvas = pg.Surface((WIDTH, HEIGHT))
    renderer, audio = renderer_type(), Audio(not args.mute)
    keyboard, arena, computer = KeyboardInput(), Arena(), ComputerOpponent()
    if args.mode == 'fpga':
        from .serial_manager import SerialManager
        authority = SerialManager(args.port)
    else:
        authority = LocalAuthority(round_timer=round_timer)
    clock = pg.time.Clock()
    accumulator = 0.0
    now = time.monotonic()
    elapsed = 0.0
    frames = 0
    pending = Controls()
    running, focused = True, True
    previous_state = READY
    if args.demo:
        authority.start()
    try:
        while running:
            real_dt = 1/60 if args.smoke else clock.tick(60)/1000
            dt = min(real_dt, .1)
            now = time.monotonic(); elapsed += dt
            events = pg.event.get()
            for event in events:
                if event.type == pg.QUIT or (event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE):
                    running = False
                elif event.type == pg.WINDOWFOCUSLOST:
                    focused = False
                elif event.type == pg.WINDOWFOCUSGAINED:
                    focused = True
                elif event.type == pg.KEYDOWN and event.key == pg.K_F1:
                    args.debug = not args.debug
            if args.mode == 'keyboard':
                control, start, reset = keyboard.poll(events)
                if reset: authority.reset()
                if start: authority.start()
                if args.demo:
                    a,b=arena.fighters
                    control=Controls(RIGHT if b.x-a.x>140 else 0,
                                     False, frames%38==0, frames%67==0)
                    if authority.snapshot.state in (ROUND_OVER,GAME_OVER) and frames%180==0:
                        authority.start()
                healthy = True
            else:
                if focused:
                    authority.poll(now)
                control = authority.controls()[0] if focused else Controls()
                healthy = focused and authority.healthy
            if not focused or not healthy:
                pending = Controls()
                accumulator = 0
            else:
                if args.mode == 'keyboard':
                    authority.advance(real_dt)
                pending.mask = control.mask
                pending.jump |= control.jump
                pending.punch |= control.punch
                pending.kick |= control.kick
                accumulator += dt
                while accumulator >= STEP:
                    s = authority.snapshot
                    ai_control = computer.decide(arena, s, STEP)
                    hits = arena.step(STEP, [pending, ai_control], s)
                    if any(hits):
                        authority.hits(*hits)
                        audio.play('hit' if any(h in (1,2) for h in hits) else 'block')
                    pending = pending.without_edges()
                    accumulator -= STEP
            s = authority.snapshot
            arena.synchronize(s)
            if s.state != previous_state:
                if s.state == FIGHT: audio.play('start')
                if s.state in (ROUND_OVER, GAME_OVER): audio.play('end')
                previous_state = s.state
            message = ''
            if not focused:
                message = 'WINDOW INACTIVE - CLICK TO RETURN'
            elif not healthy:
                message = 'CONNECTING TO FPGA - CHECK USB / COM PORT'
            renderer.draw(canvas, arena, s, elapsed, args.mode, message, args.debug)
            # Letterbox keeps physical hitboxes aligned with the artwork.
            ww,wh = window.get_size()
            scale = min(ww/WIDTH,wh/HEIGHT)
            size = max(1,int(WIDTH*scale)), max(1,int(HEIGHT*scale))
            window.fill((5,7,12))
            window.blit(pg.transform.smoothscale(canvas,size),((ww-size[0])//2,(wh-size[1])//2))
            pg.display.flip()
            frames += 1
            if args.smoke and frames >= args.smoke:
                if args.screenshot:
                    args.screenshot.parent.mkdir(parents=True,exist_ok=True)
                    pg.image.save(canvas,str(args.screenshot))
                running = False
    finally:
        if args.mode == 'fpga': authority.close()
        pg.quit()
