"""Headless real-cast render smoke test and a contact sheet for all seven specials."""
import os
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
from pathlib import Path
from types import SimpleNamespace
import pygame as pg
from game1.renderer import Renderer
from game1.roster import ROSTER
from game1.training_stage import TrainingView
from game1.tests.test_special_presentation import training_cast


def main():
    pg.init(); pg.display.set_mode((1280,720))
    renderer = Renderer()
    view = TrainingView(renderer)
    surface = pg.Surface((1280,720))
    sheet = pg.Surface((1280,360*len(ROSTER)))
    flow = SimpleNamespace(paused=False, pause_index=0)
    out = Path(__file__).resolve().parents[1]/'tests'/'artifacts'/'specials'
    out.mkdir(parents=True, exist_ok=True)
    for row, character in enumerate(ROSTER):
        view.set_character(character)
        saved = set()
        def observe(arena, frame):
            cut = arena.cinematics.active
            final = next((e for e in arena.fx.special_contacts if e.final), None)
            capture_cut = cut and cut.age >= .3 and 'cutin' not in saved
            capture_hit = final and final.age >= .10 and 'impact' not in saved
            if frame % 12 and not capture_cut and not capture_hit:
                return
            view.draw(surface,arena,flow,row*20+frame/120,'keyboard')
            for flag, name, col in ((capture_cut,'cutin',0),(capture_hit,'impact',1)):
                if flag:
                    saved.add(name)
                    pg.image.save(surface,str(out/f'{character.id}_{name}.png'))
                    sheet.blit(pg.transform.smoothscale(surface,(640,360)),(col*640,row*360))
        arena, _, sounds, finals = training_cast(character, observe)
        assert saved == {'cutin','impact'}, (character.id,saved)
        print(character.id, 'rendered; damage', arena.stats.total,
              'finishers',len(finals),'cue',sounds.count('cinematic_finish'),flush=True)
    pg.image.save(sheet,str(out/'contact_sheet.png'))
    print(out/'contact_sheet.png',flush=True)
    pg.quit()


if __name__ == '__main__': main()
