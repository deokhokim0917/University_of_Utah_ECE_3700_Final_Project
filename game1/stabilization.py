"""Per-frame horizontal draw corrections for generated keyframe packs (Task 12).

The supplied animation packs are independently generated keyframes: inside one animation the
drawn body sits at a different x in every canvas, so drawing all frames at one fixed canvas
anchor makes a standing fighter slide forward and backward.  ``game1/tools/build_stabilization.py``
measures each frame once (rear heel for planted poses, torso for moving/airborne poses) and
writes ``stabilization.json`` next to the pack.  Renderers add ``dx * scale`` (mirrored with
facing) when drawing a frame and its attachments.  World positions, collision boxes and the PNGs
are never changed by this; a missing file simply means "no correction".
"""
import json
from pathlib import Path


class FrameStabilizer:
    def __init__(self, root):
        path = Path(root) / 'stabilization.json'
        try:
            data = json.loads(path.read_text())
            self.offsets = {name: [float(v) for v in rec['dx']] for name, rec in data['animations'].items()}
            self.modes = {name: rec.get('mode', 'heel') for name, rec in data['animations'].items()}
        except (OSError, ValueError, KeyError):
            self.offsets, self.modes = {}, {}

    def dx(self, animation, index):
        """Correction for one frame, in SOURCE canvas pixels (multiply by the draw scale)."""
        values = self.offsets.get(animation)
        if not values:
            return 0.0
        return values[max(0, min(len(values) - 1, index))]
