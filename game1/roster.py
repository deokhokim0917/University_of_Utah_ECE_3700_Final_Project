"""Edit this roster to add characters; paths are relative to game1/."""
from dataclasses import dataclass
from typing import Callable
from common.fighter import Fighter
from .combat import AbilityArena
from .benoit import Benoit
from .bhutta import Bhutta
from .habtamu import Habtamu
from .bellows import Bellows, CONSTRUCTION_SECONDS, CONSTRUCTION_CUES
from .fatemeh import Fatemeh, ACTIVATION_SECONDS
from .deokho import Deokho, ACTIVATION_SECONDS as DRAGON_ACTIVATION, TITLE as DEOKHO_TITLE, SEQUENCE_TIMES as SEQ
from .junho import Junho
from .cinematics import CinematicProfile, register as register_cinematic, generic_profile

ALLOW_MIRROR_MATCHES = False

@dataclass(frozen=True)
class Character:
    id: str
    name: str
    select_portrait: str
    vs_portrait: str
    factory: Callable = Fighter
    sprite_sheet: str | None = None
    enabled: bool = True
    accent: tuple = (230, 53, 83)
    color: tuple = (218, 40, 67)
    initials: str = ''
    # Imported only when a renderer is constructed, keeping headless combat usable.
    visual_class: str = ''
    # Special-ability cut-in. None = automatic generic cut-in from name/accent/portrait.
    cinematic: CinematicProfile | None = None
    # Optional epithet shown under the name on the select / VS screens ('' = none).
    title: str = ''

