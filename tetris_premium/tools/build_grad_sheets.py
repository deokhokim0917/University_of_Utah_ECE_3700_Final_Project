"""Connect the graduation professor sheets (gown + tam) to the game.

Input: the art pack folder (sheets/prof_*_grad_motions.png, *_motions.json; 6x9 cells of 192 px, feet
at (96,176)).  Output: assets/graduation/prof_*.png and assets/graduation/layout.json, which
arcade_extras.py uses in the graduation theme only.  The normal sheets are not touched.

The pack has no hand positions, so they are listed here (all five professors share the same poses).

usage: python tools/build_grad_sheets.py ART_PACK_FOLDER
"""
import json
import os
import shutil
import sys

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets', 'graduation')
PACK_NAME = {'fatemeh': 'fatima'}
SCALE = 1.1                                    # faces and bodies as large as in the normal sheets
HEAD = (102, 60)
REST = ((81, 132), (132, 133))
# frame: (left hand, right hand) in cell pixels, as seen on screen
HANDS = {
    10: ((89, 130), (109, 131)), 11: ((86, 119), (106, 119)),                                  # hold
    12: ((92, 131), (111, 131)), 13: ((116, 115), (143, 111)), 14: ((122, 103), (150, 100)),   # pass
    15: ((51, 112), (77, 117)), 16: ((83, 124), (106, 122)), 17: ((86, 131), (104, 131)),      # catch
    # throw: the right anchor is the throwing hand until the release (frame 21), the left one catches the next block
    18: ((90, 131), (110, 131)), 19: ((138, 125), (56, 95)), 20: ((143, 115), (47, 58)),
    21: ((121, 136), (144, 89)), 22: ((128, 131), (128, 131)), 23: ((81, 132), (132, 133)),
}


def main(pack):
    os.makedirs(OUT, exist_ok=True)
    layout = {}
    for key in ('bellows', 'benoit', 'bhutta', 'fatemeh', 'habtamu'):
        src = PACK_NAME.get(key, key)
        with open(os.path.join(pack, src + '_motions.json'), encoding='utf-8') as f:
            meta = json.load(f)
        n = len(meta['frames'])
        shutil.copyfile(os.path.join(pack, 'sheets', 'prof_%s_grad_motions.png' % src),
                        os.path.join(OUT, 'prof_%s.png' % key))
        layout['prof_' + key] = {
            'cell': meta['cell'], 'cols': meta['columns'], 'pixel_art': False,
            'rects': [f['rect'] for f in meta['frames']],
            'pivots': [f['pivot'] for f in meta['frames']],
            'scales': [SCALE] * n,
            'anchors': [[*HANDS.get(i, REST), HEAD] for i in range(n)],
            'anims': {name: {'frames': a['frames'], 'durations_ms': a['durations_ms']}
                      for name, a in meta['animations'].items()},
        }
    with open(os.path.join(OUT, 'layout.json'), 'w', encoding='utf-8') as f:
        json.dump(layout, f)


if __name__ == '__main__':
    main(sys.argv[1])
