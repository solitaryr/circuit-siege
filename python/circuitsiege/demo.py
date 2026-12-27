# Copyright (c) 2026 Galen Johnson
# SPDX-License-Identifier: MIT
"""Attract mode: the self-playing demo and its pilot."""

import math
import random

from .util import is_int, Obj
from .grid import at_node, can_go, DIR_LIST, DIRS, dist, OPP
from .tables import DEMO_BONUS_PULL, DEMO_BONUS_STEER, DEMO_LENGTH, ITEMS


class DemoMixin:
    """Attract mode: the self-playing demo and its pilot."""

    # ---------------- demo / attract mode ----------------
    # After DEMO_IDLE seconds untouched on the title screen, the game plays itself for up to
    # DEMO_LENGTH seconds (or until the pilot runs out of drones), then returns to the title.
    # Any key, gamepad press, stick movement or click returns to the title immediately.
    # Demo games never touch the high score or settings, and sound effects are muted.
    def start_demo(self):
        self.new_game()
        self.demo = self.audio.demo = True
        self.demo_t = DEMO_LENGTH
        self.players[0].dev = 'cpu'                # the computer pilot flies the drone
        self.start_wave(random.randint(2, 5))      # several intruder types on show

    def end_demo(self, show_scores=False):
        self.demo = self.audio.demo = False
        self.to_title()                              # also resets the title HUD numbers
        self.wave = 1
        self.title_idle = 0.0
        if show_scores and (self.cfg['scores'] or self.cfg['coopScores']):   # attract loop: show the table
            self.menu, self.menu_t, self.score_highlight = 'scores', 8.0, -1
            self.scores_view = 'solo' if self.cfg['scores'] else 'coop'

    def user_activity(self):
        """Real input: leave the demo (input is swallowed) or restart the title idle timer."""
        self.title_idle = 0.0
        if self.demo:
            self.end_demo()
            return True
        return False

    @staticmethod
    def lane_to(p, q):
        """Direction a lane shot from p travels to hit q, or None if q isn't on p's lane."""
        if is_int(p.gy) and abs(q.gy - p.gy) < 0.15 and abs(q.gx - p.gx) > 0.05:
            return 'right' if q.gx > p.gx else 'left'
        if is_int(p.gx) and abs(q.gx - p.gx) < 0.15 and abs(q.gy - p.gy) > 0.05:
            return 'down' if q.gy > p.gy else 'up'
        return None

    def demo_score_node(self, p, gx, gy):
        """How attractive a junction is for pilot p: danger is bad, firing lines and bonuses good."""
        s = 0.0
        for e in self.enemies:
            d = math.hypot(e.gx - gx, e.gy - gy)
            if e.warp > 0:
                s -= 3 if d < 1.2 else 0
                continue
            s -= 10 if d < 1.2 else 3 if d < 2.2 else 0
            if not e.phased and (abs(e.gy - gy) < 0.15 or abs(e.gx - gx) < 0.15) and d >= 2:
                s += 2.5
        for b in self.bullets:
            if b.owner != 'e':
                continue
            if abs(b.gy - gy) < 0.15 and (gx - b.gx) * b.dx > 0 and abs(gx - b.gx) < 4:
                s -= 6
            if abs(b.gx - gx) < 0.15 and (gy - b.gy) * b.dy > 0 and abs(gy - b.gy) < 4:
                s -= 6
        nearest = None
        for it in self.items:
            d = math.hypot(it.gx - gx, it.gy - gy)
            if ITEMS[it.kind]['good']:
                s += DEMO_BONUS_PULL / (1 + d)
                lane_d = abs(it.gx - gx) + abs(it.gy - gy)       # distance along the lanes
                nearest = lane_d if nearest is None else min(nearest, lane_d)
            elif d < 0.5:
                s -= 8
        if nearest is not None:                                  # a steady pull toward the nearest bonus
            s -= DEMO_BONUS_STEER * nearest
        for m in self.emines:
            if math.hypot(m.gx - gx, m.gy - gy) < 0.5:
                s -= 12
        if p.ammo < 10 and not self.fx_on('lockout'):
            for c in self.cores:
                if c.ready:
                    s += 8 / (1 + math.hypot(c.gx - gx, c.gy - gy))
        for q in self.players:                  # two players: keep some room from the partner
            if q is not p and not q.dead and math.hypot(q.gx - gx, q.gy - gy) < 1.5:
                s -= 6 if self.ff_on() else 3
        home = self.core_for(p)                 # drift back toward its own core
        return s - 0.15 * (abs(gx - home.gx) + abs(gy - home.gy)) + random.random() * 0.6

    def demo_pilot(self, p=None):
        """The computer pilot: used by the demo and by a COMPUTER player in a two-player game."""
        p = p or self.players[0]
        ai = p.ai
        best, bd = None, 1e9

        def partner_in_way(d, dd):              # never shoot through a partner with friendly fire on
            return self.ff_on() and any(q is not p and not q.dead and self.lane_to(p, q) == d and dist(p, q) < dd
                                        for q in self.players)

        def consider(q, d):
            nonlocal best, bd
            dd = dist(p, q)
            if d and dd < bd and not partner_in_way(d, dd):
                best, bd = d, dd
        for e in self.enemies:
            if e.warp <= 0 and not e.phased:
                consider(e, self.lane_to(p, e))
        for b in self.bullets:
            if b.owner == 'e':
                d = self.lane_to(p, b)
                if d and b.dx == -DIRS[d][0] and b.dy == -DIRS[d][1]:
                    consider(b, d)
        for it in self.items:                  # like a player, it shoots hazards (and lives with the effect)
            if not ITEMS[it.kind]['good']:
                consider(it, self.lane_to(p, it))
        for m in self.emines:
            consider(m, self.lane_to(p, m))
        ai.fire = best
        if p.mine_stock > 0 and at_node(p) and any(e.warp <= 0 and not e.phased and dist(p, e) < 2.2 for e in self.enemies):
            self.drop_mine(p)
        if at_node(p) or not p.dir:
            gx, gy = round(p.gx), round(p.gy)
            pick, bs = None, self.demo_score_node(p, gx, gy) + 0.3
            for d in DIR_LIST:
                if not can_go(Obj(gx=float(gx), gy=float(gy)), d):
                    continue
                sc = self.demo_score_node(p, gx + DIRS[d][0], gy + DIRS[d][1]) - (0.4 if d == OPP.get(p.dir) else 0)
                if sc > bs:
                    pick, bs = d, sc
            ai.move = pick
        else:
            dx, dy = DIRS[p.dir]
            bolt = any(b.owner == 'e' and self.lane_to(p, b) == p.dir and b.dx == -dx and b.dy == -dy and dist(p, b) < 2.2
                       for b in self.bullets)
            foe = any(e.warp <= 0 and not e.phased and self.lane_to(p, e) == p.dir and dist(p, e) < 1.3 for e in self.enemies)
            ai.move = OPP[p.dir] if bolt or foe else p.dir
