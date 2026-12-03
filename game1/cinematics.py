"""Reusable special-ability cut-in configuration and presentation clock (no pygame).

Timing policy (explicit)
------------------------
``PAUSE`` (default): when a special is *validated* (``begin_ability`` succeeded and the
caster entered the Task 1 casting state), the arena queues a ``CutIn``.  While that
cut-in is blocking, the application loop (``Session``) does **not** call
``arena.step``: neither fighter, no cooldown, no ability timer, no projectile and no
collision advances.  Only presentation time (this clock and impact particles) moves.
When the cut-in ends, the unchanged ability timeline resumes from where it was, so the
protected interval is neither extended nor shortened in simulation time.  There is
no second combat clock: this clock only drives the overlay.

``OVERLAY``: a non-blocking alternative for a character that prefers it.  The cut-in
then ages with ordinary simulation steps and nothing is frozen.

Adding a future professor needs only a ``CinematicProfile`` in ``roster.py`` (portrait,
title, colours, theme).  Characters without one get an automatic generic profile.
"""
from dataclasses import dataclass

MIN_SECONDS, MAX_SECONDS = .5, 1.0
# Narrowly scoped extension: a 'sequence' is a character-drawn, world-freezing presentation
# (e.g. Bellows building his speaker). Only that kind may run longer than a portrait cut-in.
SEQUENCE_MIN_SECONDS, SEQUENCE_MAX_SECONDS = .8, 2.0
CUTIN, SEQUENCE = 'cutin', 'sequence'
PAUSE, OVERLAY = 'pause', 'overlay'
DEFAULT_SECONDS = .85


@dataclass(frozen=True)
class CinematicProfile:
    character_id: str
    display_name: str
    ability_title: str
    portrait: str = ''                    # relative to game1/; '' = roster VS portrait
    accent: tuple = (255, 214, 120)
    secondary: tuple = (34, 30, 52)
    theme: str = 'energy'                 # 'satellite', 'clone', 'energy' or a registered theme
    duration: float = DEFAULT_SECONDS
    subtitle: str = ''
    # Normalised (x, y, w, h) region of the portrait used for the large face close-up.
    face_box: tuple = (.25, 0.0, .5, .55)
    policy: str = PAUSE
    kind: str = CUTIN               # CUTIN (shared portrait renderer) or SEQUENCE (character-drawn)
    cues: tuple = ()                # ((presentation_time, sound_name), ...) for sequences

    @property
    def freezes_world(self):
        return self.kind == SEQUENCE and self.policy == PAUSE

    def __post_init__(self):
        if self.kind not in (CUTIN, SEQUENCE):
            raise ValueError('Cinematic kind must be CUTIN or SEQUENCE')
        low, high = (SEQUENCE_MIN_SECONDS, SEQUENCE_MAX_SECONDS) if self.kind == SEQUENCE else (MIN_SECONDS, MAX_SECONDS)
        if not low <= self.duration <= high:
            raise ValueError(f'{self.kind} duration must be between {low} and {high} seconds')
        if any(not 0 <= t <= self.duration for t, _ in self.cues):
            raise ValueError('Every presentation cue must occur during the sequence')
        if self.policy not in (PAUSE, OVERLAY):
            raise ValueError('Cut-in policy must be PAUSE or OVERLAY')
        x, y, w, h = self.face_box
        if not (0 <= x < 1 and 0 <= y < 1 and 0 < w <= 1 - x + 1e-9 and 0 < h <= 1 - y + 1e-9):
            raise ValueError('face_box must be a normalised region inside the portrait')
        if not self.ability_title or not self.display_name:
            raise ValueError('A cut-in needs a display name and an ability title')


_REGISTRY = {}


def register(profile):
    _REGISTRY[profile.character_id] = profile
    return profile


def profile_for(character_id):
    return _REGISTRY.get(character_id)


def generic_profile(character_id, display_name, ability_name, accent=(255, 214, 120), portrait=''):
    """Fallback so a newly registered professor still gets a proper cut-in."""
    title = (ability_name or 'SPECIAL').replace('_', ' ').upper()
    return CinematicProfile(character_id, display_name.upper(), title, portrait, tuple(accent))


@dataclass
class CutIn:
    owner: int
    profile: CinematicProfile
    cast_id: int
    ability: str
    age: float = 0.0

    @property
    def duration(self):
        return self.profile.duration

    @property
    def progress(self):
        return min(1.0, self.age / self.duration)

    @property
    def done(self):
        return self.age + 1e-9 >= self.duration

    @property
    def blocking(self):
        return self.profile.policy == PAUSE


class CinematicDirector:
    """Detects validated special activations once and plays their cut-ins in order."""

    def __init__(self):
        self.queue = []
        self.announced = {}
        self.played = 0
        self.cue_sounds = []
        self._cues_done = set()

    def clear(self):
        self.queue.clear()
        self.announced.clear()
        self.cue_sounds.clear()
        self._cues_done.clear()

    def observe(self, owner, fighter):
        spec = getattr(fighter, 'ability_spec', None)
        if spec is None or spec.category != 'special':
            return None
        key = (fighter.attack_id, spec.name)
        if self.announced.get(owner) == key:
            return None          # already announced: never duplicate a cut-in
        self.announced[owner] = key
        cid = getattr(fighter, 'character_id', '')
        profile = profile_for(cid) or generic_profile(cid or 'professor', cid.replace('_', ' ') or 'PROFESSOR', spec.name)
        cut = CutIn(owner, profile, fighter.attack_id, spec.name)
        self.queue.append(cut)
        self.played += 1
        return cut

    @property
    def active(self):
        return self.queue[0] if self.queue else None

    @property
    def blocking(self):
        active = self.active
        return bool(active and active.blocking)

    @property
    def freezes_world(self):
        active = self.active
        return bool(active and active.profile.freezes_world)

    def advance(self, dt):
        if self.queue:
            cut = self.queue[0]
            activation_key = (id(cut), -1)
            if activation_key not in self._cues_done:
                self._cues_done.add(activation_key)
                self.cue_sounds.append('cinematic_activate')
            cut.age += dt
            for i, (time, sound) in enumerate(cut.profile.cues):
                key = (id(cut), i)
                if key not in self._cues_done and cut.age + 1e-9 >= time:
                    self._cues_done.add(key)          # each cue plays exactly once
                    self.cue_sounds.append(sound)
            if cut.done:
                self.queue.pop(0)
                self._cues_done = {k for k in self._cues_done if k[0] != id(cut)}
