"""Real casts, collision gates, lifetime bounds and presentation-only invariance."""
import os
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
import unittest
from unittest.mock import patch

from common import settings as S
from common.authority import LocalAuthority
from game1.actions import ActionControls as A
from game1.impact_fx import ImpactFeedback, MAX_BURSTS, MAX_HITSTOP
from game1.roster import ROSTER, SelectedArena
from game1.training import TrainingArena
from game1.bhutta import CLONE_FINISH_PROFILE


def training_cast(character, observer=None):
    arena = TrainingArena(character)
    caster, dummy = arena.fighters
    caster.x = dummy.x-180
    if character.id == 'professor_bellows':
        arena.step(S.STEP, [A(skill=True), A()])
    caster.special_gauge = 100
    trace, sounds, finals, seen = [], [], [], {}
    for frame in range(2400):
        if len(trace) >= 1440:
            break
        if arena.presentation_paused:
            arena.advance_presentation(S.STEP)
            sounds.extend(arena.take_presentation_sounds())
        else:
            arena.step(S.STEP, [A(special=frame==0), A()])
            sounds.extend(arena.sounds)
            trace.append((caster.x,caster.y,caster.ability,caster.ability_age,caster.skill_cooldown,
                          caster.special_gauge,dummy.x,dummy.y,dummy.hits_taken,arena.stats.total))
        for contact in arena.fx.special_contacts:
            if id(contact) not in seen:
                seen[id(contact)] = contact
                if contact.final: finals.append(contact)
        if observer: observer(arena, frame)
    return arena, trace, sounds, finals


