"""Santa's Forge 2.0 - drawing and controls (the rules live in forge_game.py).

Screens: the workshop hub (tabs: Workshop, Orders, Elves, Showcase), the four crafting
stations (Heat, Hammer, Quench, Wrap) and the result.
"""
import json
import math
import os
import random

import pygame

import render_cache as _rc

from forge_game import (STYLES, STYLE_NAME, STATIONS, STATION_NAME, STAR_NAMES, TABS, ELVES, INGREDIENTS,
                        ING_NAME, HEAT_GOAL, HEAT_LIMIT, workshop_level)

ROOT = os.path.dirname(os.path.abspath(__file__))
DIR = os.path.join(ROOT, 'assets', 'forge2')
W, H = 1280, 820
GOLD = (255, 214, 110)
CREAM = (255, 244, 222)
SOFT = (206, 222, 207)
RED = (255, 130, 120)
SHELVES = (222, 298, 372, 446, 520, 596, 670)          # top edge of each showcase shelf
LETTERS = ((75, 301), (337, 563), (598, 824))           # paper columns on order_board.png (900 wide)
LETTER_Y = (190, 476)
TAB_LABEL = {'workshop': 'WORKSHOP', 'orders': 'ORDERS', 'elves': 'ELVES', 'showcase': 'SHOWCASE'}


def ease(u):
    return 1 - (1 - u) ** 3


