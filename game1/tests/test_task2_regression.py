"""Task 2 regression guards: hardware/input files unchanged, rendering smoke (items 30-34).

If you deliberately change a hardware/protocol file later, update its hash here.
Hashes ignore CRLF/LF differences so a Windows checkout still passes.
"""
import hashlib
import os
import unittest
from pathlib import Path
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
try:
    import pygame as pg
except ImportError:
    pg = None
from common import settings as S

ROOT = Path(__file__).resolve().parents[2]
# Re-pinned 2026-11-28 to the intentional four-button input / KEY1 SPECIAL / Tetris / keyboard
# countdown changes; 2026-12-01: actions.py / ability_input.py for Fatemeh's held-skill charge input.
# 2026-12-03: 99 s rounds (settings.py, protocol.py, arcade_system.v).
# The guard catches accidental edits made after this point.
UNCHANGED = {
    'common/protocol.py': 'd442e4a44912edadc0c7140c7b5ef03f388a0a8fb2894e0792ad7183801f8107',
    'common/serial_manager.py': '720b1ce6bd457bf1e914d98c2c11b1381bb3e5972680e8130b9e2f0b8f7b02ab',
    'common/input_manager.py': '67664d0e86fe50be596bce9edba2e3aa681f6f13e69d25169e4f3030286ef9da',
    'common/settings.py': '9c0b6428f45918b12338bb72c7cb92f582302c75a7215a030f44987d3a42a72b',
    'common/tetris_serial.py': '44d2e8e23fba94993dd1c66458b0106d1afd93a708196b609cf508130ce3dea2',
    'common/authority.py': '139dbeb65c15a14ee84dc83a9a4b308d08a4961c1e675ade7987a7626f0f69fe',
    'game1/menu_input.py': 'f6cbae35c2fd5cc587b881357db71095091dc17ff2da5844789e52182ec463dd',
    'game1/ability_input.py': '6a8ff1f1d67bde2e854729be08cc2fd3c8fb180b5d5b6a29df8aa9bbb5bd08d7',
    'game1/actions.py': 'f7b73754c0cfcd26ac749bcef922d44a40de7ba7a79bb06cadc4dc5a10dff6e3',
    'tetris/game.py': 'f152ad1b2023c095acfef2bb90a479f0c1b11c814228223f0dd16f127181a4df',
    'fpga/rtl/arcade_input.v': 'dc752884d1934c31a886e61494584c695c5344068e28bb3bee66bb720f6f823b',
    # 2026-12-01: 7-segment shows time only; unused countdown/start_prev removed.
    'fpga/rtl/arcade_system.v': '3affe49a85e5bd872cee6c4cae3ee2b60b2e51feebce53d688db88593053d233',
    # 2026-12-01: P2_SPECIAL_N (P2 action 4) and P1/P2_HOME_N (BACK) added for 2-player support.
    'fpga/rtl/arcade_top.v': '9ebb917b407f0d9f04759667c05803ac3e7db81165b57cb16696b63e598301c9',
    'fpga/rtl/command_rx.v': '6e88432c1f5a852a6d3787e74ca3a4c53036ccfad276ed4083b275a05814f7c7',
    'fpga/rtl/debounce.v': 'ab12edfc481722aed64b043c0b76d6ad89311fe038fbf6c15dba764c57cd79bf',
    'fpga/rtl/game_timer.v': 'b88827b7ad61aad5ee591f56e8c93acadf777af8c24cb46e9ac3c3eb16667d6c',
    'fpga/rtl/health_system.v': '92d5b593bf8e58cfa8549defeedfd33e7b11ec4cad64c035ea7354bab02bff7b',
    'fpga/rtl/link_control.v': '60f03e2d3c63602509161675bcb68de9cc9a11e6b4cca64450088f69f8a8cbfd',
    # 2026-12-01: unused COUNTDOWN state and countdown output removed.
    'fpga/rtl/match_engine.v': '1feb66d19b67647c4cf13fb232c70de884691cd1e263d1dfeb935475e985d04d',
    'fpga/rtl/scoreboard.v': '26a1096151c98156160b9bb8132fa2789cca91c14dc351e027b3be75652c5f74',
    'fpga/rtl/seven_segment.v': 'e02653ed8f5e1a8f50a33230f53f8e3cf3e5fd474be75bc3999cb810f13f79f9',
    'fpga/rtl/status_tx.v': 'd1738df3766223223749822572a22e37f7d70328197d8abde438e80ce530c77d',
    'fpga/rtl/tetris_stopwatch.v': '901182bd94885b49f3092286b4917339fe9a014ed043ebca00d43eae5c405b44',
    'fpga/rtl/uart_rx.v': '1547bc111f89fcb672ca8852e410f20e7f4629ff6de89364bb92bff7619fb27e',
    'fpga/rtl/uart_tx.v': '99620595fa9eaef714e819b4310cb8a31586f801d7f8ce5692fcb2ab6644209c',
}


