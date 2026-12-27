# Copyright (c) 2026 Galen Johnson
# SPDX-License-Identifier: MIT
"""Drawing of the drone, intruders, bolts, core, pickups and shield."""

import math
import random

from .util import Obj, rand, TAU
from .grid import ANG, CELL, OX, OY, sx, sy
from .tables import CORE_CD, CYAN, EMINE_COLOR, ITEMS, LOOK_C, pal_for, SPECTRE_CYCLE, SPECTRE_SOLID, WHITE
from .gfx import arc, circle, glow, line, lines, ngon, poly, rect, rot, text


class SpritesMixin:
    """Drawing of the drone, intruders, bolts, core, pickups and shield."""

    # ---- sprites ----
    @staticmethod
    def drone_shape(icon, r=11.0):
        """Drone body outline (nose pointing right) for icon HEX / DART / DIAMOND / ORB."""
        k = r / 11
        if icon == 1:
            return [(14 * k, 0), (-9 * k, -10 * k), (-4 * k, 0), (-9 * k, 10 * k)]
        if icon == 2:
            return [(12 * k, 0), (0, -11 * k), (-12 * k, 0), (0, 11 * k)]
        if icon == 3:
            return ngon(20, 10.5 * k)
        return ngon(6, 11 * k, math.pi / 6)

    def draw_drone_icon(self, icon, color, x, y, r):
        """Small outline for the HUD (drones left)."""
        lines(self.cv, LOOK_C[color], rot(self.drone_shape(icon, r), 0, x, y), 1, True)

    def draw_player(self, p, x, y, title=False):
        if not title and p.inv > 0 and not self.cfg['reduceFlashing'] and self.fl(12) == 0:
            return                             # blinks while invulnerable (held steady with REDUCE FLASHING)
        cv = self.cv
        a = ANG[p.face]
        icon = getattr(p, 'icon', 0)
        C = LOOK_C[getattr(p, 'color', 0)]
        glow(cv, x, y, C, 22, 0.35)
        body = rot(self.drone_shape(icon), a, x, y)
        poly(cv, C, body, 0, 46)
        lines(cv, C, body, 2, True)
        if icon == 3:
            lines(cv, C, rot(ngon(16, 6.5), 0, x, y), 1, True, 128)
        if icon != 1:                          # the dart is all nose
            poly(cv, (232, 255, 255), rot([(15, 0), (7, -4), (7, 4)], a, x, y))
        circle(cv, WHITE, x, y, 3 + math.sin(self.time * 8) * 0.8)
        if self.coop and not title:
            text(cv, f'P{p.id + 1}', x, y - 21, 10, C)

    def draw_enemy_at(self, kind, x, y, seed, cycle=1):
        e = Obj(type=kind, gx=(x - OX) / CELL, gy=(y - OY) / CELL, warp=0, seed=seed, hp=1, max_hp=1,
                phase_t=0.0, phased=False, morph=0.0, cycle=cycle)
        self.draw_enemy(e, decorate=False)

    def draw_enemy(self, e, decorate=True):
        cv = self.cv
        x, y = sx(e.gx) + self._ox, sy(e.gy) + self._oy
        pal = pal_for(e.cycle or 1)
        C = pal['enemy_c'][e.type]
        if e.warp > 0:
            k = e.warp / 0.9
            for r in range(3):
                circle(cv, C, x, y, 4 + (k * 26 + r * 7) % 26, 2, int(255 * (1 - k)))
            return
        t = self.time + e.seed
        if e.morph > 0:
            k = e.morph / 0.45
            circle(cv, C, x, y, 10 + (1 - k) * 18, 2, int(255 * k))
        if e.type == 'glitch':
            calm = self.cfg['reduceFlashing']
            jx = rand(-3, 3) if not calm and random.random() < 0.15 else 0
            jy = rand(-2, 2) if not calm and random.random() < 0.15 else 0
            a = math.pi / 4 + math.sin(t * 3) * 0.15
            sq = lambda ox_, oy_, s: rot([(ox_, oy_), (ox_ + s, oy_), (ox_ + s, oy_ + s), (ox_, oy_ + s)], a, x, y)
            poly(cv, pal['enemy_c']['alt'], sq(-9 + jx - 2, -9 + jy, 18), 0, 128)
            poly(cv, C, sq(-9 + jx + 1, -9 + jy, 18), 0, 230)
            poly(cv, (0, 0, 0), sq(-4, -4, 8), 0, 216)
            sl = int(t * 20) % 18
            poly(cv, pal_for(self.cycle)['bg_c'], rot([(-10, -9 + sl), (10, -9 + sl), (10, -7 + sl), (-10, -7 + sl)], a, x, y))
            poly(cv, WHITE, sq(-1.5, -1.5, 3))
        elif e.type == 'corruptor':
            glow(cv, x, y, C, 22, 0.3)
            pts = [(math.cos(i * math.pi / 8) * (6 if i % 2 else 14 + math.sin(t * 10 + i) * 2),
                    math.sin(i * math.pi / 8) * (6 if i % 2 else 14 + math.sin(t * 10 + i) * 2)) for i in range(16)]
            poly(cv, C, rot(pts, t * 4, x, y))
            circle(cv, (0, 0, 0), x, y, 4, 0, 204)
            circle(cv, WHITE, x, y, 1.6)
        elif e.type == 'spectre':
            if e.phased:
                ga = int(255 * (0.15 + (0.1 if not self.cfg['reduceFlashing'] and math.sin(t * 40) > 0 else 0)))
            elif e.phase_t % SPECTRE_CYCLE > SPECTRE_SOLID - 0.4:
                ga = 140
            else:
                ga = 255
            if ga == 255:
                glow(cv, x, y, C, 20, 0.3)
            a0 = t * 2.2
            eq = [(math.cos(a0 + k * math.pi / 2) * 12 + x, math.sin(a0 + k * math.pi / 2) * 4 + y, math.sin(a0 + k * math.pi / 2)) for k in range(4)]
            poly(cv, C, [(x, y - 15), (x + 12, y), (x, y + 15), (x - 12, y)], 0, int(ga * 0.22))
            segs = []
            for ex, ey, _ in eq:
                segs += [((x, y - 15), (ex, ey)), ((ex, ey), (x, y + 15))]
            for i in range(4):
                segs.append(((eq[i][0], eq[i][1]), (eq[(i + 1) % 4][0], eq[(i + 1) % 4][1])))
            if ga >= 255:
                for a_, b_ in segs:
                    line(cv, C, a_, b_, 2)
                for ex, ey, d in eq:
                    if d > -0.2:
                        rect(cv, WHITE, (ex - 1.5, ey - 1.5, 3, 3))
                rect(cv, WHITE, (x - 1.5, y - 16.5, 3, 3))
                rect(cv, WHITE, (x - 1.5, y + 13.5, 3, 3))
            else:
                for a_, b_ in segs:          # translucent while phased
                    line(cv, C, a_, b_, 2, alpha=ga)
        elif e.type == 'sentinel':
            glow(cv, x, y, C, 22, 0.3)
            lines(cv, C, rot(ngon(6, 13), t * 0.8, x, y), 4, True)
            poly(cv, C, rot(ngon(6, 7.5), t * 0.8, x, y), 0, 140)
            a = t * 0.8 - t * 2.4
            poly(cv, WHITE, rot([(-1.5, -6), (1.5, -6), (1.5, 6), (-1.5, 6)], a, x, y))
            poly(cv, WHITE, rot([(-6, -1.5), (6, -1.5), (6, 1.5), (-6, 1.5)], a, x, y))
        elif e.type == 'layer':
            # squat carrier pointing along its lane, with a mine on its back that blinks before a drop
            a = ANG.get(getattr(e, 'dir', None) or 'right', 0.0)   # title-screen samples have no direction
            glow(cv, x, y, C, 20, 0.3)
            poly(cv, C, rot([(-11, -6), (9, -6), (14, 0), (9, 6), (-11, 6), (-14, 0)], a, x, y))
            poly(cv, (0, 0, 0), rot([(-9, -3), (5, -3), (5, 3), (-9, 3)], a, x, y), 0, 190)
            mx, my = rot([(-3, 0)], a, x, y)[0]
            blink = getattr(e, 'lay_t', 9) < 0.6 and self.fl(12)
            circle(cv, (255, 208, 208) if blink else EMINE_COLOR, mx, my, 2.6)
        elif e.type == 'daemon':
            glow(cv, x, y, C, 28, 0.35)
            for k in range(2):
                poly(cv, C, rot([(math.cos(k * math.pi / 3 + i * TAU / 3) * 16, math.sin(k * math.pi / 3 + i * TAU / 3) * 16) for i in range(3)], t * 2, x, y))
            circle(cv, (10, 0, 4), x, y, 6.5)
            glow(cv, x, y, pal['eye_c'], 10, 0.5)
            circle(cv, pal['eye_c'], x, y, 3 + math.sin(t * 9) * 0.8)
        else:  # shard
            glow(cv, x, y, C, 16, 0.3)
            poly(cv, C, rot([(8, 0), (-5, 6), (-2, 0), (-5, -6)], -t * 9, x, y))
        if not decorate:
            return
        if getattr(e, 'shielded', False):      # BARRIER shield
            col = WHITE if self.fl(8) else (255, 128, 128)
            lines(cv, col, rot(ngon(6, 19), self.time, x, y), 2, True)
        if self.state != 'title' and not self.menu and self.fx_on('freeze'):
            rect(cv, (191, 244, 255), (x - 15.5, y - 15.5, 31, 31), 1)
        elif self.state != 'title' and self.fx_on('frenzy') and (self.cfg['reduceFlashing'] or self.fl(12, e.seed)):
            circle(cv, (255, 64, 64), x, y, 17, 1, 180)
        if e.max_hp > 1:
            n, w = e.max_hp, 5
            x0 = x - (n - 1) * w / 2
            py = y - (23 if e.type == 'daemon' else 20)
            for i in range(n):
                if i < e.hp:
                    rect(cv, C, (x0 + i * w - 1.5, py - 1.5, 3, 3))
                else:
                    rect(cv, (70, 70, 80), (x0 + i * w - 1.5, py - 1.5, 3, 3))

    def draw_bullet(self, b):
        cv = self.cv
        x, y = sx(b.gx) + self._ox, sy(b.gy) + self._oy
        if b.owner == 'p':
            C = getattr(b, 'color', CYAN)
            glow(cv, x, y, C, 12, 0.4)
            core = tuple(round(v + (255 - v) * 0.6) for v in C)    # the colour mixed toward white
            line(cv, core, (x - b.dx * 12, y - b.dy * 12), (x + b.dx * 4, y + b.dy * 4), 3)
        elif b.fast:
            glow(cv, x, y, b.color, 12, 0.45)
            line(cv, b.color, (x, y), (x - b.dx * 14, y - b.dy * 14), 3)
            circle(cv, WHITE, x, y, 3.5)
        else:
            glow(cv, x, y, b.color, 10, 0.4)
            circle(cv, b.color, x, y, 3.5)
            circle(cv, b.color, x - b.dx * 6, y - b.dy * 6, 2.5, 0, 90)

    def draw_core(self, core):
        cv = self.cv
        x, y = sx(core.gx) + self._ox, sy(core.gy) + self._oy
        C = self.core_color(core)
        if self.fx_on('lockout'):
            c = (255, 64, 64)
            rect(cv, c, (x - 10, y - 10, 20, 20), 2)
            line(cv, c, (x - 6, y - 6), (x + 6, y + 6), 2)
            line(cv, c, (x + 6, y - 6), (x - 6, y + 6), 2)
            arc(cv, c, x, y, 15, -math.pi / 2, -math.pi / 2 + self.fx['lockout'] / ITEMS['lockout']['dur'] * TAU)
        elif core.ready:
            pulse = 1 + math.sin(self.time * 4) * 0.12
            glow(cv, x, y, C, 26, 0.35)
            lines(cv, C, rot([(-10 * pulse, -10 * pulse), (10 * pulse, -10 * pulse), (10 * pulse, 10 * pulse), (-10 * pulse, 10 * pulse)], self.time * 1.2, x, y), 2, True)
            lines(cv, C, rot([(-7, -7), (7, -7), (7, 7), (-7, 7)], -self.time * 1.2, x, y), 1, True, 128)
            circle(cv, C, x, y, 3.5, 0, 150)
        else:
            k = 1 - core.cd / CORE_CD
            rect(cv, tuple(v * 3 // 10 for v in C), (x - 10, y - 10, 20, 20), 2)
            if k > 0.01:
                arc(cv, C, x, y, 14, -math.pi / 2, -math.pi / 2 + k * TAU)

    def draw_item(self, kind, x, y, sc=1.0):
        cv = self.cv
        I = ITEMS[kind]
        C = I['c']
        glow(cv, x, y, C, 18 * sc, 0.3)
        if I['good']:
            circle(cv, C, x, y, 11 * sc, 0, 51)
            circle(cv, C, x, y, 11 * sc, 2)
        else:
            dia = [(x, y - 13 * sc), (x + 13 * sc, y), (x, y + 13 * sc), (x - 13 * sc, y)]
            poly(cv, C, dia, 0, 51)
            poly(cv, C, dia, 2)
        G = C if I['good'] else (255, 214, 214)
        P = lambda pts: [(x + px * sc, y + py * sc) for px, py in pts]
        lw = max(1, round(1.6 * sc))
        if kind == 'data':
            text(cv, '$', x, y + 1, max(7, round(13 * sc)), G)
        elif kind in ('shield', 'barrier'):    # BARRIER reuses the shield emblem in hazard colours
            lines(cv, G, P([(0, -7), (6, -4), (5, 3), (0, 7), (-5, 3), (-6, -4)]), lw, True)
        elif kind == 'rapid':
            poly(cv, G, P([(2, -8), (-4, 1), (0, 1), (-2, 8), (4, -1), (0, -1)]))
        elif kind in ('freeze', 'stun'):       # STUN reuses the snowflake in hazard colours
            for i in range(3):
                a = i * math.pi / 3
                line(cv, G, (x + math.cos(a) * 7 * sc, y + math.sin(a) * 7 * sc), (x - math.cos(a) * 7 * sc, y - math.sin(a) * 7 * sc), lw)
        elif kind == 'emp':
            circle(cv, G, x, y, 2.2 * sc)
            for r, s in ((6, 0.6), (8.5, 0.5)):
                arc(cv, G, x, y, r * sc, -s, s, lw)
                arc(cv, G, x, y, r * sc, math.pi - s, math.pi + s, lw)
        elif kind == 'life':
            text(cv, '1UP', x, y + 1, max(6, round(8 * sc)), G)
        elif kind == 'drain':
            rect(cv, G, (x - 6 * sc, y - 3.5 * sc, 11 * sc, 7 * sc), lw)
            rect(cv, G, (x + 5 * sc, y - 1.5 * sc, 2 * sc, 3 * sc))
            rect(cv, G, (x - 4.5 * sc, y - 2 * sc, 3 * sc, 4 * sc))
        elif kind == 'slug':
            lines(cv, G, P([(-4.5, -6), (4.5, -6), (-4.5, 6), (4.5, 6)]), lw, True)
        elif kind == 'frenzy':
            lines(cv, G, P([(-6, -5), (-1, 0), (-6, 5)]), lw)
            lines(cv, G, P([(0, -5), (5, 0), (0, 5)]), lw)
        elif kind == 'lockout':
            rect(cv, G, (x - 4.5 * sc, y - 1 * sc, 9 * sc, 7 * sc))
            arc(cv, G, x, y - 1 * sc, 3.5 * sc, math.pi, TAU, lw)
        elif kind == 'twin':                   # double-headed arrow
            lines(cv, G, P([(-7, 0), (7, 0)]), lw)
            lines(cv, G, P([(-4, -3), (-7, 0), (-4, 3)]), lw)
            lines(cv, G, P([(4, -3), (7, 0), (4, 3)]), lw)
        elif kind == 'mines':                  # spiked mine
            circle(cv, G, x, y, 4.2 * sc)
            for i in range(4):
                a = math.pi / 4 + i * math.pi / 2
                line(cv, G, (x + math.cos(a) * 4 * sc, y + math.sin(a) * 4 * sc), (x + math.cos(a) * 7.5 * sc, y + math.sin(a) * 7.5 * sc), lw)
        elif kind == 'swarm':                  # three intruder dots
            for px, py in ((0, -4.5), (-4.5, 3.5), (4.5, 3.5)):
                circle(cv, G, x + px * sc, y + py * sc, 2.3 * sc)
        elif kind == 'misfire':                # two shots colliding
            lines(cv, G, P([(-8, 0), (-2, 0)]), lw)
            lines(cv, G, P([(-5, -3), (-2, 0), (-5, 3)]), lw)
            lines(cv, G, P([(8, 0), (2, 0)]), lw)
            lines(cv, G, P([(5, -3), (2, 0), (5, 3)]), lw)
        elif kind == 'blackout':               # crossed-out eye
            lines(cv, G, P([(math.cos(i * TAU / 16) * 6, math.sin(i * TAU / 16) * 3.8) for i in range(16)]), lw, True)
            circle(cv, G, x, y, 1.6 * sc)
            lines(cv, G, P([(-6, 6), (6, -6)]), lw)

    def draw_enemy_mines(self):
        cv = self.cv
        for m in self.emines:
            x, y, armed = sx(m.gx) + self._ox, sy(m.gy) + self._oy, m.arm <= 0
            glow(cv, x, y, EMINE_COLOR, 14 if armed else 8, 0.3)
            star = [(math.cos(i * math.pi / 6) * (5.5 if i % 2 else 8.5), math.sin(i * math.pi / 6) * (5.5 if i % 2 else 8.5)) for i in range(12)]
            pts = [(x + px, y + py) for px, py in star]
            poly(cv, (30, 6, 6), pts)
            poly(cv, EMINE_COLOR, pts, 2)
            blink = armed and self.fl(5, m.seed) == 0
            circle(cv, (255, 208, 208) if blink else (160, 24, 24) if armed else (58, 34, 34), x, y, 2.2)

    def draw_mines(self):
        cv, C = self.cv, ITEMS['mines']['c']
        for m in self.mines:
            x, y, armed = sx(m.gx) + self._ox, sy(m.gy) + self._oy, m.arm <= 0
            glow(cv, x, y, C, 14 if armed else 8, 0.3)
            circle(cv, (12, 26, 6), x, y, 6)
            circle(cv, C, x, y, 6, 2)
            for i in range(4):
                a = math.pi / 4 + i * math.pi / 2
                line(cv, C, (x + math.cos(a) * 6, y + math.sin(a) * 6), (x + math.cos(a) * 9, y + math.sin(a) * 9), 2)
            blink = armed and self.fl(4, m.seed) == 0
            circle(cv, (255, 59, 59) if blink else (106, 16, 16) if armed else (44, 58, 34), x, y, 2.2)

    def draw_items(self):
        for it in self.items:
            if it.t < 2 and self.fl(10):
                continue
            self.draw_item(it.kind, sx(it.gx) + self._ox, sy(it.gy) + math.sin(self.time * 5 + it.gx) * 2 + self._oy)

    def draw_stun(self, p):
        if not self.pfx_on(p, 'stun') or p.dead or self.state != 'play':
            return
        x, y = sx(p.gx) + self._ox, sy(p.gy) + self._oy
        poly(self.cv, (191, 244, 255), [(x - 14, y - 14), (x + 14, y - 14), (x + 14, y + 14), (x - 14, y + 14)], 0, 46)
        rect(self.cv, (191, 244, 255), (x - 14.5, y - 14.5, 29, 29), 2)

    def draw_shield(self, p):
        if not self.pfx_on(p, 'shield') or p.dead or self.state != 'play':
            return
        if p.fx['shield'] < 2 and self.fl(10):
            return
        x, y = sx(p.gx) + self._ox, sy(p.gy) + self._oy
        C = ITEMS['shield']['c']
        pts = rot(ngon(6, 21), self.time * 1.5, x, y)
        glow(self.cv, x, y, C, 30, 0.25)
        poly(self.cv, C, pts, 0, 31)
        lines(self.cv, C, pts, 2, True)