ROSTER = (
    # Bhutta's sprites are named animation folders (assets/bhutta/character|clones|vfx), loaded
    # by BhuttaVisuals from animation_metadata.json; the old 6x6 fighter.png atlas is retired.
    Character('professor_bhutta', 'PROFESSOR BHUTTA', 'assets/portraits/select/professor_bhutta.png',
              'assets/portraits/vs/professor_bhutta.png', factory=Bhutta,
              sprite_sheet=None, visual_class='game1.bhutta_visuals:BhuttaVisuals', accent=(255,190,84), color=(105,115,127),
              cinematic=CinematicProfile('professor_bhutta','PROFESSOR BHUTTA','SHADOW CLONES',
                  accent=(186,140,255),secondary=(60,24,120),theme='shadow',duration=.85,
                  face_box=(.31,.02,.40,.47))),
    # Task 14: Benoit's named animation pack (assets/benoit/character|bicycle|satellite|vfx|portraits),
    # drawn by BenoitVisuals (benoit_pack_visuals.py); the old 6x6 atlas is no longer loaded.
    Character('professor_benoit', 'PROFESSOR BENOIT', 'assets/portraits/select/professor_benoit.png',
              'assets/portraits/vs/professor_benoit.png', factory=Benoit,
              sprite_sheet=None, visual_class='game1.benoit_pack_visuals:BenoitVisuals', accent=(86,216,230), color=(167,177,187),
              cinematic=CinematicProfile('professor_benoit','PROFESSOR BENOIT','TRIPLE ORBITAL STRIKE',
                  portrait='assets/benoit/portraits/ultimate_cut_in/frame_000.png',
                  accent=(88,233,244),secondary=(18,64,120),theme='satellite',duration=.85,
                  face_box=(.27,.12,.40,.46))),
    Character('professor_habtamu', 'PROFESSOR HABTAMU', 'assets/habtamu/habtamu_portrait.png',
              'assets/habtamu/habtamu_portrait.png', factory=Habtamu,
              sprite_sheet=None, visual_class='game1.habtamu_visuals:HabtamuVisuals',
              accent=(255,176,64), color=(214,220,232),
              cinematic=CinematicProfile('professor_habtamu','PROFESSOR HABTAMU','MUSCLE TRANSFORMATION',
                  portrait='assets/habtamu/habtamu_muscle_portrait.png',accent=(255,196,70),secondary=(150,26,22),
                  theme='muscle',duration=.85,face_box=(.33,.0,.34,.36))),
    Character('professor_bellows', 'PROFESSOR BELLOWS', 'assets/bellows/bellows_portrait.png',
              'assets/bellows/bellows_portrait.png', factory=Bellows,
              sprite_sheet=None, visual_class='game1.bellows_visuals:BellowsVisuals',
              accent=(196,240,72), color=(128,40,48),
              # The ultimate's presentation is the world-freezing construction sequence
              # (drawn by BellowsVisuals), not a portrait cut-in.
              cinematic=CinematicProfile('professor_bellows','PROFESSOR BELLOWS','GIANT SPEAKER CONSTRUCTION',
                  portrait='assets/bellows/bellows_portrait.png',accent=(206,250,70),secondary=(70,20,28),
                  theme='construction',duration=CONSTRUCTION_SECONDS,kind='sequence',
                  # Task 10: 1.8 s hammer/wrench build; cues follow the hammer strikes and
                  # wrench turns of the construction timeline (bellows.CONSTRUCTION_CUES).
                  cues=CONSTRUCTION_CUES)),
    # The prompt's "Professor Fatima"; the supplied photo/assets spell it Fatemeh.
    Character('professor_fatemeh', 'PROFESSOR FATEMEH', 'assets/fatemeh/fatemeh_portrait.png',
              'assets/fatemeh/fatemeh_portrait.png', factory=Fatemeh,
              sprite_sheet=None, visual_class='game1.fatemeh_visuals:FatemehVisuals',
              accent=(120,200,255), color=(232,160,180),
              # Activation = world-freezing sequence that starts on the press: the shared portrait
              # cut-in band, then the circuit network forming (FatemehVisuals.draw_sequence).
              # Task 11: presented as CIRCUIT DOMINATION (ability key 'overload' unchanged).
              cinematic=CinematicProfile('professor_fatemeh','PROFESSOR FATEMEH','CIRCUIT DOMINATION',
                  portrait='assets/fatemeh/fatemeh_portrait.png',accent=(118,206,255),secondary=(92,40,170),
                  theme='circuit',duration=ACTIVATION_SECONDS,kind='sequence',
                  face_box=(.28,.0,.44,.48),
                  cues=((0.0,'circuit_form'),(.3,'zap'),(.9,'wire_plug'),(1.05,'zap'),(1.2,'circuit_form')))),
    # Deokho Kim: added alongside the professors (not a replacement).  Drill-instructor commands:
    # DeokhoCommandVisuals extends the original DeokhoVisuals (entrance / shield / attacks kept);
    # the WRONG ANSWER! ultimate opens with the shared portrait cut-in (original portrait).
    Character('deokho_kim', 'DEOKHO KIM', 'assets/deokho/deokho_portrait.png',
              'assets/deokho/deokho_portrait.png', factory=Deokho,
              sprite_sheet='assets/deokho/deokho_fighter_6x6.png',
              visual_class='game1.deokho_command_visuals:DeokhoCommandVisuals',
              accent=(232,36,48), color=(40,40,46), title=DEOKHO_TITLE,
              cinematic=CinematicProfile('deokho_kim','DEOKHO KIM','WRONG ANSWER!',
                  portrait='assets/deokho/deokho_portrait.png',accent=(236,34,44),secondary=(18,14,18),
                  theme='drill',duration=.85,
                  face_box=(.30,.04,.40,.40),
                  cues=((0.0,'shout'),))),
    # Junho: added alongside everyone else.  Name only (no title / subtitle), green accent.
    # Task 17: the supplied fighting-pose portrait (Junho_V2_Fighting_Game_Portrait.png) fitted
    # into the same 512x512 frame, aspect kept; the HUD keeps assets/junho/portraits/hud.
    Character('junho', 'Junho', 'assets/junho_selection/frame_000.png',
              'assets/junho_selection/frame_000.png', factory=Junho,
              sprite_sheet=None, visual_class='game1.junho_pack_visuals:JunhoPackVisuals',
              accent=(90,190,255), color=(30,34,40),
              # Task 16 (Junho V2): the shared portrait cut-in (opponent paused only then);
              # the world phase (slam, giant bottle, capture) is drawn by JunhoPackVisuals.
              cinematic=CinematicProfile('junho','Junho','HYDRO PRISON',
                  portrait='assets/junho/portraits/ultimate_activation/frame_000.png',accent=(110,200,255),
                  secondary=(10,40,70),theme='hydro',subtitle='',face_box=(.22,.10,.56,.50))),
)

def register_cinematics(characters):
    """Every roster professor gets a cut-in; explicit profiles win over the fallback."""
    for c in characters:
        profile = c.cinematic
        if profile is None:
            special = getattr(c.factory, 'special_spec', None)
            profile = generic_profile(c.id, c.name, special.name if special else 'special',
                                      c.accent, c.vs_portrait)
        elif not profile.portrait:
            from dataclasses import replace
            profile = replace(profile, portrait=c.vs_portrait)
        register_cinematic(profile)

register_cinematics(ROSTER)

class SelectedArena(AbilityArena):
    """Keep shared combat; use roster factories on every round reset."""
    def __init__(self, characters):
        self.characters = characters
        super().__init__()

    def reset(self):
        super().reset()
        self.fighters = [c.factory(x, facing) for c, x, facing in
                         zip(self.characters, (360, 920), (1, -1))]
        self.effects = []
