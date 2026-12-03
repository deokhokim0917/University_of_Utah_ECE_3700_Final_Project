"""Presentation states wrap, but never replace, the authoritative match rules."""
import random
from . import roster
from .menu_input import MENU_LEFT, MENU_RIGHT, MENU_UP, MENU_DOWN, CONFIRM, BACK
from .school_stage import STAGES
from . import easter_egg

CHARACTER_SELECT = 'CHARACTER_SELECT'
VS_INTRO = 'VS_INTRO'
FIGHT = 'FIGHT'
ROUND_OVER = 'ROUND_OVER'
MATCH_OVER = 'MATCH_OVER'
# 2026-12-01: optional map choice between character select and VS (VERSUS / 2 PLAYERS).
STAGE_SELECT = 'STAGE_SELECT'
# 2026-12-02 easter egg: Bhutta vs Junho / Deokho story (easter_egg.py) before the VS screen.
EASTER_EGG = 'EASTER_EGG'
RANDOM_STAGE = 'random'
# Task 2 additions. MAIN_MENU is only used when the application enables it, so
# the existing select-first flow (and its tests) keep working unchanged.
MAIN_MENU = 'MAIN_MENU'
TRAINING = 'TRAINING'
VERSUS_MODE, TRAINING_MODE, TWO_PLAYER_MODE = 'versus', 'training', 'two_player'
MENU_ITEMS = (('VERSUS', VERSUS_MODE), ('TRAINING', TRAINING_MODE), ('2 PLAYERS', TWO_PLAYER_MODE), ('EXIT', 'exit'))
PAUSE_ITEMS = (('RESUME', 'resume'), ('CHANGE PROFESSOR', 'training_select'), ('MAIN MENU', 'menu'))
TRAINING_LOCK_MS = 450
CPU_SELECTION_MS = 700
VS_DURATION_MS = 2500
VS_MINIMUM_SKIP_TIME_MS = 800
GRID_COLUMNS = 4

