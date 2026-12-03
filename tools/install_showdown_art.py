"""Copy generated ECE SHOWDOWN art from astra_refs/output into the game (python tools/install_showdown_art.py).

Safe to run again whenever new images are added: only files that exist are copied, and every
game file that gets replaced is backed up first (once) under ../_backup_original_art/.

  astra_refs/output/<name>                    -> game location
  ece_showdown_logo.png, showdown_title_bg.png,
  vs_background.png, announce_*.png,
  cpu_mystery.png, victory_bg.png             -> game1/assets/showdown_ui/
  deokho_portrait_fixed_merged.png (or
  deokho_portrait_fixed.png)                  -> game1/assets/deokho/deokho_portrait.png   (earbud removed)
  fighter_card.png                            -> arcade_assets/fighter_card.png            (menu card)
  rooftop.png                                 -> game1/assets/school_stages/pixel/rooftop.png (4th stage)
"""
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'astra_refs' / 'output'
UI = ROOT / 'game1' / 'assets' / 'showdown_ui'
BACKUP = ROOT.parent / '_backup_original_art'
UI_FILES = ('ece_showdown_logo.png', 'showdown_title_bg.png', 'vs_background.png',
            'announce_round1.png', 'announce_round2.png', 'announce_final_round.png', 'announce_fight.png',
            'announce_ko.png', 'announce_you_win.png', 'announce_you_lose.png', 'announce_draw.png',
            'cpu_mystery.png', 'victory_bg.png')
REPLACE = {('deokho_portrait_fixed_merged.png', 'deokho_portrait_fixed.png'):
               ROOT / 'game1' / 'assets' / 'deokho' / 'deokho_portrait.png',
           ('fighter_card.png',): ROOT / 'arcade_assets' / 'fighter_card.png',
           ('rooftop.png',): ROOT / 'game1' / 'assets' / 'school_stages' / 'pixel' / 'rooftop.png'}


def install(source=SOURCE):
    done, missing = [], []
    UI.mkdir(parents=True, exist_ok=True)
    for name in UI_FILES:
        if (source / name).is_file():
            shutil.copy2(source / name, UI / name)
            done.append(f'{name} -> game1/assets/showdown_ui/')
        else:
            missing.append(name)
    for names, target in REPLACE.items():
        src = next((source / n for n in names if (source / n).is_file()), None)
        if src is None:
            missing.append(names[-1])
            continue
        if target.is_file():
            keep = BACKUP / target.relative_to(ROOT)
            if not keep.exists():                       # keep the very first original only
                keep.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target, keep)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, target)
        done.append(f'{src.name} -> {target.relative_to(ROOT).as_posix()}')
    return done, missing


if __name__ == '__main__':
    done, missing = install(Path(sys.argv[1]) if len(sys.argv) > 1 else SOURCE)
    print('installed:'); print('\n'.join('  ' + d for d in done) or '  (nothing)')
    print('not found yet (the game keeps its current look for these):'); print('\n'.join('  ' + m for m in missing) or '  (none)')