class HardwareGuardTests(unittest.TestCase):
    def test_protocol_input_tetris_and_rtl_files_unchanged(self):        # items 30, 31, 33
        for name, digest in UNCHANGED.items():
            with self.subTest(file=name):
                data = (ROOT / name).read_bytes().replace(b'\r\n', b'\n')
                self.assertEqual(hashlib.sha256(data).hexdigest(), digest)

    def test_input_bit_mapping_unchanged(self):                          # item 30
        self.assertEqual((S.UP, S.DOWN, S.LEFT, S.RIGHT, S.PUNCH, S.KICK, S.BLOCK), (1, 2, 4, 8, 16, 32, 64))
        from game1.menu_input import MASK_ACTIONS, CONFIRM, BACK
        self.assertEqual(MASK_ACTIONS[S.PUNCH], CONFIRM)
        self.assertEqual(MASK_ACTIONS[S.KICK], BACK)


@unittest.skipUnless(pg, 'Pygame is required for rendering tests')
class Task2RenderSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.display.init(); pg.font.init(); pg.display.set_mode((1280, 720))

    @classmethod
    def tearDownClass(cls):
        pg.quit()

    def test_cutins_effects_training_view_and_menus_render(self):
        from game1 import flow as F
        from game1.actions import ActionControls
        from game1.cinematics import CinematicProfile, CutIn, generic_profile
        from game1.impact_fx import BLOCK, NORMAL, SKILL, SPECIAL
        from game1.renderer import Renderer
        from game1.roster import ROSTER, SelectedArena
        from game1.screens import Screens
        from game1.training import TrainingArena, TRAINING_SNAPSHOT
        from game1.training_stage import TrainingView
        from common.protocol import Snapshot
        canvas = pg.Surface((1280, 720))
        r = Renderer()
        snap = Snapshot(state=S.FIGHT, linked=True, round_id=1)
        for pair in ((ROSTER[0], ROSTER[1]), (ROSTER[1], ROSTER[0])):
            arena = SelectedArena(pair); arena.synchronize(snap); r.set_characters(pair)
            for owner in (0, 1):
                arena.fighters[owner].special_gauge = 100
                controls = [ActionControls(), ActionControls()]; controls[owner] = ActionControls(special=True)
                arena.step(S.STEP, controls, snap)
                cut = arena.cinematics.active
                self.assertIsNotNone(cut)
                for p in (0, .05, .2, .33, .5, .63, .85, .99):
                    cut.age = p * cut.duration
                    r.draw(canvas, arena, snap, p, 'keyboard', '', False)
                arena.clear_abilities()
            for tier in (BLOCK, NORMAL, SKILL, SPECIAL):
                arena.fx.impact(600, 400, tier, -1, 'special', pair[0].id, 1)
                arena.fx.landed(1, 600, S.FLOOR)
            for _ in range(40):
                arena.fx.advance(S.STEP)
                r.draw(canvas, arena, snap, 1, 'fpga', '', False)
        # Unknown/future character: generic theme and missing portrait fall back safely.
        generic = generic_profile('nobody', 'Professor Nobody', 'laser_storm', portrait='assets/missing.png')
        self.assertEqual(generic.ability_title, 'LASER STORM')
        for p in (.1, .5, .9):
            r.cutins.draw(canvas, CutIn(1, generic, 1, 'x', age=p * generic.duration))
        view = TrainingView(r)
        flow = F.Flow(main_menu=True)
        for character in ROSTER:
            view.set_character(character)
            arena = TrainingArena(character)
            arena.step(S.STEP, [ActionControls(punch=True), ActionControls()])
            arena.fighters[1].receive_hit(1, 'special')
            arena.stats.record(32, 3, SPECIAL)
            for paused in (False, True):
                flow.paused = paused
                view.draw(canvas, arena, flow, 1.0, 'fpga', '', True, .5)
                view.draw(canvas, arena, flow, 1.2, 'keyboard', 'WINDOW INACTIVE', False, 0)
        screens = Screens(flow.roster, r)
        flow = F.Flow(main_menu=True)
        screens.draw(canvas, flow, .5)
        flow.exit_prompt = True; screens.draw(canvas, flow, .6)
        flow = F.Flow(main_menu=True); flow.menu_index = 1; flow.update(.01, {'confirm'})
        screens.draw(canvas, flow, .7); flow.update(.01, {'confirm'}); screens.draw(canvas, flow, .8)


if __name__ == '__main__':
    unittest.main()
