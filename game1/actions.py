"""Transport-independent combat actions; existing input bits are unchanged."""
from dataclasses import dataclass
from common.input_manager import Controls

@dataclass
class ActionControls(Controls):
    skill: bool = False
    special: bool = False
    skill_held: bool | None = None

    def without_edges(self):
        return ActionControls(self.mask, skill_held=self.skill_held)