class ForgeScreen:
    def __init__(self, app):
        self.app = app
        self.cache = {}
        self.scaled_cache = {}
        try:
            with open(os.path.join(DIR, 'layout.json')) as f:
                self.layout = json.load(f)
        except (OSError, ValueError):
            self.layout = {}
        self.fx = []                     # [sprite, x, y, vx, vy, life, age, size]
        self.flash = 0
        self.shake = 0
        self.last_now = 0

    # ------------------------------------------------------------------ art
    @property
    def ok(self):
        return bool(self.layout) and self.img('forge_workshop_1') is not None

    def img(self, name):
        if name not in self.cache:
            path = os.path.join(DIR, name + '.png')
            try:
                im = pygame.image.load(path)
                try:
                    im = im.convert_alpha()
                except Exception:
                    pass
                self.cache[name] = im
            except (pygame.error, FileNotFoundError, OSError):
                self.cache[name] = None
        return self.cache[name]

    def scaled(self, name, width=None, height=None):
        src = self.img(name)
        if src is None:
            return None
        if width is None:
            width = max(1, round(src.get_width() * height / src.get_height()))
        height = height or max(1, round(src.get_height() * width / src.get_width()))
        key = (name, width, height)
        if key not in self.scaled_cache:
            self.scaled_cache[key] = pygame.transform.smoothscale(src, (width, height))
        return self.scaled_cache[key]

    def bg(self, name):
        im = self.img(name)
        if im is not None:
            self.app.screen.blit(im, (0, 0))
        else:
            self.app.backdrop('forge_room')

    def sprite(self, name, x, feet, scale, flip=False):
        meta = self.layout.get(name)
        src = self.img(name)
        if meta is None or src is None:
            return None
        w, h = meta['size']
        im = self.scaled(name, max(1, round(w * scale)), max(1, round(h * scale)))
        px = meta['pivot'][0] * scale
        if flip:
            im = pygame.transform.flip(im, True, False)
            px = im.get_width() - px
        r = im.get_rect(topleft=(round(x - px), round(feet - im.get_height())))
        self.app.screen.blit(im, r)
        return r

    def santa(self, pose, x, feet, height=330):
        ref = self.layout.get('santa_pump1', {'size': [1, 300]})['size'][1]
        return self.sprite('santa_' + pose, x, feet, height / ref)

    def elf(self, key, pose, x, feet, height=150, flip=False):
        ref = self.layout.get('elf_bellows_idle', {'size': [1, 300]})['size'][1]
        return self.sprite('elf_%s_%s' % (key, pose), x, feet, height / ref, flip)

    def icon(self, name, size, pos, center=True):
        im = self.scaled(name, size, size) if name in INGREDIENTS or name.startswith('star') else self.scaled(name, size)
        if im is None:
            return None
        r = im.get_rect(center=pos) if center else im.get_rect(topleft=pos)
        self.app.screen.blit(im, r)
        return r

    def stars(self, n, x, y, size=28, gap=4, center=True):
        total = 3 * size + 2 * gap
        x0 = x - total // 2 if center else x
        for i in range(3):
            self.icon('star%d' % ((i + 1) if i < n else 0) if n > i else 'star0', size,
                      (x0 + i * (size + gap) + size // 2, y))

    # ------------------------------------------------------------------ effects
    def burst(self, name, x, y, n=1, spread=60, rise=-120, life=700, size=70):
        for _ in range(n):
            self.fx.append([name, x + random.uniform(-spread / 3, spread / 3), y, random.uniform(-spread, spread),
                            rise * random.uniform(.6, 1.2), life * random.uniform(.8, 1.2), 0, size])

    def update_fx(self, dt):
        for p in self.fx:
            p[1] += p[3] * dt / 1000
            p[2] += p[4] * dt / 1000
            p[6] += dt
        self.fx = [p for p in self.fx if p[6] < p[5]]
        self.flash = max(0.0, self.flash - dt / 400)
        self.shake = max(0.0, self.shake - dt / 25)

    def draw_fx(self):
        for name, x, y, _, _, life, age, size in self.fx:
            im = self.scaled(name, max(4, int(size * (1 + age / life * .5))))
            if im is None:
                continue
            im = im.copy()
            im.set_alpha(int(255 * (1 - age / life)))
            self.app.screen.blit(im, im.get_rect(center=(int(x), int(y))))

    def on_event(self, ev):
        """sounds and effects for forge events (called by the frontend)"""
        f = self.app.forge
        k = ev[0]
        if k in ('station', 'finished'):
            self.fx = []                                   # a clean screen for the next station
        if k == 'pump':
            self.burst('steam', 1010, 560, 1, 30, -60, 500, 46)
        elif k == 'overheat':
            self.burst('spark', 330, 470, 3, 90, -160, 600, 80)
            self.shake = 6
        elif k == 'impact':
            self.flash = 1.0 if ev[1] >= 2 else .4
            self.shake = 8 if ev[1] == 3 else 4
            bx, by = getattr(self, 'block_point', (560, 520))
            self.burst('spark', bx, by, 2 + ev[1], 120, -200, 600, 90)
        elif k == 'quench':
            self.burst('steam', 640, 420, 6, 120, -140, 1400, 150)
        elif k == 'wrap' and not ev[1]:
            self.shake = 6
        elif k == 'finished' and ev[1]:
            self.burst('frost', 930, 150, 4, 160, -40, 1200, 50)

    # ------------------------------------------------------------------ input
    def action(self, key):
        app, f = self.app, self.app.forge
        ph = f.phase
        if key == 'D':
            app.pause()
            return
        if ph == 'select':
            if key == 'up':
                f.switch_tab(-1)
            elif key == 'down':
                f.switch_tab(1)
            elif key in ('left', 'right'):
                f.browse(-1 if key == 'left' else 1)
                app.audio.play('move')
            elif key in ('A', 'confirm'):
                f.activate()
            elif key == 'C':
                if TABS[f.tab] == 'showcase':
                    f.activate()
                else:
                    f.equip()
            elif key in ('B', 'back'):
                app.save()
                app.change('menu', 3)
        elif ph == 'heat':
            if key in ('A', 'B', 'confirm', 'up'):
                f.pump()
            elif key == 'back':
                app.pause()
        elif ph == 'hammer':
            if key in ('A', 'B', 'confirm'):
                f.strike()
            elif key == 'back':
                app.pause()
        elif ph == 'quench':
            if key in ('A', 'B', 'confirm', 'down'):
                f.dunk()
            elif key == 'back':
                app.pause()
        elif ph == 'wrap':
            if key in ('up', 'down', 'left', 'right'):
                f.press(key)
            elif key == 'back':
                app.pause()
        elif ph == 'result':
            if key in ('A', 'B', 'confirm', 'back'):
                f.acknowledge()

    # ------------------------------------------------------------------ drawing
    def render(self):
        app, f = self.app, self.app.forge
        dt = max(0, min(100, app.now - self.last_now)) if self.last_now else 16
        self.last_now = app.now
        if not f.paused:
            self.update_fx(dt)
        ph = f.phase
        if ph == 'select':
            self.render_hub()
        elif ph == 'result':
            self.render_result()
        else:
            {'heat': self.render_heat, 'hammer': self.render_hammer,
             'quench': self.render_quench, 'wrap': self.render_wrap}[ph]()
            self.render_steps()
        self.draw_fx()
        if self.flash > 0:
            s = pygame.Surface((W, H), pygame.SRCALPHA)
            s.fill((255, 230, 180, int(70 * self.flash)))
            app.screen.blit(s, (0, 0))

    # ---- shared pieces
    def inventory_bar(self, x=20, y=742):
        app, p = self.app, self.app.progress
        r = pygame.Rect(x, y, 660, 60)
        app.screen.blit(_rc.box(r.size, (8, 18, 14, 215), 12), r)
        pygame.draw.rect(app.screen, (150, 120, 70), r, 2, border_radius=12)
        app.material_line(str(p['materials']), (r.x + 14, r.y + 14), 28, GOLD, icon=32)
        for i, k in enumerate(INGREDIENTS):
            cx = r.x + 160 + i * 82
            self.icon(k, 36, (cx, r.centery))
            app.text(str(p['inv'].get(k, 0)), (cx + 22, r.y + 22), 20, CREAM, bold=True)

    def message(self, y, width=500, x=962):
        app = self.app
        words = app.forge.message.split()
        lines, line = [], ''
        for w in words:
            t = (line + ' ' + w).strip()
            if app.font(17).size(t)[0] > width:
                lines.append(line)
                line = w
            else:
                line = t
        lines.append(line)
        for i, l in enumerate(lines[:3]):
            app.text(l, (x, y + i * 24), 17, (221, 227, 208), center=True)

    def render_steps(self):
        app, f = self.app, self.app.forge
        x0 = W // 2 - (4 * 158 - 8) // 2
        for i, st in enumerate(STATIONS):
            r = pygame.Rect(x0 + i * 158, 14, 150, 40)
            cur = i == f.station
            done = st in f.points
            col = (36, 70, 52) if done else (60, 40, 20) if cur else (16, 22, 20)
            app.screen.blit(_rc.box(r.size, col + (225,), 20), r)
            pygame.draw.rect(app.screen, GOLD if cur else (120, 100, 60), r, 3 if cur else 1, border_radius=20)
            label = '%d %s' % (i + 1, STATION_NAME[st])
            if done:
                label += '  %d/%d' % (f.points[st], 9 if st == 'hammer' else 3)
            app.text(label, r.center, 17, CREAM if cur or done else (150, 160, 150), center=True, bold=True) if False else \
                app.centered_label(label, r, 17, CREAM if cur or done else (150, 160, 150), margin=16)
        lv = app.progress['levels'][f.style]
        what = 'Polishing %s (masterwork)' % STYLE_NAME[f.style] if f.polish else \
            'Forging %s   /   level %d  ->  %d' % (STYLE_NAME[f.style], lv, lv + 1)
        app.text(what, (W // 2, 62), 17, (236, 230, 210), center=True, bold=True)
        if f.done_ms is not None and f.station < len(STATIONS):
            st = STATIONS[f.station]
            pts = f.points.get(st, 0)
            top = 9 if st == 'hammer' else 3
            u = min(1.0, f.done_ms / 250)
            word = 'PERFECT!' if pts == top else 'GREAT!' if pts >= top * .6 else 'OK' if pts else 'MISSED'
            im, _ = app.ink(word, 56, GOLD if pts == top else CREAM if pts else RED, True)
            k = 1.5 - .5 * ease(u)
            im = pygame.transform.scale(im, (int(im.get_width() * k), int(im.get_height() * k)))
            app.screen.blit(im, im.get_rect(center=(W // 2, 160)))
            app.text('%d / %d points' % (pts, top), (W // 2, 205), 22, CREAM, center=True, bold=True)

    def hint(self, text):
        self.app.text(text, (W // 2, H - 30), 18, (250, 235, 206), center=True, bold=True)

    # ---- hub
    def render_hub(self):
        app, f, p = self.app, self.app.forge, self.app.progress
        tab = TABS[f.tab]
        lvl = workshop_level(p)
        if tab == 'showcase':
            self.bg('forge_showcase')
        else:
            self.bg('forge_workshop_%d' % lvl)
        if tab != 'showcase':
            app.text("Santa's Forge", (40, 24), 42, (255, 237, 186), bold=True)
            nxt = {1: 'Upgrade 4 levels in total to grow the workshop.', 2: 'Upgrade 10 levels in total for the grand workshop.',
                   3: 'The grand workshop! Fully decorated.'}[lvl]
            app.text('Workshop level %d / 3   -   %s' % (lvl, nxt), (42, 84), 16, (238, 234, 215), bold=True)
        if tab == 'workshop':
            self.hub_left()
            self.panel_workshop()
        elif tab == 'orders':
            self.hub_orders()
        elif tab == 'elves':
            self.hub_elves()
        else:
            self.hub_showcase()
        self.inventory_bar()
        if tab != 'showcase':
            self.tabs(pygame.Rect(700, 22, 560, 46))
        app.text('Joystick up/down: tabs    left/right: choose    A: select    C: equip    B: back',
                 (W // 2, H - 14), 15, (250, 235, 206), center=True, bold=True)

    def tabs(self, r):
        app, f = self.app, self.app.forge
        w = r.w // len(TABS)
        for i, t in enumerate(TABS):
            tr = pygame.Rect(r.x + i * w, r.y, w - 6, r.h)
            sel = i == f.tab
            app.screen.blit(_rc.box(tr.size, (70, 46, 22, 235) if sel else (14, 24, 20, 220), 10), tr)
            pygame.draw.rect(app.screen, GOLD if sel else (110, 96, 64), tr, 3 if sel else 1, border_radius=10)
            app.centered_label(TAB_LABEL[t], tr, 17, CREAM if sel else (160, 170, 160), margin=12)

    def hub_left(self):
        app, p = self.app, self.app.progress
        t = app.now / 1000.0
        pose = ('wave', 'thumbs', 'laugh', 'scratch')[int(t / 3.2) % 4]
        self.santa(pose, 330, 720, 330)
        spots = {'bellows': (120, 730), 'hammer': (540, 735), 'polish': (630, 712)}
        for i, (key, *_r) in enumerate(ELVES):
            if p['elves'].get(key):
                x, y = spots[key]
                asleep = int(t / 7 + i * 2.3) % 3 == 0
                self.elf(key, 'sleep' if asleep else ('work' if int(t * 2 + i) % 4 == 0 else 'idle'), x, y, 140)

    def panel(self, r):
        self.app.panel(r)

    def panel_workshop(self):
        app, f, p = self.app, self.app.forge, self.app.progress
        r = pygame.Rect(700, 76, 560, 652)
        self.panel(r)
        cx = r.centerx
        name = STYLES[f.selection][1]
        app.text(name, (cx, r.y + 18), 28, CREAM, center=True, bold=True)
        app.ui_button(pygame.Rect(r.x + 18, r.y + 14, 54, 46), '<', 'left', size=22)
        app.ui_button(pygame.Rect(r.right - 72, r.y + 14, 54, 46), '>', 'right', size=22)
        if f.style == 'snow':
            line = 'Original set'
        else:
            line = 'Level %d / 3' % f.level
        if p['equipped'] == f.style:
            line += '   /   Equipped'
        app.text(line, (cx, r.y + 70), 18, (179, 218, 205), center=True, bold=True)
        if f.style != 'snow':
            self.stars(p['stars'][f.style], cx, r.y + 112, 30)
        for i, color in enumerate(app.g['COLORS'][1:8]):
            tile = app.skins.tile(color, 46, f.style, max(1, f.level))
            app.screen.blit(tile, (r.x + 72 + i * 60, r.y + 140))
        app.fit_text(STYLES[f.selection][2], (r.x + 30, r.y + 200), r.w - 60, 18)
        y = r.y + 240
        price = f.price()
        if price is None:
            app.text("Santa's classic set. Always ready to equip.", (cx, y + 10), 18, SOFT, center=True, bold=True)
            label = 'Equip original'
        else:
            mats, ing, polish = price
            head = 'Polish the masterwork (better star, same level)' if polish else 'Upgrade to level %d needs:' % (f.level + 1)
            app.text(head, (cx, y), 18, GOLD, center=True, bold=True)
            items = [('materials', mats, p['materials'])] + [(k, n, p['inv'].get(k, 0)) for k, n in ing.items()]
            total_w = len(items) * 118
            x = cx - total_w // 2
            for k, need, have in items:
                ok = have >= need
                if k == 'materials':
                    im = app.ui_img('material_icon', 40)
                    if im:
                        app.screen.blit(im, im.get_rect(center=(x + 24, y + 54)))
                else:
                    self.icon(k, 40, (x + 24, y + 54))
                app.text('%d/%d' % (have, need), (x + 50, y + 42), 22, CREAM if ok else RED, bold=True)
                x += 118
            label = 'Polish masterwork' if polish else 'Forge upgrade'
        sel = True
        app.ui_button(pygame.Rect(r.x + 24, r.y + 350, r.w - 48, 70), label, 'A', sel, size=28)
        app.ui_button(pygame.Rect(r.x + 24, r.y + 432, (r.w - 60) // 2, 56), 'Equip', 'C', size=22)
        app.ui_button(pygame.Rect(r.x + 36 + (r.w - 60) // 2, r.y + 432, (r.w - 60) // 2, 56), 'Back', 'B', size=22)
        self.message(r.y + 512, r.w - 50, cx)
        crafted = sum(p['levels'].values())
        app.text('Sets upgraded: %d levels   /   Orders delivered: %d' % (crafted, p['orders_done']),
                 (cx, r.bottom - 34), 15, (170, 180, 170), center=True, bold=True)

    def hub_orders(self):
        app, f, p = self.app, self.app.forge, self.app.progress
        o = f.orders()
        board = self.scaled('order_board', 660)
        br = pygame.Rect(20, 120, 660, 430) if board is None else board.get_rect(topleft=(20, 128))
        if board is not None:
            app.screen.blit(board, br)
        k = br.w / 900.0
        for i, order in enumerate(o['list']):
            x0, x1 = LETTERS[i]
            lr = pygame.Rect(br.x + int(x0 * k), br.y + int(LETTER_Y[0] * k), int((x1 - x0) * k), int((LETTER_Y[1] - LETTER_Y[0]) * k))
            ink = (60, 44, 32)
            app.paper(order['who'], (lr.centerx, lr.y + 12), 17, ink, center=True, bold=True)
            app.paper('wants a', (lr.centerx, lr.y + 38), 14, (110, 90, 70), center=True)
            nm = STYLE_NAME[order['style']]
            app.paper(nm, (lr.centerx, lr.y + 58), 17 if app.font(17, True).size(nm)[0] < lr.w - 10 else 14, (150, 40, 40), center=True, bold=True)
            app.paper('set', (lr.centerx, lr.y + 82), 14, (110, 90, 70), center=True)
            self.stars(order['stars'], lr.centerx, lr.y + 122, 26, 3)
            app.paper('+%d' % order['reward']['materials'], (lr.centerx - 30, lr.y + 148), 16, ink, center=True, bold=True)
            self.icon(order['reward']['ing'], 28, (lr.centerx + 22, lr.y + 158))
            app.paper('x%d' % order['reward']['n'], (lr.centerx + 48, lr.y + 150), 14, ink, center=True, bold=True)
            if o['done'][i]:
                from campus_events import art_scaled
                st = art_scaled('stamp_right', 110)
                if st is not None:
                    app.screen.blit(st, st.get_rect(center=(lr.centerx, lr.centery)))
            if i == f.order_sel:
                pygame.draw.rect(app.screen, GOLD, lr.inflate(12, 12), 4, border_radius=8)
        # details
        r = pygame.Rect(700, 76, 560, 652)
        self.panel(r)
        cx = r.centerx
        order = o['list'][f.order_sel]
        app.text("TODAY'S ORDERS", (cx, r.y + 20), 28, GOLD, center=True, bold=True)
        app.text('New letters arrive every day. Same letters for everyone.', (cx, r.y + 64), 15, SOFT, center=True)
        app.text(order['who'], (cx, r.y + 110), 28, CREAM, center=True, bold=True)
        app.text('wants a %s set %s.' % (STYLE_NAME[order['style']], order['why']), (cx, r.y + 156), 18, SOFT, center=True, bold=True)
        app.text('Quality needed:', (cx, r.y + 200), 17, GOLD, center=True, bold=True)
        self.stars(order['stars'], cx, r.y + 244, 40, 6)
        app.text('%s star or better' % STAR_NAMES[order['stars']], (cx, r.y + 274), 16, SOFT, center=True)
        app.text('Reward:', (cx, r.y + 312), 17, GOLD, center=True, bold=True)
        app.material_line('+%d   +%d %s' % (order['reward']['materials'], order['reward']['n'], ING_NAME[order['reward']['ing']].lower()),
                          (cx, r.y + 340), 20, CREAM, center=True, icon=30)
        done = o['done'][f.order_sel]
        app.ui_button(pygame.Rect(r.x + 24, r.y + 400, r.w - 48, 70), 'Delivered!' if done else 'Take this order', 'A', not done, size=26)
        app.text('Forge the set with the right star and the order is delivered automatically.',
                 (cx, r.y + 492), 15, (190, 200, 190), center=True)
        self.message(r.y + 530, r.w - 50, cx)

    def hub_elves(self):
        app, f, p = self.app, self.app.forge, self.app.progress
        t = app.now / 1000.0
        for i, (key, name, perk, mats, ing) in enumerate(ELVES):
            x = 140 + i * 200
            hired = p['elves'].get(key)
            pose = ('cheer' if int(t * 1.5 + i) % 3 == 0 else 'idle') if hired else ('work' if i == f.elf_sel and int(t * 2) % 2 else 'idle')
            rr = self.elf(key, pose, x, 690, 190)
            if not hired and rr:
                tag = pygame.Rect(0, 0, 120, 30)
                tag.midtop = (x, 698)
                pygame.draw.rect(app.screen, (40, 26, 16), tag, border_radius=8)
                pygame.draw.rect(app.screen, GOLD, tag, 2, border_radius=8)
                app.centered_label('FOR HIRE', tag, 15, GOLD, margin=8)
            elif rr:
                app.text('HIRED', (x, 700), 17, (150, 230, 160), center=True, bold=True)
            if i == f.elf_sel:
                pygame.draw.polygon(app.screen, GOLD, [(x, 470), (x - 14, 450), (x + 14, 450)])
        key, name, perk, mats, ing = ELVES[f.elf_sel]
        r = pygame.Rect(700, 76, 560, 652)
        self.panel(r)
        cx = r.centerx
        app.text(name, (cx, r.y + 20), 28, CREAM, center=True, bold=True)
        self.elf(key, 'work', cx, r.y + 300, 220)
        app.fit_text(perk, (r.x + 30, r.y + 318), r.w - 60, 19, SOFT)
        hired = p['elves'].get(key)
        if hired:
            app.text('Working in your workshop.', (cx, r.y + 372), 20, (150, 230, 160), center=True, bold=True)
        else:
            app.text('Hire for:', (cx, r.y + 360), 17, GOLD, center=True, bold=True)
            items = [('materials', mats, p['materials'])] + [(k, n, p['inv'].get(k, 0)) for k, n in ing.items()]
            x = cx - len(items) * 118 // 2
            for k, need, have in items:
                if k == 'materials':
                    im = app.ui_img('material_icon', 40)
                    if im:
                        app.screen.blit(im, im.get_rect(center=(x + 24, r.y + 410)))
                else:
                    self.icon(k, 40, (x + 24, r.y + 410))
                app.text('%d/%d' % (have, need), (x + 50, r.y + 398), 22, CREAM if have >= need else RED, bold=True)
                x += 118
        app.ui_button(pygame.Rect(r.x + 24, r.y + 448, r.w - 48, 70), 'Hired' if hired else 'Hire', 'A', not hired, size=26)
        self.message(r.y + 540, r.w - 50, cx)

    def hub_showcase(self):
        app, f, p = self.app, self.app.forge, self.app.progress
        sets = STYLES[1:]
        for i, (key, nm, _) in enumerate(sets):
            y = SHELVES[i]
            lv = p['levels'][key]
            for j, color in enumerate(app.g['COLORS'][1:8]):
                x = 590 + j * 37
                if lv:
                    app.screen.blit(app.skins.tile(color, 34, key, lv), (x, y - 38))
                else:
                    s = pygame.Surface((34, 34), pygame.SRCALPHA)
                    s.fill((20, 12, 6, 130))
                    pygame.draw.rect(s, (200, 170, 110, 90), s.get_rect(), 1)
                    app.screen.blit(s, (x, y - 38))
            if lv:
                self.stars(p['stars'][key], 920, y - 20, 20, 2)
            else:
                app.text('?', (920, y - 40), 28, (190, 170, 120), center=True, bold=True)
            if i == f.shelf_sel:
                pygame.draw.rect(app.screen, GOLD, (578, y - 46, 390, 46), 3, border_radius=6)
        r = pygame.Rect(18, 110, 340, 470)
        self.panel(r)
        key, nm, desc = sets[f.shelf_sel]
        lv = p['levels'][key]
        app.text('SHOWCASE', (r.centerx, r.y + 18), 28, GOLD, center=True, bold=True)
        app.text('Every set you have forged.', (r.centerx, r.y + 62), 15, SOFT, center=True)
        app.text(nm, (r.centerx, r.y + 110), 28, CREAM, center=True, bold=True)
        app.text(('Level %d / 3' % lv) if lv else 'Not forged yet', (r.centerx, r.y + 156), 18, (179, 218, 205), center=True, bold=True)
        if lv:
            self.stars(p['stars'][key], r.centerx, r.y + 204, 36)
            app.text('Best quality: %s' % STAR_NAMES[p['stars'][key]], (r.centerx, r.y + 232), 15, SOFT, center=True)
        app.fit_text(desc, (r.x + 24, r.y + 262), r.w - 48, 17)
        if lv:
            app.ui_button(pygame.Rect(r.x + 24, r.y + 320, r.w - 48, 62),
                          'Equipped' if p['equipped'] == key else 'Equip', 'A', p['equipped'] != key, size=24)
        self.message(r.y + 400, r.w - 40, r.centerx)
        self.tabs(pygame.Rect(700, 22, 560, 46))

    # ---- stations
    def render_heat(self):
        app, f = self.app, self.app.forge
        self.bg('forge_station_heat')
        sx = int(math.sin(app.now / 20) * self.shake)
        idx = 0 if f.temp < .3 else 1 if f.temp < .5 else 2 if f.temp < .72 else 3 if f.temp < .95 else 4
        self.icon('heat%d' % idx, 250, (330 + sx, 520))
        if idx >= 3:
            glow = pygame.Surface((300, 300), pygame.SRCALPHA)
            pygame.draw.circle(glow, (255, 200, 90, 40 if idx == 3 else 70), (150, 150), 140)
            app.screen.blit(glow, (190 + sx, 360))
        # santa at the bellows
        pose = 'pump3' if f.pump_t < 140 else 'pump2' if f.pump_t < 300 else 'pump1'
        self.santa(pose, 1080, 770, 340)
        if f.elf('bellows'):
            self.elf('bellows', 'work' if int(app.now / 400) % 2 else 'idle', 880, 780, 130)
        # dial
        dc = (700, 300)
        size = 260
        dial = self.scaled('dial', size)
        if dial is not None:
            app.screen.blit(dial, dial.get_rect(center=dc))
        lo, hi = f.heat_zone()
        rad = int(size * .36)
        rect = pygame.Rect(dc[0] - rad, dc[1] - rad, rad * 2, rad * 2)

        def phi(v):
            th = -135 + 270 * v
            return math.radians(90 - th)
        pygame.draw.arc(app.screen, (255, 230, 120), rect, phi(hi), phi(lo), 12)
        pygame.draw.arc(app.screen, (255, 90, 60), rect, phi(1.0), phi(.95), 12)
        needle = self.img('needle')
        if needle is not None:
            nh = int(size * .42)
            nw = max(4, round(needle.get_width() * nh / needle.get_height()))
            n = self.scaled('needle', nw, nh)
            th = -135 + 270 * min(1.05, f.temp)
            rot = pygame.transform.rotate(n, -th)
            off = (0, nh / 2 - nw / 2)
            a = math.radians(-th)
            vx = off[0] * math.cos(a) + off[1] * math.sin(a)
            vy = -off[0] * math.sin(a) + off[1] * math.cos(a)
            app.screen.blit(rot, rot.get_rect(center=(int(dc[0] - vx), int(dc[1] - vy))))
        # progress
        bar = pygame.Rect(520, 460, 360, 22)
        pygame.draw.rect(app.screen, (20, 12, 8), bar, border_radius=8)
        pygame.draw.rect(app.screen, (255, 170, 70), (bar.x, bar.y, int(bar.w * min(1, f.zone_ms / HEAT_GOAL)), bar.h), border_radius=8)
        pygame.draw.rect(app.screen, GOLD, bar, 2, border_radius=8)
        app.text('HOT ZONE  %.1f / %.1f s' % (f.zone_ms / 1000, HEAT_GOAL / 1000), (bar.centerx, bar.bottom + 6), 16, CREAM, center=True, bold=True)
        left = max(0, HEAT_LIMIT - f.t) / 1000
        app.text('%.0f s left' % math.ceil(left), (bar.centerx, bar.bottom + 30), 15, SOFT, center=True, bold=True)
        if f.temp > .95:
            app.text('TOO HOT!', (330, 380), 42, RED, center=True, bold=True)
        elif f.temp < lo and f.t > 800:
            app.text('Pump!', (330, 390), 28, CREAM, center=True, bold=True)
        self.hint('A / ENTER: pump the bellows    Keep the needle in the gold zone (not in the red!)')

    HAMMER_SANTA = (330, 735, 360)        # santa x, feet, height on the hammer station
    HAMMER_ANVIL = (560, 890, 430)        # anvil centre x, stump bottom, width

    def render_hammer(self):
        app, f = self.app, self.app.forge
        swing = f.swing_ms if f.swinging else None
        if self.img('forge_station_hammer') is None or self.img('anvil_low') is None:
            app.backdrop('forge_room')                     # older art: the original forge room scene
            app.forge_visual.draw(app.screen, app.now, app.skins, f.style, max(1, f.level), swing, f.pending_quality or 0)
        else:
            self.bg('forge_station_hammer')
            ax, ab, aw = self.HAMMER_ANVIL
            anvil = self.scaled('anvil_low', aw)
            ar = anvil.get_rect(midbottom=(ax, ab))
            app.screen.blit(anvil, ar)
            # the hot block sits on the flat face of the anvil
            glow = 3 if not f.strikes else 2 + (len(f.strikes) < 3)
            tile = app.skins.tile(app.g['COLORS'][1 + len(f.strikes) % 7], 54, f.style, max(1, f.level))
            br = tile.get_rect(midbottom=(ar.x + int(ar.w * .23), ar.y + int(ar.h * .07)))
            halo = pygame.Surface((110, 70), pygame.SRCALPHA)
            pygame.draw.ellipse(halo, (255, 170, 60, 70 if glow >= 3 else 40), halo.get_rect())
            app.screen.blit(halo, halo.get_rect(center=br.center))
            app.screen.blit(tile, br)
            if swing is None:
                pose = 'raise'
            else:
                pose = 'down' if swing < 200 else 'hit' if swing < 520 else 'raise'
            sx, sf, sh = self.HAMMER_SANTA
            self.santa(pose, sx, sf, sh)
            self.block_point = br.center
        if f.elf('hammer'):
            self.elf('hammer', 'work' if f.swinging else 'idle', 820, 780, 130)
        r = pygame.Rect(700, 230, 520, 230)
        self.panel(r)
        cx = r.centerx
        app.text('Strike %d / 3' % min(3, len(f.strikes) + (0 if f.swinging else 1)), (cx, r.y + 16), 28, CREAM, center=True, bold=True)
        bar = pygame.Rect(r.x + 40, r.y + 84, r.w - 80, 30)
        pygame.draw.rect(app.screen, (8, 24, 26), bar, border_radius=8)
        k = 1.4 if f.elf('hammer') else 1.0
        for width, col in ((.26, (40, 80, 66)), (.16, (60, 118, 99)), (.06, (243, 198, 109))):
            w = width * k
            pygame.draw.rect(app.screen, col, (bar.x + round((f.target - w) * bar.w), bar.y, round(2 * w * bar.w), bar.h), border_radius=6)
        x = bar.x + round(f.position * bar.w)
        pygame.draw.rect(app.screen, (255, 249, 224), (x - 3, bar.y - 9, 6, bar.h + 18), border_radius=2)
        for i in range(3):
            q = f.strikes[i] if i < len(f.strikes) else None
            self.icon('star%d' % q if q else 'star0', 46, (cx - 60 + i * 60, r.y + 170))
        self.hint('A / ENTER: strike when the marker is in the gold')

    def render_quench(self):
        app, f = self.app, self.app.forge
        self.bg('forge_station_quench')
        self.santa('proud' if f.done_ms is not None and f.quench_q else 'tongs1', 190, 780, 330)
        x, y = 640, 250
        if f.dunk_ms is not None:
            u = min(1.0, f.dunk_ms / 350)
            y += int(ease(u) * 190)
        g = f.glow
        idx = 4 if g > .9 else 3 if g > .65 else 2 if g > .38 else 1 if g > .15 else 0
        if f.dunk_ms is not None and f.dunk_ms > 350:
            idx = 0
        if f.dunk_ms is None or f.dunk_ms < 420:
            self.icon('heat%d' % idx, 220, (x, y))
        # glow meter
        bar = pygame.Rect(390, 640, 500, 28)
        for i in range(bar.w):
            v = i / bar.w
            c = (int(90 + 165 * v), int(90 + 150 * max(0, v - .3) / .7), int(100 * max(0, v - .75) / .25 + 60 * (1 - v)))
            pygame.draw.line(app.screen, c, (bar.x + i, bar.y), (bar.x + i, bar.bottom))
        for width, col in ((.2, (60, 118, 99)), (.12, (120, 190, 140)), (.05, GOLD)):
            pygame.draw.rect(app.screen, col, (bar.x + round((.5 - width) * bar.w), bar.y - 6, round(2 * width * bar.w), 6))
        mx = bar.x + round(min(1, g) * bar.w)
        pygame.draw.polygon(app.screen, CREAM, [(mx, bar.y - 4), (mx - 10, bar.y - 22), (mx + 10, bar.y - 22)])
        pygame.draw.rect(app.screen, (40, 30, 20), bar, 2)
        app.text('cold', (bar.x - 40, bar.y + 4), 16, SOFT, bold=True)
        app.text('white hot', (bar.right + 10, bar.y + 4), 16, SOFT, bold=True)
        if f.dunk_ms is None and f.t < 600:
            app.text('Ready...', (W // 2, 120), 28, CREAM, center=True, bold=True)
        self.hint('A / ENTER: dunk it when the marker reaches the gold (orange glow)')

    def render_wrap(self):
        app, f = self.app, self.app.forge
        self.bg('forge_station_wrap')
        self.santa('laugh' if f.seq_i >= len(f.seq) else 'thumbs', 170, 780, 320)
        if f.elf('polish'):
            self.elf('polish', 'work' if int(app.now / 350) % 2 else 'idle', 1110, 760, 150)
        # the gift: the set's own blocks, then the ribbon goes on
        cx, cy, t = 650, 560, 62
        cols = app.g['COLORS'][1:8]
        for i in range(4):
            app.screen.blit(app.skins.tile(cols[(i * 2) % 7], t, f.style, max(1, f.level + (0 if f.polish else 1))),
                            (cx - t + (i % 2) * t, cy - t + (i // 2) * t))
        red = (200, 30, 40)
        n = f.seq_i
        if n >= 1:
            pygame.draw.rect(app.screen, red, (cx - 9, cy - t, 18, t * 2))
        if n >= 3:
            pygame.draw.rect(app.screen, red, (cx - t, cy - 9, t * 2, 18))
        if n >= 5:
            pygame.draw.polygon(app.screen, red, [(cx, cy - t), (cx - 40, cy - t - 30), (cx - 36, cy - t + 6)])
            pygame.draw.polygon(app.screen, red, [(cx, cy - t), (cx + 40, cy - t - 30), (cx + 36, cy - t + 6)])
            pygame.draw.circle(app.screen, (240, 60, 60), (cx, cy - t), 12)
        # arrows to press
        shake = int(math.sin(app.now / 15) * 6) if f.wrong_t < 250 else 0
        x0 = W // 2 - (len(f.seq) * 100) // 2
        for i, d in enumerate(f.seq):
            r = pygame.Rect(x0 + i * 100 + (shake if i == f.seq_i else 0), 150, 86, 86)
            done = i < f.seq_i
            cur = i == f.seq_i
            col = (40, 110, 60) if done else (90, 30, 30) if cur and f.wrong_t < 250 else (70, 46, 22) if cur else (20, 26, 22)
            pygame.draw.rect(app.screen, col, r, border_radius=14)
            pygame.draw.rect(app.screen, GOLD if cur else (120, 100, 60), r, 4 if cur else 2, border_radius=14)
            c = r.center
            s = 26
            pts = {'up': [(c[0], c[1] - s), (c[0] - s, c[1] + s // 2), (c[0] + s, c[1] + s // 2)],
                   'down': [(c[0], c[1] + s), (c[0] - s, c[1] - s // 2), (c[0] + s, c[1] - s // 2)],
                   'left': [(c[0] - s, c[1]), (c[0] + s // 2, c[1] - s), (c[0] + s // 2, c[1] + s)],
                   'right': [(c[0] + s, c[1]), (c[0] - s // 2, c[1] - s), (c[0] - s // 2, c[1] + s)]}[d]
            pygame.draw.polygon(app.screen, (150, 230, 160) if done else CREAM, pts)
        bar = pygame.Rect(W // 2 - 250, 252, 500, 12)
        left = max(0, 1 - f.t / f.wrap_limit())
        pygame.draw.rect(app.screen, (30, 20, 14), bar, border_radius=6)
        pygame.draw.rect(app.screen, GOLD if left > .3 else RED, (bar.x, bar.y, int(bar.w * left), bar.h), border_radius=6)
        if f.mistakes:
            app.text('Tangled ribbon x%d' % f.mistakes, (W // 2, 274), 16, RED, center=True, bold=True)
        self.hint('Joystick / arrow keys: press the arrows in order')

    # ---- result
    def render_result(self):
        app, f, p = self.app, self.app.forge, self.app.progress
        res = f.result
        self.bg('forge_station_anvil')
        t = app.now / 1000.0
        if res['success']:
            pose = ('cheer', 'laugh', 'proud', 'thumbs')[int(t / .9) % 4]
        else:
            pose = 'soot' if int(t / 1.6) % 2 == 0 else 'scratch'
        self.santa(pose, 300, 780, 380)
        r = pygame.Rect(620, 40, 620, 690)
        self.panel(r)
        cx = r.centerx
        title = ('MASTERWORK POLISHED!' if res['polish'] else 'UPGRADE COMPLETE!') if res['success'] else 'THE BLOCK CRACKED!'
        app.text(title, (cx, r.y + 18), 42, GOLD if res['success'] else RED, center=True, bold=True)
        app.text('%s  /  level %d' % (STYLE_NAME[res['style']], res['level']), (cx, r.y + 78), 20, CREAM, center=True, bold=True)
        for i in range(3):
            show = i < res['stars']
            pop = min(1.0, max(0.0, (app.now - getattr(self, 'result_at', app.now)) / 300 - i * .6)) if show else 1
            size = int(70 * (1.4 - .4 * ease(pop))) if show else 70
            self.icon('star%d' % ((i + 1) if show else 0), size, (cx - 90 + i * 90, r.y + 150))
        app.text('%s star' % STAR_NAMES[res['stars']] if res['stars'] else 'Needs 7 points for a bronze star',
                 (cx, r.y + 196), 18, SOFT, center=True, bold=True)
        if res['success']:
            for i, color in enumerate(app.g['COLORS'][1:8]):
                app.screen.blit(app.skins.tile(color, 40, res['style'], max(1, res['level'])), (cx - 7 * 26 + i * 52, r.y + 226))
        rows = [('Heat', res['points'].get('heat', 0), 3), ('Hammer', res['points'].get('hammer', 0), 9),
                ('Quench', res['points'].get('quench', 0), 3), ('Wrap', res['points'].get('wrap', 0), 3)]
        y = r.y + 290
        for name, pts, top in rows:
            app.text(name, (r.x + 140, y), 20, SOFT, bold=True)
            app.text('%d / %d' % (pts, top), (r.right - 140, y), 20, CREAM, bold=True)
            pygame.draw.rect(app.screen, (20, 34, 30), (r.x + 260, y + 6, 180, 12), border_radius=6)
            pygame.draw.rect(app.screen, GOLD, (r.x + 260, y + 6, int(180 * pts / top), 12), border_radius=6)
            y += 32
        app.text('Total  %d / 18' % res['total'], (cx, y + 4), 24, GOLD, center=True, bold=True)
        y += 44
        lines = []
        if res['success']:
            lines.append('Used %d materials and the ingredients.' % res['cost'])
            if res['refund']:
                lines.append("Gold star! Santa gives back %d materials." % res['refund'])
        else:
            lines.append('Lost %d materials. Ingredients are safe. Try again!' % res['cost'])
        o = f.orders()
        for i in res['delivered']:
            od = o['list'][i]
            lines.append('Order delivered to %s! +%d materials, +%d %s' % (od['who'], od['reward']['materials'], od['reward']['n'],
                                                                         ING_NAME[od['reward']['ing']].lower()))
        for i, l in enumerate(lines[:4]):
            app.fit_text(l, (r.x + 40, y + i * 26), r.w - 80, 17, (230, 226, 206))
        app.ui_button(pygame.Rect(r.x + 60, r.bottom - 96, r.w - 120, 66), 'Continue', 'A', True, size=26)
