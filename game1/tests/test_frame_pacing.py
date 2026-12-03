"""Even movement at 60 fps (2026-12-02): millisecond clock jitter must not change the step count."""
import unittest
from common import settings as S
from game1.app import FRAME, smooth_dt


class FramePacingTests(unittest.TestCase):
    def steps(self, gaps, synced=False):
        left, out = 0.0, []
        for gap in gaps:
            left += smooth_dt(gap, synced)
            n = 0
            while left >= S.STEP:
                left -= S.STEP
                n += 1
            out.append(n)
        return out

    def test_normal_jitter_always_advances_two_steps(self):
        self.assertEqual(set(self.steps([.016, .017, .017, .016, .015, .018, .019] * 200)), {2})

    def test_synced_frames_tolerate_more_jitter(self):
        self.assertEqual(set(self.steps([.011, .022, .016, .017] * 200, synced=True)), {2})

    def test_dropped_frames_keep_real_time(self):
        self.assertEqual(smooth_dt(.033), .033)
        self.assertEqual(smooth_dt(.033, True), .033)
        self.assertEqual(smooth_dt(.5), .1)                    # long stalls stay capped as before
        self.assertEqual(smooth_dt(.016), FRAME)


if __name__ == '__main__':
    unittest.main()