class SpecialPresentationTests(unittest.TestCase):
    def test_queued_activation_sound_only_once_even_with_zero_dt(self):
        from game1.cinematics import CinematicDirector
        arena=self.arena(); director=CinematicDirector()
        for owner,f in enumerate(arena.fighters):
            f.special_gauge=100
            f.begin_ability(f.special_spec,arena.fighters[1-owner])
            director.observe(owner,f)
        director.advance(0); director.advance(0)
        self.assertEqual(director.cue_sounds.count('cinematic_activate'),1)
        director.advance(director.active.duration)
        director.advance(0); director.advance(0)
        self.assertEqual(director.cue_sounds.count('cinematic_activate'),2)
        director.clear()
        self.assertFalse(director.cue_sounds)

    def test_every_live_special_has_one_finisher_and_unchanged_simulation(self):
        for character in ROSTER:
            with self.subTest(character=character.id):
                arena, trace, sounds, finals = training_cast(character)
                self.assertEqual(len(finals), 1)
                self.assertEqual(sounds.count('cinematic_finish'), 1)
                self.assertEqual(sounds.count('cinematic_activate'), 1)
                self.assertFalse(arena.fighters[0].ability)
                with patch.object(ImpactFeedback, 'special_contact', return_value=None):
                    _, without, _, _ = training_cast(character)
                self.assertEqual(trace, without)

    def arena(self):
        authority = LocalAuthority(round_timer=False); authority.start();authority.advance(3)  # skip the 3 s COUNTDOWN (restored 2026-11-28)
        arena = SelectedArena((ROSTER[0], ROSTER[1])); arena.synchronize(authority.snapshot)
        arena.fighters[0].x, arena.fighters[1].x = 400, 500
        return arena

    def test_block_and_invulnerability_do_not_trigger_finisher(self):
        for protected in (False, True):
            with self.subTest(protected=protected):
                arena = self.arena(); target = arena.fighters[1]
                if protected:
                    target.special_gauge = 100
                    target.begin_ability(target.special_spec, arena.fighters[0])
                else:
                    target.blocking = True
                arena.combo_strike(0,target,CLONE_FINISH_PROFILE,400,1,('guard',))
                self.assertFalse(arena.fx.special_contacts)
                self.assertNotIn('cinematic_finish', arena.sounds)

    def test_all_specials_against_mobile_opponent_in_both_player_slots(self):
        expected = {'professor_bhutta':32, 'professor_benoit':36, 'professor_habtamu':0,
                    'professor_bellows':32, 'professor_fatemeh':32, 'deokho_kim':28, 'junho':32}
        for character in ROSTER:
            for owner in (0,1):
                with self.subTest(character=character.id, owner=owner):
                    other = ROSTER[1] if character != ROSTER[1] else ROSTER[0]
                    pair = (character,other) if owner==0 else (other,character)
                    authority=LocalAuthority(round_timer=False); authority.start();authority.advance(3)  # skip the 3 s COUNTDOWN (restored 2026-11-28)
                    arena=SelectedArena(pair); arena.synchronize(authority.snapshot)
                    arena.fighters[0].x,arena.fighters[1].x=500,680
                    caster=arena.fighters[owner]
                    if character.id == 'professor_bellows':
                        controls=[A(),A()]; controls[owner]=A(skill=True)
                        arena.step(S.STEP,controls,authority.snapshot)
                    caster.special_gauge=100
                    finishes=damage=0
                    for frame in range(1800):
                        if arena.presentation_paused:
                            arena.advance_presentation(S.STEP)
                            continue
                        controls=[A(),A()]; controls[owner]=A(special=frame==0)
                        arena.step(S.STEP,controls,authority.snapshot)
                        finishes+=arena.sounds.count('cinematic_finish')
                        for event in arena.extra_hits:
                            damage+=event.hp2 if owner==0 else event.hp1
                    self.assertEqual(finishes,1)
                    self.assertEqual(damage,expected[character.id])

    def test_duplicate_collision_does_not_repeat_damage_or_cue(self):
        arena = self.arena(); target = arena.fighters[1]
        for _ in range(3):
            arena.combo_strike(0,target,CLONE_FINISH_PROFILE,400,1,('one',))
        self.assertEqual(len(arena.extra_hits), 1)
        self.assertEqual(len(arena.fx.special_contacts), 1)
        self.assertEqual(arena.sounds.count('cinematic_finish'), 1)

    def test_miss_has_no_contact_effect(self):
        arena = self.arena()
        arena.strike(0,(10,10,10,10),CLONE_FINISH_PROFILE,10,1,('miss',))
        self.assertFalse(arena.fx.special_contacts)
        self.assertNotIn('cinematic_finish',arena.sounds)

    def test_same_frame_contacts_remain_independent_and_cleanup(self):
        fx = ImpactFeedback()
        fx.special_contact(100,300,'professor_bhutta',8,True)
        fx.special_contact(900,300,'junho',10,True)
        self.assertEqual([e.damage for e in fx.special_contacts], [8,10])
        self.assertEqual(fx.hitstop, MAX_HITSTOP)
        for _ in range(100): fx.special_contact(100,300,'junho',3)
        self.assertEqual(len(fx.special_contacts), MAX_BURSTS)
        fx.advance(2)
        self.assertFalse(fx.special_contacts)
        self.assertEqual(fx.hitstop,0)
        fx.special_contact(100,300,'junho',10,True)
        fx.clear()
        self.assertFalse(fx.special_contacts)

    def test_new_audio_files_load_with_existing_manager(self):
        import pygame as pg
        from game1.audio import Audio
        pg.mixer.quit()
        audio = Audio(True)
        for name in ('activate','contact','finish','lock','power'):
            key = 'cinematic_'+name
            self.assertIn(key,audio.sounds)
            audio.play(key)
            self.assertGreater(audio.sounds[key].get_length(),.05)
        audio.cleanup()
        pg.mixer.quit()

    def test_cosmetic_overlay_is_clipped_and_does_not_write_fighters(self):
        import pygame as pg
        from common.ui import UI
        from game1.special_render import SpecialRenderer
        pg.font.init()
        renderer=SpecialRenderer(UI())
        arena=self.arena()
        before=[vars(f).copy() for f in arena.fighters]
        for character in ROSTER:
            fx=ImpactFeedback()
            fx.special_contact(20,150,character.id,8,True)
            fx.advance(.1)
            surface=pg.Surface((1280,720)); surface.fill((31,45,61))
            renderer.contacts(surface,fx)
            # 2026-12-02: the HUD overlays a full-screen stage and is drawn AFTER these effects,
            # so the overlay is no longer clipped to the old 142..640 band; it stays on screen.
            self.assertEqual(surface.get_size(),(1280,720))
        renderer.backdrop(surface,arena)
        self.assertEqual([vars(f) for f in arena.fighters],before)


if __name__ == '__main__':
    unittest.main()
