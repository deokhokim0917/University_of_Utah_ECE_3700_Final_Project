"""Rebuild the arcade menu's card pictures from real gameplay (python tools/make_menu_cards.py).

Writes arcade_assets/tetris_card.png and arcade_assets/fighter_card.png from headless runs of the
actual games (SDL dummy video).  Replace either file with your own art (any size; it is cropped to
fill the card) - the menu simply loads whatever is there.
"""
import os
import random
import sys
from pathlib import Path

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['SDL_AUDIODRIVER'] = 'dummy'
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'arcade_assets'
sys.path[:0] = [str(ROOT), str(ROOT / 'tetris_premium')]
import pygame as pg


def tetris_card(frames=2400, seed=7):
    """Partner's game on autopilot: random moves and drops build a believable stack."""
    import UAC_ECE_Tetris_Premium as T
    pg.mixer.pre_init(22050, -16, 1, 512)
    pg.init()
    screen = pg.display.set_mode((T.W, T.H))
    rng = random.Random(seed)
    game, stage, audio = T.ArcadeGame(), T.LectureRenderer('KEYBOARD MODE'), T.Audio(muted=True)
    elapsed = 0
    for i in range(frames):
        if i % 12 == 0 and not game.over:
            game.action(rng.choice(('left', 'right', 'rotate', 'left', 'right')))
        if i % 45 == 44 and not game.over:
            game.action('drop')
        if game.over:
            game.action('restart')
        game.tick(16)
        elapsed += 16
        events, game.events = game.events, []
        stage.handle(game, events)
        stage.update(game, 16)
        audio.handle(events)
        stage.render(screen, game, elapsed)
    pg.image.save(screen, str(OUT / 'tetris_card.png'))
    pg.quit()


def fighter_card():
    """Deokho's flying kick against Benoit, mid-air, on a school stage."""
    from common import settings as S
    pg.display.init(); pg.font.init()
    pg.display.set_mode((S.WIDTH, S.HEIGHT))
    from game1.renderer import Renderer
    from game1.tests.test_deokho_commands import Harness, BY_ID, A
    from game1.deokho_commands import AttentionCommand
    renderer = Renderer(); canvas = pg.Surface((S.WIDTH, S.HEIGHT))
    renderer.set_characters((BY_ID['deokho_kim'], BY_ID['professor_benoit']))
    h = Harness('run'); h.run = lambda: None
    h.setup_fight(opponent=BY_ID['professor_benoit'])
    h.place(330, 760)
    h.frame(A(skill=True))
    cmd = next(e for e in h.arena.ability_objects if isinstance(e, AttentionCommand))
    t = 0.0
    while cmd.hit_at is None:
        h.frame(); t += S.STEP
        renderer.draw(canvas, h.arena, h.session.authority.snapshot, t, 'keyboard', '', False)
        if cmd.time >= cmd.travel_at + cmd.travel_time * .7:
            break
    pg.image.save(canvas.subsurface((340, 185, 660, 400)), str(OUT / 'fighter_card.png'))   # fighters, no HUD
    pg.quit()


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    which = sys.argv[1:] or ['tetris', 'fighter']
    if 'tetris' in which:
        tetris_card()
    if 'fighter' in which:
        fighter_card()
    print('written:', sorted(p.name for p in OUT.glob('*_card.png')))