class Flow:
    def __init__(self, characters=None, rng=None, allow_mirrors=None, main_menu=False, stage_select=False,
                 easter_egg_story=False):
        self.roster = tuple(roster.ROSTER if characters is None else characters)
        if not any(c.enabled for c in self.roster):
            raise ValueError('Enable at least one character in game1/roster.py')
        self.rng = rng or random.Random()
        self.allow_mirrors = roster.ALLOW_MIRROR_MATCHES if allow_mirrors is None else allow_mirrors
        self.main_menu = main_menu
        self.stage_select = stage_select
        self.easter_egg = easter_egg_story
        self.story, self.story_scene, self.story_ms = None, 0, 0.0
        self.stages = (RANDOM_STAGE,) + tuple(STAGES)
        self.stage_index = 0          # remembered between matches
        self.stage = None             # resolved stage id for the next fight (None = renderer picks)
        self.mode = VERSUS_MODE
        self.menu_index = 0
        self.paused = False
        self.pause_index = 0
        if main_menu:
            self.to_main_menu()
        else:
            self.to_selection()

    def to_main_menu(self):
        self.to_selection()
        self.state = MAIN_MENU
        self.paused = False

    def enter_training(self):
        self.state = TRAINING
        self.paused = False
        self.pause_index = 0
        self.elapsed_ms = 0

    def open_pause(self):
        if self.state == TRAINING and not self.paused:
            self.paused = True
            self.pause_index = 0
            return True
        return False

    @property
    def training(self):
        return self.mode == TRAINING_MODE

    def to_selection(self):
        self.state = CHARACTER_SELECT
        self.index = next(i for i,c in enumerate(self.roster) if c.enabled)
        self.player = self.cpu = None
        self.selecting_player = 1
        self.elapsed_ms = 0
        self.lock_ms = None
        self.exit_prompt = False
        self.vs_released = False
        self.paused = False

    @property
    def highlighted(self):
        return self.roster[self.index]

    @property
    def opponents(self):
        enabled = [c for c in self.roster if c.enabled]
        return [c for c in enabled if c != self.player] if not self.allow_mirrors and len(enabled)>1 else enabled

    def after_characters(self):
        """Both fighters are known: choose the map first when enabled, else straight to VS."""
        if self.stage_select:
            self.state = STAGE_SELECT
            self.elapsed_ms = 0
            return 'stage'
        return self.begin_story_or_vs()

    def begin_story_or_vs(self):
        """Fresh matchup: the Bhutta / student easter-egg story first when it applies."""
        student = easter_egg.story_for(self.player, self.cpu) if self.easter_egg else None
        if student and easter_egg.available(student):
            self.state, self.story, self.story_scene, self.story_ms = EASTER_EGG, student, 0, 0.0
            self.elapsed_ms = 0
            return 'story'
        self.begin_vs()
        return 'vs'

    def update_story(self, dt, actions):
        self.story_ms += dt * 1000
        if BACK in actions:
            self.begin_vs()
            return 'vs'
        done = self.story_ms >= easter_egg.SCENE_SECONDS[self.story_scene] * 1000
        if done or (CONFIRM in actions and self.story_ms >= easter_egg.MIN_SKIP_MS):
            self.story_scene += 1
            self.story_ms = 0.0
            if self.story_scene >= len(easter_egg.SCENE_SECONDS):
                self.begin_vs()
                return 'vs'
            return 'story_next'
        return None

    @property
    def highlighted_stage(self):
        return self.stages[self.stage_index]

    def update_stage_select(self, actions):
        if BACK in actions:
            self.to_selection()
            return 'selection'
        if CONFIRM in actions:
            choice = self.highlighted_stage
            self.stage = self.rng.choice(STAGES) if choice == RANDOM_STAGE else choice
            return self.begin_story_or_vs()
        step = (-1 if (MENU_LEFT in actions or MENU_UP in actions) else
                1 if (MENU_RIGHT in actions or MENU_DOWN in actions) else 0)
        if step:
            self.stage_index = (self.stage_index + step) % len(self.stages)
            return 'navigate'
        return None

    def begin_vs(self):
        self.state = VS_INTRO
        self.elapsed_ms = 0
        self.vs_released = False

    def update(self, dt, actions, confirm_down=False):
        """Return an intent for the application to reset/start/exit safely."""
        self.elapsed_ms += dt * 1000
        if self.state == MAIN_MENU:
            return self.update_main_menu(actions)
        if self.state == TRAINING:
            return self.update_training(actions)
        if self.state == STAGE_SELECT:
            return self.update_stage_select(actions)
        if self.state == EASTER_EGG:
            return self.update_story(dt, actions)
        if self.state == CHARACTER_SELECT:
            if self.mode == TWO_PLAYER_MODE and self.selecting_player == 2:
                if BACK in actions:
                    self.selecting_player = 1
                    self.player = None
                    return 'cancel'
                if CONFIRM in actions:
                    if not self.highlighted.enabled:
                        return 'disabled'
                    self.cpu = self.highlighted
                    return self.after_characters()
                if MENU_LEFT in actions or MENU_RIGHT in actions:
                    self.index = (self.index + (-1 if MENU_LEFT in actions else 1)) % len(self.roster)
                    return 'navigate'
                if MENU_UP in actions or MENU_DOWN in actions:
                    rows = (len(self.roster)+GRID_COLUMNS-1)//GRID_COLUMNS
                    row, col = divmod(self.index, GRID_COLUMNS)
                    row = (row + (-1 if MENU_UP in actions else 1)) % rows
                    self.index = min(row*GRID_COLUMNS+col, len(self.roster)-1)
                    return 'navigate'
                return None
            if BACK in actions:
                if self.lock_ms is not None:
                    self.player = self.cpu = None
                    self.lock_ms = None
                    return 'cancel'
                if self.main_menu:
                    return 'menu'
                self.exit_prompt = not self.exit_prompt
                return 'navigate'
            if self.exit_prompt:
                return 'exit' if CONFIRM in actions else None
            if self.lock_ms is not None:
                self.lock_ms += dt * 1000
                if self.training and self.lock_ms >= TRAINING_LOCK_MS:
                    self.enter_training()
                    return 'training'
                if not self.training and self.lock_ms >= CPU_SELECTION_MS:
                    return self.after_characters()
            elif CONFIRM in actions:
                if self.highlighted.enabled:
                    self.player = self.highlighted
                    if self.mode == TWO_PLAYER_MODE:
                        self.selecting_player = 2
                        return 'p2_select'
                    # Training never rolls a CPU opponent; the dummy is the partner.
                    self.cpu = None if self.training else self.rng.choice(self.opponents)
                    self.lock_ms = 0
                    return 'confirm'
                return 'disabled'
            else:
                if MENU_LEFT in actions or MENU_RIGHT in actions:
                    self.index = (self.index + (-1 if MENU_LEFT in actions else 1)) % len(self.roster)
                    return 'navigate'
                if MENU_UP in actions or MENU_DOWN in actions:
                    rows = (len(self.roster)+GRID_COLUMNS-1)//GRID_COLUMNS
                    row,col = divmod(self.index,GRID_COLUMNS)
                    row = (row + (-1 if MENU_UP in actions else 1)) % rows
                    self.index = min(row*GRID_COLUMNS+col,len(self.roster)-1)
                    return 'navigate'
        elif self.state == VS_INTRO:
            if not confirm_down:
                self.vs_released = True
            if BACK in actions:
                return 'selection'
            if self.elapsed_ms >= VS_DURATION_MS or (
                    self.elapsed_ms >= VS_MINIMUM_SKIP_TIME_MS and self.vs_released and CONFIRM in actions):
                self.state = FIGHT
                return 'fight'
        elif self.state in (ROUND_OVER, MATCH_OVER):
            if BACK in actions:
                return 'selection'
            if CONFIRM in actions:
                if self.state == MATCH_OVER:
                    self.begin_vs()
                    return 'vs'
                return 'next_round'
        return None

    def update_main_menu(self, actions):
        if self.exit_prompt:
            if CONFIRM in actions:
                return 'exit'
            if BACK in actions:
                self.exit_prompt = False
                return 'cancel'
            return None
        if BACK in actions:
            self.exit_prompt = True
            return 'navigate'
        if MENU_UP in actions or MENU_DOWN in actions:
            self.menu_index = (self.menu_index + (-1 if MENU_UP in actions else 1)) % len(MENU_ITEMS)
            return 'navigate'
        if CONFIRM in actions:
            choice = MENU_ITEMS[self.menu_index][1]
            if choice == 'exit':
                self.exit_prompt = True
                return 'navigate'
            self.mode = choice
            self.to_selection()
            return 'selection'
        return None

    def update_training(self, actions):
        """Only the pause menu is driven here; fighting input goes to the Session."""
        if not self.paused:
            return None
        if BACK in actions:
            self.paused = False
            return 'resume'
        if MENU_UP in actions or MENU_DOWN in actions:
            self.pause_index = (self.pause_index + (-1 if MENU_UP in actions else 1)) % len(PAUSE_ITEMS)
            return 'navigate'
        if CONFIRM in actions:
            choice = PAUSE_ITEMS[self.pause_index][1]
            self.paused = False
            if choice == 'training_select':
                self.to_selection()
                return 'selection'
            if choice == 'menu':
                self.to_main_menu()
                return 'menu'
            return 'resume'
        return None
