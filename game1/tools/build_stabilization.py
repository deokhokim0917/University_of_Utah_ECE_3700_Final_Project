"""Developer tool: measure horizontal drift in an animation pack and write stabilization.json.

Why (Task 12): the supplied keyframes are independently generated images.  Inside one
animation the drawn body sits at a different x in each canvas (Habtamu's idle slides ~41 px,
Fatemeh's punches ~50 px at gameplay scale).  Drawing every frame at the same canvas anchor
therefore makes a standing character slide forward/backward although the world position never
changes.  This tool measures each frame once and stores a per-frame horizontal correction (in
source canvas pixels) that the renderers add when drawing.  World/gameplay positions are never
touched; the PNGs are not modified.

Reference used per animation (``mode``):
  heel   planted poses (idle, attacks, guards, casting, victory ...): the REAR heel (left-most
         opaque pixel of the bottom 24 rows of a right-facing frame) is pinned, so feet stay
         planted while arms/legs move.  Every heel animation of one form shares the same heel
         target, so idle -> attack -> block -> idle never jumps.
  torso  moving / airborne / reaction poses: the median x of the torso band (38-58 % of the
         visible height) is pinned to the anchor.
  mixed  looping holds (guard hold / guard impact / channelling): half heel, half torso, so
         neither the planted feet nor the held shield/torso visibly oscillates.
The heel target is chosen so the torso of idle frame 0 sits exactly on the anchor (the body is
centred on the gameplay x / collision box).

Usage (needs Pillow + numpy; the game itself does not):
    python3 game1/tools/build_stabilization.py habtamu
    python3 game1/tools/build_stabilization.py fatemeh
"""
import json
import sys
from pathlib import Path
import numpy as np
from PIL import Image

ASSETS = Path(__file__).resolve().parents[1] / 'assets'
HEEL_ROWS = 24

PACKS = {
    'habtamu': {
        'groups': {   # group -> (idle animation used for the target, animation prefixes)
            'normal': ('character/normal/idle', 'character/normal/'),
            'muscular': ('character/muscular/idle', 'character/muscular/'),
            'junho': ('students/junho/idle_waiting', 'students/junho/'),
            'deokho': ('students/deokho/idle_waiting', 'students/deokho/'),
        },
        'torso': ('walk_forward', 'walk_backward', 'jump_start', 'jump_rise', 'fall', 'landing',
                  'volleyball_auto_jump', 'volleyball_spike', 'volleyball_landing', 'hit_light', 'hit_heavy',
                  'knockback', 'knockdown', 'grounded', 'getup', 'defeat', 'return_to_waiting'),
        'mixed': ('block_student_hold', 'block_student_impact'),
    },
    'fatemeh': {
        'groups': {'body': ('character/idle', 'character/')},
        'torso': ('walk_forward', 'walk_backward', 'jump_start', 'jump_rise', 'fall', 'landing', 'hit_light',
                  'hit_heavy', 'knockback', 'knockdown', 'grounded', 'getup', 'defeat'),
        # Task 13: the guard frames are pinned by the feet (heel) like the other planted poses;
        # the renderer holds the guard on one frame, and the impact recoil must not slide.
        'mixed': ('ultimate_circuit_control', 'ultimate_final_charge'),
    },
    'benoit': {   # Task 14: the new pack claims registered soles; measured and corrected the same way
        'groups': {'body': ('character/idle', 'character/')},
        'torso': ('walk_forward', 'walk_backward', 'jump_start', 'jump_rise', 'fall', 'landing', 'hit_light',
                  'hit_heavy', 'knockback', 'knockdown', 'grounded', 'getup', 'defeat'),
    },
    'bhutta': {   # Task 13: attack_3_kick drifted ~40 px inside one animation
        'groups': {'body': ('character/idle', 'character/'), 'clones': ('clones/idle', 'clones/')},
        'torso': ('walk_forward', 'walk_backward', 'jump_start', 'jump_rise', 'fall', 'landing', 'hit_light',
                  'hit_heavy', 'knockback', 'knockdown', 'grounded', 'getup', 'defeat', 'run'),
    },
}


def measure(path, anchor):
    a = np.array(Image.open(path).convert('RGBA'))[:, :, 3] > 128
    ax, ay = anchor
    ys, xs = np.nonzero(a[max(0, ay - HEEL_ROWS):ay + 1])
    heel = float(np.percentile(xs, 3)) if len(xs) >= 40 else None
    rows = np.nonzero(a.any(axis=1))[0]
    if not len(rows):
        return heel, None
    top, bottom = rows[0], rows[-1]
    h = bottom - top
    ys, xs = np.nonzero(a[top + int(h * .38):top + int(h * .58) + 1])
    torso = float(np.median(xs)) if len(xs) else None
    return heel, torso


def anchor_of(entry):
    """Animation-level anchor ('anchor', or 'ground_anchor' in the Benoit pack's metadata)."""
    return entry.get('anchor') or entry['ground_anchor']


def build(pack):
    root = ASSETS / pack
    meta = json.loads((root / 'animation_metadata.json').read_text())['animations']
    rules = PACKS[pack]
    out = {'_doc': 'Per-frame horizontal draw corrections in source canvas px (see '
                   'game1/tools/build_stabilization.py). Positive = draw further toward facing.',
           'animations': {}, 'reference': {}}
    for group, (idle, prefix) in rules['groups'].items():
        anchor = anchor_of(meta[idle])
        heel0, torso0 = measure(root / meta[idle]['frames'][0]['file'], anchor)
        heel_target = anchor[0] - (torso0 - heel0)
        out['reference'][group] = {'idle': idle, 'heel_target': round(heel_target, 2), 'anchor': anchor}
        for name, entry in meta.items():
            if not name.startswith(prefix) or entry.get('kind', 'animation') not in ('animation', 'character', None):
                continue
            if 'frames' not in entry or name.count('/') != prefix.count('/'):
                continue
            leaf = name.rsplit('/', 1)[1]
            mode = 'torso' if leaf in rules['torso'] else 'mixed' if leaf in rules.get('mixed', ()) else 'heel'
            if rules.get('all_none') or leaf in rules.get('none', ()):
                out['animations'][name] = {'mode': 'none', 'dx': [0.0] * len(entry['frames'])}
                continue
            offsets = []
            for frame in entry['frames']:
                heel, torso = measure(root / frame['file'], anchor_of(entry))
                if mode == 'mixed' and heel is not None and torso is not None:
                    offsets.append(round(.5 * (heel_target - heel) + .5 * (anchor_of(entry)[0] - torso), 2))
                elif mode in ('heel', 'mixed') and heel is not None:
                    offsets.append(round(heel_target - heel, 2))
                elif torso is not None:
                    offsets.append(round(anchor_of(entry)[0] - torso, 2))
                else:
                    offsets.append(0.0)
            out['animations'][name] = {'mode': mode, 'dx': offsets}
    (root / 'stabilization.json').write_text(json.dumps(out, indent=1))
    return out


if __name__ == '__main__':
    for pack in sys.argv[1:] or PACKS:
        result = build(pack)
        print(pack, len(result['animations']), 'animations')
