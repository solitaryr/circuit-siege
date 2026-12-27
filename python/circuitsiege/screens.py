# Copyright (c) 2026 Galen Johnson
# SPDX-License-Identifier: MIT
"""Frame composition, HUD and every screen: title, banners, pause, game over, menus."""

import math
import random

import pygame

from . import gfx
from .util import hexc, Obj, rand
from .grid import H, NY, OY, sx, sy, W
from .tables import LOOK_C, BAD_ITEMS, CYAN, DIM, ETYPES, GOOD_ITEMS, ITEMS, MAGENTA, MAX_AMMO, MAX_SCORES, pal_for, PALETTES, RED, TEXT, TIERS, WHITE, YELLOW
from .settings import ACTIONS, FIRE_ACT, FIRE_IDS, key_name, MOVE_IDS
from .gfx import circle, fill_add, line, lines, ngon, rect, rot, text


class ScreensMixin:
    """Frame composition, HUD and every screen: title, banners, pause, game over, menus."""

    # ============================================================
    #  Rendering
    # ============================================================
    def render(self):
        cv = self.cv
        world = cv
        ox = oy = 0
        if self.shake > 0 and self.cfg['shake']:
            ox, oy = rand(-self.shake, self.shake), rand(-self.shake, self.shake)
        cv.blit(self.boards[(self.cycle - 1) % len(PALETTES)], (ox * gfx.S, oy * gfx.S))
        if self.board_fade:
            src = self.board_fade.src.copy()
            src.set_alpha(int(255 * max(0.0, self.board_fade.t / 1.2)))
            cv.blit(src, (ox * gfx.S, oy * gfx.S))
        self._ox, self._oy = ox, oy
        if self.state != 'title':
            for c in self.cores:
                self.draw_core(c)
            self.draw_items()
            self.draw_mines()
            self.draw_enemy_mines()
            for e in self.enemies:
                self.draw_enemy(e)
            for b in self.bullets:
                self.draw_bullet(b)
            if self.state == 'play':
                for p in self.alive_players():
                    self.draw_player(p, sx(p.gx) + ox, sy(p.gy) + oy)
            for p in self.players:
                self.draw_shield(p)
                self.draw_stun(p)
            for r in self.rings:
                a = int(255 * max(0, r.t / 0.6))
                if r.r > 2:
                    circle(world, r.color, r.x, r.y, r.r, 4, a)
        for q in self.particles:
            a = max(0.0, q.life / q.max)
            c = tuple(int(v * a) for v in q.color[:3])
            fill_add(world, c, (q.x - q.size / 2 + ox, q.y - q.size / 2 + oy, q.size, q.size))
        for f in self.floaters:
            text(world, f.text, f.x + ox, f.y + oy, 12, f.color, blur=4, alpha=int(255 * min(1, f.t * 2)))
        if self.state == 'play' and self.fx_on('blackout'):
            self.draw_blackout()
        self._ox = self._oy = 0
        self.draw_hud()
        if self.state == 'title':
            self.draw_title()
        if self.demo:
            text(cv, 'DEMO', W / 2, OY - 18, 18, MAGENTA, blur=6, alpha=int(255 * (0.65 + math.sin(self.time * 4) * 0.35)))
            if self.fl(2) == 0:
                band = pygame.Surface((round(340 * gfx.S), round(30 * gfx.S)), pygame.SRCALPHA)
                band.fill((2, 5, 11, 180))
                cv.blit(band, ((W / 2 - 170) * gfx.S, (sy(NY - 1) - 50) * gfx.S))
                text(cv, 'PRESS ANY BUTTON TO PLAY' if self.pad.last_used else 'PRESS ANY KEY TO PLAY',
                     W / 2, sy(NY - 1) - 35, 16, YELLOW, blur=5)
        if self.banner and self.state == 'play':
            a = min(1.0, self.banner.t * 2)
            band = pygame.Surface((cv.get_width(), round(90 * gfx.S)), pygame.SRCALPHA)
            band.fill((2, 5, 11, int(153 * a)))
            cv.blit(band, (0, (H / 2 - 50) * gfx.S))
            text(cv, self.banner.text, W / 2, H / 2 - 14, 34, CYAN, blur=10, alpha=int(255 * a))
            text(cv, self.banner.sub, W / 2, H / 2 + 20, 14, MAGENTA, blur=5, alpha=int(255 * a))
        if self.state == 'gameover':
            self.draw_game_over()
        if self.paused:
            self.overlay(0.6)
            text(cv, 'PAUSED', W / 2, H / 2, 40, CYAN, blur=10)
            hint = ('START/A resume  ·  BACK quit to title  ·  Y help  ·  X options' if self.pad.last_used
                    else 'P resume  ·  Q quit to title  ·  H help  ·  O options')
            text(cv, hint, W / 2, H / 2 + 36, 14, DIM)
        if self.menu == 'help':
            self.draw_help()
        elif self.menu == 'options':
            self.draw_options()
        elif self.menu == 'gameplay':
            self.draw_gameplay()
        elif self.menu == 'setup':
            self.draw_setup()
        elif self.menu == 'keys':
            self.draw_keys()
        if self.state == 'initials':
            self.draw_initials()
        if self.menu == 'scores':
            self.draw_scores()
        if self.toast and self.time < self.toast.until:
            rect(cv, (2, 6, 14), (W / 2 - 220, 58, 440, 28))
            rect(cv, (60, 160, 170), (W / 2 - 220, 58, 440, 28), 1)
            text(cv, self.toast.text, W / 2, 72, 13, CYAN, blur=4)

    def draw_blackout(self):
        """Darken the board except a pool of light around the drone (BLACKOUT hazard)."""
        cv, sc = self.cv, gfx.S
        fade = min(1.0, self.fx['blackout'] / 0.6)
        shade = pygame.Surface(cv.get_size(), pygame.SRCALPHA)
        dark = int(240 * fade)
        shade.fill((0, 0, 0, dark), (0, round((OY - 40) * sc), shade.get_width(), round((H - OY + 4) * sc)))
        r_out, r_in, steps = 88 * sc, 34 * sc, 18
        for p in self.alive_players():         # a pool of light around each drone
            x, y = round(sx(p.gx) * sc), round(sy(p.gy) * sc)
            hole = pygame.Surface(cv.get_size(), pygame.SRCALPHA)
            hole.fill((0, 0, 0, 255))
            for i in range(steps + 1):         # concentric discs: opaque at the edge, clear in the middle
                r = r_out - (r_out - r_in) * i / steps
                pygame.draw.circle(hole, (0, 0, 0, int(255 * (1 - i / steps))), (x, y), max(1, round(r)))
            shade.blit(hole, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)   # keep the lighter of the pools
        cv.blit(shade, (0, 0))

    def overlay(self, a):
        o = pygame.Surface(self.cv.get_size(), pygame.SRCALPHA)
        o.fill((2, 5, 11, int(255 * a)))
        self.cv.blit(o, (0, 0))

    # ---- HUD / screens ----
    def draw_hud(self):
        cv = self.cv
        rect(cv, (2, 6, 14), (0, 0, W, 50))
        line(cv, (0, 70, 60), (0, 50), (W, 50))
        lab = hexc('#6fa8c8')
        if self.coop:
            self.draw_coop_hud()
        else:
            p = self.player
            text(cv, 'SCORE', 16, 14, 11, lab, 'left')
            text(cv, f'{self.score if self.state != "title" else 0:07d}', 16, 32, 18, (232, 255, 255), 'left', blur=4)
            text(cv, 'HIGH', 150, 14, 11, lab, 'left')
            text(cv, f'{self.hi:07d}', 150, 32, 18, YELLOW, 'left', blur=3)
            text(cv, 'WAVE', 284, 14, 11, lab, 'left')
            text(cv, f'{self.wave:02d}', 284, 32, 18, MAGENTA, 'left', blur=3)
            text(cv, 'DRONES', 350, 14, 11, lab, 'left')
            for i in range(min(self.lives, 6)):
                self.draw_drone_icon(p.icon, p.color, 358 + i * 18, 32, 6)
            ax = 476
            low = p.ammo <= 10 and self.state != 'title'
            if self.state != 'title' and self.mine_stock > 0:
                text(cv, f'MINES {self.mine_stock}', W - 16, 14, 11, ITEMS['mines']['c'], 'right')
            text(cv, 'CHARGE', ax, 14, 11, hexc('#ff6b6b') if low and (self.cfg['reduceFlashing'] or self.fl(4)) else lab, 'left')
            self.draw_charge(p, ax, 26, W - ax - 16, 12, low)
        # footer
        wi = self.wave_info
        rem = max(0, wi.total - wi.spawned) + len(self.enemies) if wi else 0
        foot = hexc('#4f7f9c')
        text(cv, f'INTRUDERS: {rem}', 16, H - 14, 11, foot, 'left')
        if self.state != 'title':
            top = ETYPES[TIERS[self.max_tier() - 1]]
            text(cv, f'MAX LV {self.max_tier()} {top["name"]} · CYCLE {self.cycle}', 120, H - 14, 11,
                 pal_for(self.cycle)['enemy_c'][TIERS[self.max_tier() - 1]], 'left')
        # timed effects: the board's, then each player's own (their timers in the player's colour in co-op)
        active = [(k, t, ITEMS[k]['c']) for k, t in self.fx.items() if k in ITEMS]
        for p in self.players:
            active += [(k, t, LOOK_C[p.color] if self.coop else ITEMS[k]['c']) for k, t in p.fx.items() if k in ITEMS]
        if self.state == 'play' and active:
            x = W - 22
            for k, t, col in sorted(active, key=lambda a: ITEMS[a[0]]['good']):
                secs = f'{math.ceil(t)}s'
                text(cv, secs, x, H - 14, 11, col, 'right')
                self.draw_item(k, x - len(secs) * 7 - 10, H - 14, 0.55)
                x -= len(secs) * 7 + 30
        elif self.coop:
            text(cv, ' · '.join(f'P{p.id + 1} {self.dev_name(p.dev)}' for p in self.players) + ' · P pause', W - 16, H - 14, 11, foot, 'right')
        else:
            if self.pad.last_used:
                f = 'R-STICK/YXAB fire' if self.cfg['fireMode'] == 'omni' else 'A/RT fire · LB strafe'
                hint = f'D-PAD move · {f} · START pause · BACK options'
            else:
                f = f'{self.group_name(FIRE_IDS)} fire' if self.cfg['fireMode'] == 'omni' else f'{self.act_name("fire")} fire · {self.act_name("strafe")} strafe'
                hint = f'MOVE {self.group_name(MOVE_IDS)} · {f} · P pause · H help'
            text(cv, hint, W - 16, H - 14, 11, foot, 'right')

    def draw_charge(self, p, x, y, w, h, low):
        C = LOOK_C[p.color]
        seg = w / MAX_AMMO
        for i in range(MAX_AMMO):
            c = (hexc('#ff6b6b') if low else C) if i < p.ammo else tuple(v // 7 for v in C)
            rect(self.cv, c, (x + i * seg, y, max(1, seg - 1.5), h))

    def draw_coop_hud(self):
        """Co-op HUD: player 1 on the left, player 2 on the right (mirrored), HIGH and WAVE in the middle."""
        cv, lab = self.cv, hexc('#6fa8c8')
        text(cv, 'HIGH', W / 2 - 42, 14, 11, lab)
        text(cv, f'{self.coop_hi:07d}', W / 2 - 42, 33, 16, YELLOW, blur=3)
        text(cv, 'WAVE', W / 2 + 50, 14, 11, lab)
        text(cv, f'{self.wave:02d}', W / 2 + 50, 33, 16, MAGENTA, blur=3)
        for p in self.players:
            left, C = p.id == 0, LOOK_C[p.color]
            at = (lambda dx: 14 + dx) if left else (lambda dx: W - 14 - dx)    # mirrored x positions
            al = 'left' if left else 'right'
            text(cv, f'P{p.id + 1}', at(0), 14, 12, C, al, blur=3)
            for i in range(min(p.lives, 6)):
                self.draw_drone_icon(p.icon, p.color, at(34 + i * 15), 14, 5)
            if p.mine_stock > 0:
                text(cv, f'MINES {p.mine_stock}', at(232), 14, 11, ITEMS['mines']['c'], 'right' if left else 'left')
            text(cv, f'{p.score:07d}', at(0), 34, 16, (232, 255, 255), al, blur=3)
            if p.dead:
                text(cv, 'RESPAWNING' if p.lives > 0 else 'OUT', at(158), 34, 12, hexc('#ff6b6b'))
            else:
                self.draw_charge(p, 98 if left else W - 98 - 148, 29, 148, 10, p.ammo <= 10)

    def draw_title(self):
        cv = self.cv
        self.overlay(0.82)
        flick = 100 if not self.cfg['reduceFlashing'] and random.random() < 0.03 else 255
        text(cv, 'CIRCUIT', W / 2, 96, 48, CYAN, blur=12, alpha=flick)
        text(cv, 'SIEGE', W / 2, 142, 48, MAGENTA, blur=12, alpha=flick)
        text(cv, 'Patrol the traces. Purge the intruders. Guard the core.', W / 2, 180, 13, TEXT)
        ly = 218
        lx = lambda i: W / 2 + (i - 3.5) * 84
        su = self.cfg['setup'][0]
        self.draw_player(Obj(face='right', inv=0, icon=su['icon'], color=su['color']), lx(0), ly, title=True)
        text(cv, 'YOU', lx(0), ly + 26, 11, LOOK_C[su['color']])
        for i, k in enumerate(TIERS + ['shard', 'layer']):
            T = ETYPES[k]
            self.draw_enemy_at(k, lx(i + 1), ly, i + 1)
            col = PALETTES[0]['enemy_c'][k]
            text(cv, T['name'], lx(i + 1), ly + 26, 10, col)
            text(cv, (f'LV{T["tier"]} ' if T['tier'] else '') + str(T['pts']), lx(i + 1), ly + 38, 10, col)

        def block(kinds, cx, cols, gap, title, tcol):     # two rows each: bonuses left, hazards right
            text(cv, title, cx, 284, 11, tcol)
            for i, k in enumerate(kinds):
                r, c = divmod(i, cols)
                n = min(cols, len(kinds) - r * cols)
                x, y, I = cx + (c - (n - 1) / 2) * gap, 312 + r * 52, ITEMS[k]
                self.draw_item(k, x, y, 0.75)
                text(cv, I['name'], x, y + 19, 10, I['c'])
                text(cv, I['tag'], x, y + 31, 9, DIM)
        block(GOOD_ITEMS, 176, math.ceil(len(GOOD_ITEMS) / 2), 78, '- BONUSES -', hexc('#7fffb0'))
        block(BAD_ITEMS, 506, math.ceil(len(BAD_ITEMS) / 2), 68, '- HAZARDS: avoid them -', hexc('#ff6b6b'))
        omni = self.cfg['fireMode'] == 'omni'
        cy = 446
        if self.pad.last_used:
            text(cv, 'MOVE: D-PAD / LEFT STICK   ·   ' + ('FIRE: RIGHT STICK or Y X A B   ·   MINE: RB' if omni else 'FIRE: A / RT  ·  STRAFE: LB  ·  MINE: X'), W / 2, cy, 13, TEXT)
            text(cv, 'Y  HOW TO PLAY     X  OPTIONS     B  TWO PLAYERS', W / 2, cy + 26, 14, MAGENTA, blur=4)
        else:
            fire = f'FIRE: {self.group_name(FIRE_IDS)}' if omni else f'FIRE: {self.act_name("fire")}  ·  STRAFE: {self.act_name("strafe")}'
            text(cv, f'MOVE: {self.group_name(MOVE_IDS)}   ·   ' + fire + f'   ·   MINE: {self.act_name("mine")}', W / 2, cy, 13, TEXT)
            text(cv, 'H  HOW TO PLAY    O  OPTIONS    2  TWO PLAYERS    ESC  QUIT', W / 2, cy + 26, 14, MAGENTA, blur=4)
        if self.fl(2) == 0:
            text(cv, 'PRESS START' if self.pad.last_used else 'PRESS ENTER', W / 2, cy + 66, 22, YELLOW, blur=8)
        if self.pad.connected:
            n = len(self.pads.devices)
            text(cv, f'{n} CONTROLLERS READY' if n > 1 else 'CONTROLLER READY', W / 2, cy + 92, 11, CYAN)
        text(cv, '\u00a9 2026 GALEN JOHNSON \u00b7 MIT LICENSE', W / 2, H - 34, 10, hexc('#4f7f9c'))

    def draw_game_over(self):
        cv = self.cv
        self.overlay(0.75)
        text(cv, 'SYSTEM COMPROMISED', W / 2, H / 2 - 92, 36, RED, blur=10)
        fin = self.team_score() if self.coop else self.score
        text(cv, f'{"TEAM" if self.coop else "FINAL"} SCORE {fin}', W / 2, H / 2 - 46, 20, (232, 255, 255), blur=4)
        if self.coop:
            text(cv, '   ·   '.join(f'P{p.id + 1} {p.score}' for p in self.players), W / 2, H / 2 - 22, 13, TEXT)
        elif fin >= self.hi and fin > 0:
            text(cv, 'NEW HIGH SCORE!', W / 2, H / 2 - 18, 16, YELLOW, blur=5)
        ready = self.time >= self.go_ready_at
        for i, c in enumerate(['CONTINUE', 'RESTART', 'TITLE SCREEN']):
            y = H / 2 + 26 + i * 38
            sel = i == self.go_idx
            if sel:
                rect(cv, (8, 28, 34), (W / 2 - 130, y - 16, 260, 32))
                rect(cv, (60, 150, 165), (W / 2 - 130, y - 16, 260, 32), 1)
            text(cv, ('> ' if sel else '  ') + c + (' <' if sel else '  '), W / 2, y, 20, YELLOW if sel else DIM,
                 blur=5 if sel else 0, alpha=255 if ready else 100)
        each = ' each' if self.coop else ''
        what = [f'Replay wave {self.wave} (cycle {self.cycle}) with {self.cfg["startDrones"]} drones{each}. Score resets to 0.',
                'Start a new co-op game from wave 1.' if self.coop else 'Start a new game from wave 1.',
                'Return to the title screen.'][self.go_idx]
        text(cv, what, W / 2, H / 2 + 140, 13, (232, 255, 255))
        text(cv, 'D-PAD select  ·  A confirm  ·  B title screen' if self.pad.last_used
             else 'UP/DOWN select  ·  ENTER confirm  ·  ESC title screen', W / 2, H / 2 + 168, 13, DIM)

    def draw_initials(self):
        cv = self.cv
        self.overlay(0.85)
        text(cv, 'NEW CO-OP HIGH SCORE!' if self.coop else 'NEW HIGH SCORE!', W / 2, 150, 34, YELLOW, blur=10)
        text(cv, str(self.team_score() if self.coop else self.score), W / 2, 196, 24, (232, 255, 255), blur=4)
        if self.coop:
            p = self.players[self.entry.who[self.entry.k]]
            text(cv, f'PLAYER {p.id + 1}: ENTER YOUR INITIALS', W / 2, 250, 16, LOOK_C[p.color], blur=3)
        else:
            text(cv, 'ENTER YOUR INITIALS', W / 2, 250, 16, TEXT)
        for i in range(3):
            x, sel = W / 2 + (i - 1) * 64, i == self.entry.pos
            text(cv, self.entry.letters[i], x, 316, 52, YELLOW if sel else CYAN, blur=10 if sel else 5)
            if sel and self.fl(3) == 0:
                rect(cv, YELLOW, (x - 20, 350, 40, 4))
        hint = ('D-PAD UP/DOWN letter  ·  LEFT/RIGHT move  ·  A done  ·  B back' if self.pad.last_used
                else 'TYPE LETTERS or UP/DOWN  ·  LEFT/RIGHT move  ·  ENTER done')
        text(cv, hint, W / 2, 400, 13, DIM)

    def draw_scores(self):
        cv = self.cv
        co = self.scores_view == 'coop'
        self.panel('CO-OP HIGH SCORES' if co else 'HIGH SCORES')
        text(cv, '<  SOLO  |  [ CO-OP ]  >' if co else '<  [ SOLO ]  |  CO-OP  >', W / 2, 80, 12, DIM)
        lab = hexc('#6fa8c8')
        name_x = 240 if co else 235
        for label, x in (('RANK', 130), ('TEAM' if co else 'NAME', name_x), ('SCORE', 375), ('WAVE', 480), ('MODE', 575)):
            text(cv, label, x, 104, 12, lab)
        rows = self.cfg['coopScores' if co else 'scores']
        for i in range(MAX_SCORES):
            y, r, hl = 136 + i * 35, rows[i] if i < len(rows) else None, i == self.score_highlight
            if hl:
                rect(cv, (40, 36, 14), (110, y - 15, W - 220, 30))
            col = (YELLOW if self.fl(4) else WHITE) if hl else YELLOW if i == 0 else TEXT
            blur = 4 if hl else 0
            text(cv, f'{i + 1:02d}', 130, y, 18, col, blur=blur)
            name = (f"{r['a']}+{r['b']}" if co else r['i']) if r else ('...+...' if co else '...')
            text(cv, name, name_x, y, 18, col, blur=blur)
            text(cv, f"{r['s']:07d}" if r else '-------', 375, y, 18, col, blur=blur)
            text(cv, str(r['w']) if r and r['w'] else '-', 480, y, 18, col, blur=blur)
            text(cv, r.get('m') or '-' if r else '-', 575, y, 18, col, blur=blur)
        foot = hexc('#4f7f9c')
        text(cv, 'MODE: E / N / H = easy / normal / hard difficulty, 5 = five starting drones' + (',' if co else ''), W / 2, H - 82, 11, foot)
        text(cv, ('F = friendly fire on  ·  ' if co else '') + 'LEFT/RIGHT: solo / co-op table', W / 2, H - 66, 11, foot)
        if self.fl(2) == 0:
            text(cv, 'PRESS A TO CONTINUE' if self.pad.last_used else 'PRESS ENTER TO CONTINUE', W / 2, H - 42, 14, YELLOW, blur=4)

    def panel(self, title):
        self.overlay(1)
        rect(self.cv, (0, 90, 74), (24, 20, W - 48, H - 40), 2, border_radius=10)
        text(self.cv, title, W / 2, 50, 28, CYAN, blur=8)

    def draw_help(self):
        cv = self.cv
        self.panel('HOW TO PLAY')
        L, C, HD, K = 52, TEXT, MAGENTA, YELLOW
        y = [88]

        def head(s):
            text(cv, s, L, y[0], 14, HD, 'left', blur=3)
            y[0] += 22

        def line(s, c=C):
            text(cv, s, L + 12, y[0], 12, c, 'left')
            y[0] += 19

        if self.help_page == 0:
            head('GOAL')
            line('Intruder programs warp onto the circuit board. Purge every one to secure')
            line('the board and advance to the next wave. Lose all your drones and it is over.')
            y[0] += 8
            head('CONTROLS')
            omni = self.cfg['fireMode'] == 'omni'
            line(f'Move ............ {self.group_name(MOVE_IDS)}  (you can only travel along traces)', K)
            line(f'Fire, OMNI mode .. {self.group_name(FIRE_IDS)} = shoot up / left / down / right' + ('  [ACTIVE]' if omni else ''), K if omni else C)
            line(f'Fire, FACING mode  {self.act_name("fire")} shoots where you face, {self.act_name("strafe")} strafes' + ('' if omni else '  [ACTIVE]'), C if omni else K)
            line('P/Esc pause · Q quit (title/pause) · M sfx · N music · H help · O options')
            line('Gamepad: D-pad/L-stick move · OMNI: R-stick or Y X A B fire · FACING: A/RT')
            line('  fire, LB strafe · START pause · BACK options · A confirm · B back')
            line(f'Drop mine: {self.act_name("mine")} · gamepad RB/LB (omni) or X (facing)')
            line('Shots only travel along traces. A cross-lane shot fires at the next junction.')
            y[0] += 8
            head('SURVIVAL')
            line('Your drone holds 40 charge (shots). Drive over the CORE at the board center')
            line('to refill it; the core then needs 6 seconds to recharge itself.')
            line('Shoot enemy bolts out of the air (+25). Grab bonuses; avoid hazards.')
            line('Wave bonus = charge left x10 + wave x200. Extra drone every 10,000 points.')
        elif self.help_page == 1:
            head('INTRUDERS')
            rows = [('glitch', 'Basic intruder. Fires along lanes when lined up with you.'),
                    ('spectre', 'Phases out every few seconds: shots pass through it.'),
                    ('sentinel', 'Slow, heavy turret. Fires forward and backward at once.'),
                    ('daemon', 'Fast hunter with high-velocity bolts.'),
                    ('corruptor', 'Rapid fire. Top of the ladder: splits into two Shards.'),
                    ('shard', 'Corruptor fragment. Fast; never shoots, never replaced.'),
                    ('layer', 'Lays a mine every 1-4 s. One shot, always 50. Mines: 10.')]
            ex = L + 24
            for i, (k, desc) in enumerate(rows):
                T = ETYPES[k]
                self.draw_enemy_at(k, ex, y[0] + 4, i + 1)
                lab = (f'LV{T["tier"]}' if T['tier'] else '   ') + ' ' + T['name'].ljust(10) + str(T['pts']).rjust(4)
                text(cv, lab, ex + 24, y[0] + 4, 12, PALETTES[0]['enemy_c'][k], 'left')
                text(cv, desc, ex + 186, y[0] + 4, 11, TEXT, 'left')
                y[0] += 31
            y[0] += 6
            head('REPLACEMENT & CYCLES')
            line('Destroy an intruder and ONE replacement of the next level warps in:')
            line('GLITCH > SPECTRE > SENTINEL > DAEMON > CORRUPTOR', K)
            line('Waves follow the ladder: wave 1 tops out at Glitch ... wave 5 at Corruptor.')
            line('Wave 6 starts over at Glitch in CYCLE 2, wave 11 in cycle 3, and so on. Every')
            line('intruder takes as many hits as its cycle, and points are multiplied by it.')
            y[0] += 4
            for i, pl in enumerate(PALETTES):
                cx = L + 40 + i * 145
                self.draw_enemy_at('daemon', cx, y[0] + 8, i, cycle=i + 1)
                text(cv, pl['name'], cx + 22, y[0] + 2, 11, pl['enemy_c']['glitch'], 'left')
                text(cv, f'CYCLE {i + 1} · {i + 1} HIT{"S" if i else ""}', cx + 22, y[0] + 15, 10, DIM, 'left')
        elif self.help_page == 3:
            head('TWO PLAYERS (CO-OP)')
            line('Press 2 on the title screen (gamepad B) to set up a co-op game. Each player')
            line('picks controls (KEYBOARD, a GAMEPAD, or the COMPUTER) plus a drone icon')
            line('and color. Only one player can use the keyboard.')
            y[0] += 8
            head('SHARED BOARD, SEPARATE SCORES')
            line('Each player has their own score, drones, charge and mines. Points go to')
            line('whoever made the hit. Each player starts and respawns at their own core,')
            line('and either core recharges either drone. A lost drone comes back after 2 s')
            line('while that player has drones; the game ends when both players are out.')
            line('Intruders hunt and shoot at the nearest drone.')
            y[0] += 8
            head('PICKUPS WITH TWO PLAYERS')
            line('Shield, Rapid, Twin, Mines, Data, 1UP, Drain, Slug and Stun affect only the')
            line('player who took them. Freeze, EMP, Frenzy, Lockout (both cores), Swarm,')
            line('Blackout (a light around each drone) and Barrier affect the whole board.')
            y[0] += 8
            head('FRIENDLY FIRE')
            line('Options > GAMEPLAY > FRIENDLY FIRE lets your shots hit your partner, with')
            line('FRIENDLY FIRE EFFECT set to KILL (default) or STUN (frozen 1 s). A shield')
            line('blocks friendly hits. The MISFIRE hazard turns friendly fire on for 5 s.')
            line('Co-op scores go in their own table: team score and both sets of initials.')
        else:
            def lst(kinds):
                for k in kinds:
                    I = ITEMS[k]
                    self.draw_item(k, L + 30, y[0] + 4, 0.7)
                    text(cv, I['name'].ljust(8), L + 52, y[0] + 4, 12, I['c'], 'left')
                    text(cv, I['info'], L + 130, y[0] + 4, 11, TEXT, 'left')
                    y[0] += 19
            head('BONUSES')
            lst(GOOD_ITEMS)
            y[0] += 4
            head('HAZARDS')
            lst(BAD_ITEMS)
            y[0] += 6
            line('Pickups appear at junctions and vanish after 8 s. Intruders and their bolts')
            line('destroy bonuses; shooting a hazard sets it off (your shots pass over bonuses).')
            line('Timed effects show in the bottom-right corner and end if you lose a drone.')
        text(cv, f'PAGE {self.help_page + 1}/4  ·  LEFT/RIGHT turn page', W / 2, H - 64, 12, DIM)
        if self.fl(2) == 0:
            text(cv, 'ESC / H / ENTER TO RETURN', W / 2, H - 42, 14, YELLOW, blur=4)

    def draw_options(self):
        self.draw_menu_list('OPTIONS', self.OPTIONS, self.opt_idx, 92, 44)
        su = self.cfg['setup'][0]                  # preview beside DRONE ICON / DRONE COLOR (whichever is selected)
        ic = self.OPTIONS.index('DRONE ICON')
        row = ic + 1 if self.opt_idx == ic + 1 else ic
        self.draw_player(Obj(face='right', inv=0, icon=su['icon'], color=su['color']), 466, 92 + row * 44, title=True)

    def draw_gameplay(self):
        self.draw_menu_list('GAMEPLAY', self.GAMEPLAY, self.gp_idx, 90, 38)

    def draw_setup(self):
        self.draw_menu_list('TWO PLAYERS', self.SETUP, self.setup_idx, 96, 44)
        for i in (0, 1):                       # preview each player's drone beside their rows
            su = self.cfg['setup'][i]
            self.draw_player(Obj(face='right', inv=0, icon=su['icon'], color=su['color']), 466, 96 + (i * 3 + 1) * 44 + 2, title=True)
        if self.setup_msg and self.fl(3) == 0:
            text(self.cv, self.setup_msg, W / 2, H - 82, 13, hexc('#ff6b6b'), blur=3)

    def draw_menu_list(self, title, labels, idx, top, step):
        cv = self.cv
        self.panel(title)
        big = 18 if step >= 50 else 16 if step >= 44 else 15
        for i, label in enumerate(labels):
            y = top + i * step
            sel = i == idx
            if sel:
                hgt = min(step, 50)
                rect(cv, (8, 26, 32), (60, y - 18, W - 120, hgt))
                rect(cv, (50, 125, 135), (60, y - 18, W - 120, hgt), 1)
            if label == 'BACK':
                text(cv, 'BACK', W / 2, y + 6, 18, YELLOW if sel else DIM, blur=5 if sel else 0)
                continue
            text(cv, label, 84, y, big, WHITE if sel else DIM, 'left')
            text(cv, self.option_value(label), W - 84, y, big, YELLOW if sel else TEXT, 'right', blur=5 if sel else 0)
            text(cv, self.option_desc(label), 84, y + (22 if step >= 50 else 18 if step >= 44 else 15), 12 if step >= 44 else 11, hexc('#6f93ab'), 'left')
        text(cv, 'UP/DOWN select  ·  LEFT/RIGHT/ENTER change  ·  ESC back', W / 2, H - 60, 13, DIM)
        text(cv, 'Settings are saved automatically.', W / 2, H - 40, 12, hexc('#4f7f9c'))

    def draw_keys(self):
        cv = self.cv
        self.panel('CONTROLS')
        omni = self.cfg['fireMode'] == 'omni'
        col_x, cell_w = [400, 560], 140

        def row_y(i):
            return 126 + i * 28 + (8 if i >= 4 else 0) + (8 if i >= 8 else 0) + (12 if i >= len(ACTIONS) else 0)
        lab = hexc('#6fa8c8')
        text(cv, 'ACTION', 72, 96, 12, lab, 'left')
        text(cv, 'PRIMARY', col_x[0], 96, 12, lab)
        text(cv, 'ALTERNATE', col_x[1], 96, 12, lab)
        dim = hexc('#3f6076')
        for i, (a, label) in enumerate(ACTIONS):
            y = row_y(i)
            sel = i == self.key_row
            inactive = (omni and a in ('fire', 'strafe')) or (not omni and a in FIRE_ACT)
            if sel:
                rect(cv, (8, 22, 28), (56, y - 13, W - 112, 26))
            ks = self.cfg['keys'][a]
            text(cv, label, 72, y, 14, WHITE if sel else dim if inactive else TEXT, 'left')
            if inactive:
                text(cv, '(facing mode)' if omni else '(omni mode)', 214, y, 11, dim, 'left')
            elif not ks[0] and not ks[1]:
                text(cv, 'NO KEY!', 214, y, 11, hexc('#ff6b6b'), 'left')
            for c in range(2):
                cell_sel = sel and c == self.key_col
                if cell_sel:
                    rect(cv, YELLOW if self.capturing else (70, 180, 195), (col_x[c] - cell_w / 2, y - 11, cell_w, 23), 1)
                if cell_sel and self.capturing:
                    if self.fl(3) == 0:
                        text(cv, 'PRESS A KEY', col_x[c], y, 13, YELLOW, blur=4)
                else:
                    text(cv, key_name(ks[c]), col_x[c], y, 14, (YELLOW if cell_sel else (232, 255, 255)) if ks[c] else dim)
        for k, label in enumerate(['RESET TO DEFAULTS', 'BACK']):
            i = len(ACTIONS) + k
            y = row_y(i)
            sel = i == self.key_row
            if sel:
                rect(cv, (8, 22, 28), (56, y - 13, W - 112, 26))
            text(cv, label, W / 2, y, 15, YELLOW if sel else DIM, blur=4 if sel else 0)
        if self.key_msg and self.time < self.key_msg.until:
            text(cv, self.key_msg.text, W / 2, H - 82, 13, hexc('#ff6b6b') if self.key_msg.bad else YELLOW, blur=3)
        text(cv, 'Press the key to assign  ·  ESC cancel  ·  DEL clear slot' if self.capturing
             else 'UP/DOWN action  ·  LEFT/RIGHT slot  ·  ENTER assign  ·  DEL clear  ·  ESC back', W / 2, H - 58, 12, DIM)
        text(cv, 'Reserved: Esc Enter P Q H O M N F11 · arrows always navigate menus · pad layout fixed',
             W / 2, H - 38, 11, hexc('#4f7f9c'))
