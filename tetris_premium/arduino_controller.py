
import re
import serial


class ArduinoControls:
    def __init__(self, port="COM15", player=1):
        self.player = player
        self.ser = serial.Serial(
            port,
            9600,
            timeout=0
        )

        self.buffer = bytearray()
        self.previous = set()
        self.next_repeat = {}

        # Adjust these if joystick directions
        # are reversed during testing.
        self.reverse_x = False
        self.reverse_y = False

        print("Arduino connected:", port)

    def poll(self, game, now):

        # Read incoming Arduino data
        available = min(self.ser.in_waiting, 1024)

        if available:
            self.buffer.extend(
                self.ser.read(available)
            )

        # Prevent unlimited buffer growth
        if len(self.buffer) > 4096:
            self.buffer.clear()
            return

        latest = None

        while b"\n" in self.buffer:
            line, _, remainder = self.buffer.partition(b"\n")
            self.buffer = bytearray(remainder)

            text = line.decode(
                "ascii", errors="ignore"
            ).strip()

            match = re.search(
                r"X:\s*(\d+)\s*\|\s*"
                r"Y:\s*(\d+)\s*\|\s*"
                r"Buttons:\s*([01]{7})",
                text
            )

            if match:
                latest = match

            # One board with two joysticks can also send a second group:
            #   X: 512 | Y: 512 | Buttons: 0000000 | X2: 512 | Y2: 512 | Buttons2: 0000000
            second = re.search(
                r"X2:\s*(\d+)\s*\|\s*"
                r"Y2:\s*(\d+)\s*\|\s*"
                r"Buttons2:\s*([01]{7})",
                text
            )
            if second:
                self.latest2 = second

        second = getattr(self, "latest2", None)
        self.latest2 = None
        if second is not None and hasattr(game, "controller_input2"):
            game.controller_input2(int(second.group(1)), int(second.group(2)), second.group(3), now)

        if latest is None:
            return

        x = int(latest.group(1))
        y = int(latest.group(2))
        buttons = latest.group(3)



        if self.reverse_x:
            x = 1023 - x

        if self.reverse_y:
            y = 1023 - y

        if self.player == 2 and hasattr(game, 'controller_input2'):
            game.controller_input2(x, y, buttons, now)
            return

        if hasattr(game, 'controller_input'):
            game.controller_input(x, y, buttons, now)
            return

        active = set()

        # Joystick directions
        if x < 300:
            active.add("left")
        elif x > 700:
            active.add("right")

        if y < 300:
            active.add("rotate")
        elif y > 700:
            active.add("down")

        # Shield buttons A-E
        actions = [
            "rotate",
            "drop",
            "hold",
            "pause",
            "restart"
        ]

        for i, action in enumerate(actions):
            if buttons[i] == "1":
                active.add(action)

        # Continuous movement with repeat delay
        repeatable = {"left", "right", "down"}

        for action in active:
            if action not in self.previous:
                game.action(action)

                if action in repeatable:
                    self.next_repeat[action] = now + 200

            elif action in repeatable:
                if now >= self.next_repeat.get(action, now + 200):
                    game.action(action)
                    self.next_repeat[action] = now + 90

        self.previous = active

    def close(self):
        self.ser.close()
