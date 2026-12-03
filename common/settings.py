"""The only gameplay constants. Hardware damage values match match_engine.v."""
WIDTH, HEIGHT = 1280, 720
FLOOR = 575
STEP = 1 / 120
SPEED, JUMP_SPEED, GRAVITY = 310, 830, 2100
BODY_W, BODY_H = 60, 145
ROUND_SECONDS = 99
COUNTDOWN_SECONDS = 3
UP, DOWN, LEFT, RIGHT, PUNCH, KICK, BLOCK = (1 << i for i in range(7))
READY, COUNTDOWN, FIGHT, ROUND_OVER, GAME_OVER = range(5)
STATE_NAMES = ('READY', 'COUNTDOWN', 'FIGHT', 'ROUND OVER', 'GAME OVER')
# Each entry: startup, active window, recovery, reach, hit code.
ATTACKS = {'punch': (.09, .10, .22, 80, 1),
           'kick': (.16, .12, .30, 110, 2)}
DAMAGE = (0, 8, 12, 2, 3)
