"""2026-12-03: no Street Fighter screen tells the player which button to press (it is on paper)."""
import re
import unittest
from pathlib import Path

GAME = Path(__file__).resolve().parents[1]
# Screen text is upper case; these are the button / key words the removed help lines used.
HELP = re.compile(r"'[^'\n]*(?:\bENTER\b|\bESC\b|\bPUNCH /|/ PUNCH|/ KICK|KICK /|\bKEY0\b|WASD|JOYSTICK|PRESS |"
                  r"PUNCH  NEXT|PUNCH = |HITBOXES|HOLD FOR)[^'\n]*'")


class NoKeyHelpTests(unittest.TestCase):
    def test_no_button_instructions_in_screen_text(self):
        for path in sorted(GAME.glob('*.py')):
            for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
                if 'text(' in line or 'panel(' in line:
                    with self.subTest(file=path.name, line=number):
                        self.assertIsNone(HELP.search(line.split('  #')[0]), line.strip())


if __name__ == '__main__':
    unittest.main()
