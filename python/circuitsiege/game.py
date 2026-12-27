# Copyright (c) 2026 Galen Johnson
# SPDX-License-Identifier: MIT
"""The Game: state, rules, waves, intruders, pickups, player, update loop. Input, demo, sprites and
screens are mixed in from their own modules."""

import math
import random

from .util import dbg, DEBUG_INPUT, hexc, is_int, Obj, rand, TAU
from .grid import at_node, can_fire, can_go, CX, CY, DIR_LIST, DIRS, dist, NX, NY, OPP, step_move, sx, sy
from .tables import CORE_CD, CYAN, DEMO_IDLE, LOOK_C, PLAYER_FX, RESPAWN_T, DIFFICULTY, MAX_SCORES, SHIELD_RAM_CD, ecolor, ETYPES, HIT_PTS, ITEM_LIFE, ITEMS, MAX_AMMO, MAX_ITEMS, MAX_MINES, MINE_ARM, MINE_HITS, MINE_RADIUS, LAY_MIN, LAY_MAX, EMINE_ARM, EMINE_PTS, MAX_EMINES, EMINE_COLOR, MAX_PLAYER_SHOTS, MUSIC_LEVELS, pal_for, PALETTES, SPECTRE_CYCLE, SPECTRE_SOLID, TIERS, WHITE
from .settings import key_name, load_config, save_config
from .gfx import build_board
from .pads import Pads
from .sprites import SpritesMixin
from .screens import ScreensMixin
from .controls import InputMixin
from .demo import DemoMixin


class Game(InputMixin, DemoMixin, ScreensMixin, SpritesMixin):
    """One game session: owns all state; the mixins add input handling, the demo
    pilot, and drawing."""

    def __init__(self, canvas, audio, use_pads=True):
        self.cv = canvas
        self.audio = audio
        self.cfg = load_config()
        self.audio.muted = not self.cfg['sound']
        self.hi = int(self.cfg.get('hi', 0) or 0)
        if self.cfg['scores']:
            self.hi = max(self.hi, self.cfg['scores'][0]['s'])
        self.coop_hi = self.cfg['coopScores'][0]['s'] if self.cfg['coopScores'] else 0
        self.entry, self.score_highlight, self.menu_t = None, -1, 0.0
        self.scores_view = 'solo'                 # which table the HIGH SCORES screen shows
        self.gp_idx = 0
        self.setup_idx, self.setup_msg = 0, None
        self.coop = False                         # a two-player game
        self.players, self.cores = [], []
        self.boards = [build_board(p) for p in PALETTES]
        self.pads = Pads(enabled=use_pads)
        self.pad = Obj(connected=bool(self.pads.devices), last_used=False, move=None, fire=None,
                       fire_btn=False, strafe=False, prev=None, stuck=set(), nav_dir=None, nav_t=0.0)
        self.pad_in = []                          # per gamepad: what it asks of its co-op player
        if self.pads.devices:
            names = ', '.join(d.name for d in self.pads.devices)
            self.toast = Obj(text=f'CONTROLLER: {names[:40]}', until=3.5)
        self.toast = None
        self.state = 'title'
        self.paused = False
        self.menu = None            # None | 'help' | 'options' | 'keys'
        self.help_page = 0
        self.opt_idx = 0
        self.key_row = self.key_col = 0
        self.capturing = False
        self.key_msg = None
        self.last_music = 2
        self.go_idx, self.go_ready_at = 0, 0.0
        self.held, self.fire_dirs = [], []
        self.fire_held = self.shift_held = False
        self.fire_tap, self.fire_tap_t = None, 0.0   # last fire key tap, remembered briefly
        self.time = 0.0
        self.shake = 0.0
        self.quit = False
        self.demo, self.demo_t, self.title_idle = False, 0.0, 0.0
        self.rebuild_bindings()
        self.reset_world()
        self.wave = 1
        self.cycle = 1
        self.board_fade = None
        self.players = [self.make_player(0)]

    # Solo-game shorthands (player 1), kept so the rules read naturally and tests stay simple.
    @property
    def player(self):
        return self.players[0]

    @property
    def score(self):
        return self.players[0].score

    @score.setter
    def score(self, v):
        self.players[0].score = v

    @property
    def lives(self):
        return self.players[0].lives

    @lives.setter
    def lives(self, v):
        self.players[0].lives = v

    @property
    def mine_stock(self):
        return self.players[0].mine_stock

    @mine_stock.setter
    def mine_stock(self, v):
        self.players[0].mine_stock = v

    @property
    def core(self):
        return self.cores[0]

    @property
    def ai(self):
        return self.players[0].ai

    def set_canvas(self, canvas):
        """Called when the render scale changes (window resized / fullscreen)."""
        self.cv = canvas
        self.boards = [build_board(p) for p in PALETTES]
        self.board_fade = None

    # ---------------- settings / input plumbing ----------------
    def rebuild_bindings(self):
        self.bind_map = {}
        for a, ks in self.cfg['keys'].items():
            for k in ks:
                if k:
                    self.bind_map[k] = a

    def save(self):
        self.audio.muted = not self.cfg['sound']
        self.rebuild_bindings()
        self.clear_input()
        self.cfg['hi'] = self.hi
        save_config(self.cfg)

    def clear_input(self):
        self.held.clear()
        self.fire_dirs.clear()
        self.fire_held = self.shift_held = False
        self.fire_tap, self.fire_tap_t = None, 0.0

    def act_name(self, a):
        ks = [k for k in self.cfg['keys'][a] if k]
        for m in ('shift', 'ctrl', 'alt'):
            if len(ks) == 2 and 'left ' + m in ks and 'right ' + m in ks:
                return m.upper()
        return '/'.join(key_name(k) for k in ks) or 'UNBOUND'

    def group_name(self, ids):
        def fmt(slot):
            ks = [self.cfg['keys'][a][slot] for a in ids]
            if not all(ks):
                return None
            if ks == ['up', 'left', 'down', 'right']:
                return 'ARROWS'
            n = [key_name(k) for k in ks]
            return ''.join(n) if all(len(x) == 1 for x in n) else ' '.join(n)
        parts = [p for p in (fmt(0), fmt(1)) if p]
        return ' / '.join(parts) if parts else ' '.join(key_name(self.cfg['keys'][a][0] or self.cfg['keys'][a][1]) for a in ids)

    # ---------------- world ----------------
    def reset_world(self):
        self.enemies, self.bullets, self.particles, self.floaters = [], [], [], []
        self.items, self.item_timer, self.fx, self.rings = [], 8.0, {}, []
        self.mines, self.emines = [], []
        self.banner = None
        self.wave_info = None
        self.death_timer = 0.0
        self.setup_cores()

    def setup_cores(self):
        """One recharge core in a solo game; two in co-op, one per player (either player can use both)."""
        spots = [(3, 4), (7, 4)] if self.coop else [(CX, CY)]
        self.cores = [Obj(gx=float(gx), gy=float(gy), ready=True, cd=0.0) for gx, gy in spots]

    def core_for(self, p):
        return self.cores[p.id] if self.coop and p.id < len(self.cores) else self.cores[0]

    def make_player(self, pid):
        """dev: 'solo' (every input drives player 1), or the device chosen on the setup screen."""
        su = self.cfg['setup'][pid]
        p = Obj(id=pid, dev=su['dev'] if self.coop else 'solo', icon=su['icon'], color=su['color'],
                score=0, lives=self.cfg['startDrones'], next_life=10000, mine_stock=0, fx={},
                ai=Obj(move=None, fire=None))
        self.place_player(p)
        return p

    def place_player(self, p):
        c = self.core_for(p)
        p.gx, p.gy, p.dir, p.face, p.speed = c.gx, c.gy, None, 'up', 4.2
        p.ammo, p.inv, p.fire_cd, p.dead, p.respawn_t = MAX_AMMO, 2.5, 0.0, False, 0.0

    def reset_player(self):
        self.place_player(self.players[0])

    def alive_players(self):
        return [p for p in self.players if not p.dead]

    def team_score(self):
        return sum(p.score for p in self.players)

    def hi_now(self):
        return self.coop_hi if self.coop else self.hi

    @staticmethod
    def look_c(p):
        return LOOK_C[p.color]

    def fx_on(self, k):
        return self.fx.get(k, 0) > 0

    @staticmethod
    def pfx_on(p, k):
        return p.fx.get(k, 0) > 0

    def ff_on(self):
        """Friendly fire: co-op only, from Options > GAMEPLAY or during a MISFIRE."""
        return self.coop and (self.cfg['friendlyFire'] or self.fx_on('misfire'))

    def max_tier(self):
        return (self.wave - 1) % len(TIERS) + 1

    @staticmethod
    def cycle_for_wave(n):
        return (n - 1) // len(TIERS) + 1

    def set_cycle(self, c):
        if c == self.cycle:
            return
        self.board_fade = Obj(src=self.boards[(self.cycle - 1) % len(PALETTES)], t=1.2)
        self.cycle = c

    def _reset_board(self):
        self.board_fade = None
        self.reset_world()
        self.players = [self.make_player(i) for i in ((0, 1) if self.coop else (0,))]
        self.state, self.paused = 'play', False
        self.clear_input()

    def new_game(self, two=False):
        """two: a co-op game with the players chosen on the setup screen."""
        self.coop = two
        self.cycle = 1
        self._reset_board()
        self.start_wave(1)

    def continue_game(self):
        w = self.wave
        self._reset_board()
        self.start_wave(w)
        self.banner.sub = f'CONTINUE · CYCLE {self.cycle}'

    def to_title(self):
        self.state, self.paused, self.menu = 'title', False, None
        self.cycle, self.board_fade = 1, None
        self.coop = False
        self.reset_world()
        self.players = [self.make_player(0)]
        self.clear_input()

    def start_wave(self, n):
        self.wave = n
        c = self.cycle_for_wave(n)
        if c != self.cycle:
            self.set_cycle(c)
            self.audio.play('mutate')
            self.toast = Obj(text=f'SYSTEM CYCLE {c}: {pal_for(c)["name"]} · INTRUDERS TAKE {c} HITS', until=self.time + 3.5)
        self.wave_info = Obj(total=8 + 2 * ((n - 1) % len(TIERS)) + 2 * (c - 1), spawned=0, timer=2.0,
                             max_alive=min(3 + n // 2, 8), queue=[], clear_t=0.0,
                             layers=1 if n >= 2 and self.cfg['mineLayer'] else 0)   # mine layers still to warp in
        self.emines = []
        cap = self.max_tier()
        if n == 1:
            sub = 'DEFEND THE BOARD'
        elif cap == 1:
            sub = f'CYCLE {c} · INTRUDERS TAKE {c} HITS'
        else:
            sub = ('NEW THREAT: ' if c == 1 else 'MAX THREAT: ') + ETYPES[TIERS[cap - 1]]['name']
        self.banner = Obj(text=f'WAVE {n}', sub=sub, t=2.2)
        self.bullets = [b for b in self.bullets if b.owner == 'p']

    def add_score(self, n, x=None, y=None, color=WHITE, p=None):
        """Points go to player p (whoever's shot, mine, EMP or ram did it); each earns their own extra drones."""
        p = p or self.players[0]
        p.score += n
        if x is not None:
            self.floaters.append(Obj(x=x, y=y, text=str(n), t=1.0, color=color))
        if p.score >= p.next_life:
            p.next_life += 10000
            p.lives += 1
            self.audio.play('life')
            self.floaters.append(Obj(x=sx(p.gx), y=sy(p.gy) - 20, text='1UP', t=1.5, color=hexc('#7fffb0')))
        if self.demo:
            return
        if self.coop:
            self.coop_hi = max(self.coop_hi, self.team_score())
        elif p.score > self.hi:
            self.hi = p.score

    def burst(self, x, y, color, n=18, spd=160, life=0.6):
        for _ in range(n):
            a = random.random() * TAU
            s = rand(spd * 0.3, spd)
            self.particles.append(Obj(x=x, y=y, vx=math.cos(a) * s, vy=math.sin(a) * s,
                                      life=rand(life * 0.5, life), max=life, color=color, size=rand(1.5, 3)))

    # ---------------- intruders ----------------
    def set_tier(self, e, tier, cyc):
        T = ETYPES[TIERS[tier - 1]]
        e.type = TIERS[tier - 1]
        e.cycle = cyc
        e.speed = min(e.base_speed * T['speed'], 5)
        e.chase = min(0.95, e.base_chase + T['chase'])
        e.hp = e.max_hp = cyc
        e.phase_t, e.phased, e.morph = 0.0, False, 0.0

    def next_of(self, e):
        return (min(ETYPES[e.type]['tier'] + 1, self.max_tier()), e.cycle)

    def fresh_tier(self):
        return 1 + int(random.random() * max(1, self.max_tier() - 2))

    def spawn_enemy(self, spec=None):
        nodes = []
        for i in range(NX):
            for j in range(NY):
                if i not in (0, NX - 1) and j not in (0, NY - 1):
                    continue
                if any(not p.dead and abs(i - p.gx) + abs(j - p.gy) < 5 for p in self.players):
                    continue
                if any(math.hypot(e.gx - i, e.gy - j) < 1 for e in self.enemies):
                    continue
                nodes.append((i, j))
        if not nodes:
            return False
        gx, gy = random.choice(nodes)
        e = Obj(gx=float(gx), gy=float(gy), dir=None, base_speed=min(1.6 + self.wave * 0.15, 3.6) * DIFFICULTY[self.cfg['difficulty']]['speed'],
                base_chase=min(0.3 + self.wave * 0.05, 0.75), warp=0.9, fire_cd=rand(1, 2.5),
                seed=random.random() * 100)
        tier, cyc = spec if spec else (self.fresh_tier(), self.cycle)
        self.set_tier(e, tier, cyc)
        self.enemies.append(e)
        self.audio.play('warp')
        return True

    def nearest_player(self, e):
        """Intruders hunt (and aim at) the nearest drone still on the board."""
        alive = self.alive_players()
        return min(alive, key=lambda p: dist(p, e)) if alive else None

    def choose_enemy_dir(self, e):
        opts = [d for d in DIR_LIST if can_go(e, d)]
        o2 = [d for d in opts if d != OPP.get(e.dir)] or opts
        if not o2:
            return None
        tgt = self.nearest_player(e)
        if tgt and random.random() < e.chase:
            dx, dy = tgt.gx - e.gx, tgt.gy - e.gy
            h = 'right' if dx > 0.1 else 'left' if dx < -0.1 else None
            v = 'down' if dy > 0.1 else 'up' if dy < -0.1 else None
            prefs = [h, v] if abs(dx) >= abs(dy) else [v, h]
            for d in prefs:
                if d and d in o2:
                    return d
        return random.choice(o2)

    def hit_enemy(self, e, by=None):
        """by: the player whose shot, mine, EMP or shield ram did it (gets the points)."""
        T = ETYPES[e.type]
        x, y = sx(e.gx), sy(e.gy)
        col = ecolor(e)
        if getattr(e, 'shielded', False):      # BARRIER: the first hit only breaks the shield
            e.shielded = False
            e.morph = 0.3
            self.burst(x, y, WHITE, 10, 150, 0.35)
            self.audio.play('clank')
            return
        if e.hp > 1:
            e.hp -= 1
            e.morph = 0.25
            self.burst(x, y, WHITE, 8, 140, 0.3)
            self.burst(x, y, col, 6, 120, 0.4)
            self.add_score(HIT_PTS, p=by)
            self.audio.play('clank')
            return
        self.add_score(T['pts'] if e.type == 'layer' else T['pts'] * (e.cycle or 1), x, y - 10, col, by)   # layer: always 50
        big = e.type == 'daemon'
        self.burst(x, y, col, 40 if big else 22, 260 if big else 200, 0.9 if big else 0.6)
        self.burst(x, y, WHITE, 6, 90, 0.3)
        if e in self.enemies:
            self.enemies.remove(e)
        if T['tier'] > 0:
            self.wave_info.queue.append(self.next_of(e))
        if e.type == 'corruptor':
            self.audio.play('split')
            if at_node(e):
                dirs = [d for d in DIR_LIST if can_go(e, d)]
                random.shuffle(dirs)
                dirs = dirs[:2]
            elif is_int(e.gy):
                dirs = ['left', 'right']
            else:
                dirs = ['up', 'down']
            for d in dirs:
                self.enemies.append(Obj(type='shard', gx=e.gx, gy=e.gy, dir=d, speed=min(3.4 + self.wave * 0.1, 4.6),
                                        warp=0.0, fire_cd=99.0, hp=1, max_hp=1, cycle=e.cycle, chase=0.5,
                                        seed=random.random() * 100, morph=0.0, phased=False, phase_t=0.0))
        else:
            self.audio.play('hit')
        self.shake = max(self.shake, 9 if big else 4)

    def enemy_fire(self, e, d, mul=1.0, quiet=False):
        if not can_fire(e, d):
            return
        dx, dy = DIRS[d]
        self.bullets.append(Obj(gx=e.gx + dx * 0.3, gy=e.gy + dy * 0.3, dx=dx, dy=dy,
                                speed=min((5 + self.wave * 0.35) * mul, 11) * DIFFICULTY[self.cfg['difficulty']]['bolt'], owner='e', fast=mul > 1,
                                color=pal_for(e.cycle)['bolt_c'], dead=False))
        if not quiet:
            self.audio.play('eshoot')

    # ---------------- pickups ----------------
    def spawn_item(self):
        keys = [k for k in ITEMS if self.coop or k != 'misfire']   # MISFIRE only means something with two players
        r = random.random() * sum(ITEMS[k]['weight'] for k in keys)
        kind = keys[0]
        for k in keys:
            r -= ITEMS[k]['weight']
            if r <= 0:
                kind = k
                break
        for _ in range(30):
            gx, gy = int(rand(0, NX)), int(rand(0, NY))
            if any(c.gx == gx and c.gy == gy for c in self.cores) or any(math.hypot(gx - p.gx, gy - p.gy) < 3 for p in self.players):
                continue
            if any(it.gx == gx and it.gy == gy for it in self.items):
                continue
            self.items.append(Obj(kind=kind, gx=gx, gy=gy, t=float(ITEM_LIFE)))
            return

    def apply_item(self, it, p=None):
        """p: the player who touched (or shot) it. Shield, Rapid, Twin, Slug, Stun, Drain, Mines, 1UP and
        Data are theirs alone; the other effects hit the whole board."""
        p = p or self.players[0]
        I = ITEMS[it.kind]
        x, y = sx(it.gx), sy(it.gy)
        self.burst(x, y, I['c'], 22, 150)
        self.floaters.append(Obj(x=x, y=y - 16, text=I['name'], t=1.3, color=I['c']))
        if I['dur']:
            (p.fx if it.kind in PLAYER_FX else self.fx)[it.kind] = float(I['dur'])
        k = it.kind
        if k == 'data':
            self.add_score(250 + self.wave * 50, x, y - 30, I['c'], p)
        elif k == 'emp':
            self.rings.append(Obj(x=sx(p.gx), y=sy(p.gy), r=0.0, t=0.6, color=I['c']))
            self.bullets = [b for b in self.bullets if b.owner == 'p']
            for em in list(self.emines):
                self.destroy_enemy_mine(em, by=p)
            for e in list(self.enemies):
                if e in self.enemies and e.warp <= 0:
                    self.hit_enemy(e, p)
            self.audio.play('emp')
            self.shake = max(self.shake, 8)
        elif k == 'life':
            p.lives += 1
            self.audio.play('life')
        elif k == 'barrier':                   # only intruders already on the board
            for e in self.enemies:
                e.shielded = True
        elif k == 'drain':
            p.ammo //= 2
        elif k == 'lockout':
            for c in self.cores:
                c.ready = False
                c.cd = max(c.cd, 0.01)
        elif k == 'mines':
            p.mine_stock = min(MAX_MINES, p.mine_stock + 3)
        elif k == 'misfire':
            self.toast = Obj(text='MISFIRE: FRIENDLY FIRE ON', until=self.time + 2)
        elif k == 'swarm':                     # two extra Glitches (not part of the wave count)
            for _ in range(2):
                self.spawn_enemy((1, self.cycle))
        if k not in ('emp', 'life'):
            self.audio.play('power' if I['good'] else 'malus')

    def fl(self, rate, phase=0.0):
        """Blink phase 0/1 at `rate` flips per second; held at 0 with REDUCE FLASHING on."""
        return 0 if self.cfg['reduceFlashing'] else int(self.time * rate + phase) % 2

    # ---------------- high score tables (solo, and co-op teams) ----------------
    def qualifies(self, s, coop=False):
        rows = self.cfg['coopScores' if coop else 'scores']
        return s > 0 and (len(rows) < MAX_SCORES or s > rows[-1]['s'])

    def mode_tag(self):
        """Difficulty letter, 5 for five starting drones, F if friendly fire was on (co-op)."""
        return (DIFFICULTY[self.cfg['difficulty']]['tag'] + ('5' if self.cfg['startDrones'] == 5 else '')
                + ('F' if self.coop and self.cfg['friendlyFire'] else ''))

    def _initials_for(self, pid):
        return list(self.cfg['initials2' if pid else 'initials'])

    def start_entry(self):
        """Every human player enters initials in turn (a computer player is CPU)."""
        who = [p.id for p in self.players if p.dev != 'cpu']
        self.entry = Obj(who=who, k=0, names=['CPU' if p.dev == 'cpu' else '---' for p in self.players],
                         letters=self._initials_for(who[0]), pos=0)
        self.state = 'initials'

    def finish_entry(self):
        e = self.entry
        pid, initials = e.who[e.k], ''.join(e.letters)
        e.names[pid] = initials
        self.cfg['initials2' if pid else 'initials'] = initials
        e.k += 1
        if e.k < len(e.who):                       # next player's turn
            e.letters, e.pos = self._initials_for(e.who[e.k]), 0
            return
        if self.coop:
            row, key = {'a': e.names[0], 'b': e.names[1], 's': self.team_score(), 'w': self.wave, 'm': self.mode_tag()}, 'coopScores'
        else:
            row, key = {'i': initials, 's': self.score, 'w': self.wave, 'm': self.mode_tag()}, 'scores'
        rows = sorted(self.cfg[key] + [row], key=lambda r: -r['s'])[:MAX_SCORES]
        self.cfg[key] = rows
        self.score_highlight = next((n for n, r in enumerate(rows) if r is row), -1)
        self.scores_view = 'coop' if self.coop else 'solo'
        self.entry = None
        self.state = 'gameover'
        self.go_idx, self.go_ready_at = 0, self.time + 0.6
        self.menu, self.menu_t = 'scores', 0.0     # show the table; closing it reveals the game over menu
        self.save()

    def initials_key(self, code, name):
        L = self.entry.letters
        d = self.ARROWS.get(code)
        if name and len(name) == 1 and 'a' <= name <= 'z':
            L[self.entry.pos] = name.upper()
            self.entry.pos = min(2, self.entry.pos + 1)
            self.audio.play('cancel')
        elif d in ('up', 'down'):
            L[self.entry.pos] = chr(65 + (ord(L[self.entry.pos]) - 65 + (1 if d == 'up' else 25)) % 26)
            self.audio.play('cancel')
        elif d == 'left' or name == 'backspace' or code == 'Backspace':
            self.entry.pos = max(0, self.entry.pos - 1)
        elif d == 'right':
            self.entry.pos = min(2, self.entry.pos + 1)
        elif code in ('Enter', 'Space', 'Escape'):
            self.finish_entry()

    # ---------------- player controls ----------------
    def controls_for(self, p):
        """What player p's controls ask for this frame. A solo player listens to the keyboard and
        the gamepads; in co-op each player hears only their own device. The computer pilot (demo,
        or a COMPUTER player) fills p.ai instead."""
        c = Obj(move=None, fire=None, fire_btn=False, strafe=False, tap=None, ai=False, kb=False)
        if p.dev == 'cpu':
            c.ai, c.move, c.fire = True, p.ai.move, p.ai.fire
            return c
        solo = p.dev == 'solo'
        if solo or p.dev == 'kb':
            c.kb = True
            c.move = self.held[-1] if self.held else None
            c.fire = self.fire_dirs[-1] if self.fire_dirs else None
            c.fire_btn, c.strafe = self.fire_held, self.shift_held
            c.tap = self.fire_tap if self.fire_tap_t > 0 else None
        if solo:
            ins = [self.pad]
        elif p.dev.startswith('pad'):
            i = int(p.dev[3]) - 1
            ins = [self.pad_in[i]] if i < len(self.pad_in) else []
        else:
            ins = []
        for st in ins:
            c.move = c.move or st.move
            c.fire = c.fire or st.fire
            c.fire_btn = c.fire_btn or st.fire_btn
            c.strafe = c.strafe or st.strafe
        return c

    def _pending_cross_shot(self, p, c):
        """Omni fire direction that can't be fired from the current spot (mid-lane, across it)."""
        if c.ai or self.cfg['fireMode'] != 'omni':
            return None
        d = c.fire or (c.tap if c.tap != 'face' else None)
        return d if d and not can_fire(p, d) else None

    # ---------------- mines ----------------
    def drop_mine(self, p=None):
        p = p if p is not None else self.players[0]
        if self.state != 'play' or not p or p.dead or p.mine_stock <= 0:
            return False
        if any(math.hypot(m.gx - p.gx, m.gy - p.gy) < 0.6 for m in self.mines):
            return False                       # not on top of another mine
        self.mines.append(Obj(gx=p.gx, gy=p.gy, arm=MINE_ARM, seed=random.random() * 10, by=p.id))
        p.mine_stock -= 1
        self.audio.play('drop')
        return True

    def explode_mine(self, m):
        x, y, col = sx(m.gx), sy(m.gy), ITEMS['mines']['c']
        self.rings.append(Obj(x=x, y=y, r=0.0, t=0.45, color=col))
        self.burst(x, y, col, 30, 220, 0.6)
        self.burst(x, y, WHITE, 12, 140, 0.4)
        self.audio.play('boom')
        self.shake = max(self.shake, 7)
        pid = getattr(m, 'by', 0)
        by = self.players[pid] if pid < len(self.players) else self.players[0]   # the mine's owner scores
        for em in list(self.emines):
            if math.hypot(em.gx - m.gx, em.gy - m.gy) <= MINE_RADIUS:
                self.destroy_enemy_mine(em, by=by)
        for e in list(self.enemies):
            if e.warp > 0 or math.hypot(e.gx - m.gx, e.gy - m.gy) > MINE_RADIUS:
                continue
            for _ in range(MINE_HITS):
                if e in self.enemies:
                    self.hit_enemy(e, by)

    # ---------------- enemy mines (Mine Layer) ----------------
    def spawn_layer(self):
        if not self.spawn_enemy((1, self.cycle)):
            return False
        e = self.enemies[-1]
        e.type = 'layer'
        e.speed = e.base_speed * ETYPES['layer']['speed']
        e.chase = ETYPES['layer']['chase']
        e.hp = e.max_hp = 1                    # single shot, whatever the cycle
        e.lay_t = rand(LAY_MIN, LAY_MAX)
        return True

    def lay_enemy_mine(self, e):
        if len(self.emines) >= MAX_EMINES or any(math.hypot(m.gx - e.gx, m.gy - e.gy) < 0.6 for m in self.emines):
            return False
        self.emines.append(Obj(gx=e.gx, gy=e.gy, arm=EMINE_ARM, seed=random.random() * 10))
        self.audio.play('drop')
        return True

    def destroy_enemy_mine(self, m, award=True, by=None):
        if m not in self.emines:
            return
        self.emines.remove(m)
        self.burst(sx(m.gx), sy(m.gy), EMINE_COLOR, 14, 130, 0.45)
        if award:
            self.add_score(EMINE_PTS, sx(m.gx), sy(m.gy) - 12, hexc('#ff8080'), by)

    def update_mines(self, dt):
        for m in list(self.mines):
            if m.arm > 0:
                m.arm -= dt
                continue
            if any(e.warp <= 0 and not e.phased and math.hypot(e.gx - m.gx, e.gy - m.gy) < 0.45 for e in self.enemies):
                self.mines.remove(m)
                self.explode_mine(m)

    def shot_limit(self, p=None):
        """Most shots one player may have on screen (Rapid doubles it, Twin doubles it again for the pairs)."""
        p = p or self.players[0]
        return (6 if self.pfx_on(p, 'rapid') else MAX_PLAYER_SHOTS) * (2 if self.pfx_on(p, 'twin') else 1)

    def shots_of(self, p):
        return sum(1 for b in self.bullets if b.owner == 'p' and getattr(b, 'by', 0) == p.id)

    def _shot_ready(self, p):
        return p.fire_cd <= 0.05 and (p.ammo > 0 or self.pfx_on(p, 'rapid')) and self.shots_of(p) < self.shot_limit(p)

    def update_player(self, p, dt):
        c = self.controls_for(p)
        p.fire_cd -= dt
        p.inv -= dt
        stunned = self.pfx_on(p, 'stun')
        want = None if stunned else c.move     # STUN: frozen, no moving or shooting
        if want:
            if not at_node(p):
                dx = DIRS[want][0]
                on_horiz = is_int(p.gy)
                along = on_horiz if dx else not on_horiz
                if along:
                    p.dir = want
                elif not p.dir:
                    if on_horiz:
                        p.dir = 'left' if p.gx - math.floor(p.gx) < 0.5 else 'right'
                    else:
                        p.dir = 'up' if p.gy - math.floor(p.gy) < 0.5 else 'down'
            # If a cross-lane shot is waiting and ready, stop at the junction we reach this frame
            # so it can fire there (otherwise the drone glides through every junction while moving).
            pend = self._pending_cross_shot(p, c)

            def choose(e):                     # called only at junctions, where any shot can fire
                if pend and self._shot_ready(p):
                    return None
                return want if can_go(e, want) else None
            step_move(p, p.speed * (0.5 if self.pfx_on(p, 'slug') else 1) * dt, choose)
            if c.ai:
                lock = bool(c.fire)
            elif self.cfg['fireMode'] == 'facing':
                lock = c.strafe
            else:
                lock = bool(c.fire)
            if not lock:
                if p.dir:
                    p.face = p.dir
                elif at_node(p):
                    p.face = want
        else:
            p.dir = None

        # A tap is remembered for TAP_MEMORY seconds, so a quick press still fires even if
        # it was released before this update (slow frame, or Wayland delivering press and
        # release together), and a cross-lane tap fires at the next junction.
        fdir = None
        if c.ai:
            fdir = c.fire
        elif self.cfg['fireMode'] == 'omni':
            fdir = c.fire or (c.tap if c.tap != 'face' else None)
        elif c.fire_btn or c.tap == 'face':
            fdir = p.face
        if DEBUG_INPUT and c.kb:
            n = self.shots_of(p)
            if not fdir or p.fire_cd > 0:
                why = None                         # nothing asked, or the normal cooldown between shots
            elif p.ammo <= 0 and not self.pfx_on(p, 'rapid'):
                why = f'fire {fdir}: BLOCKED, no charge'
            elif n >= self.shot_limit(p):
                why = f'fire {fdir}: BLOCKED, {n} shots already on screen'
            elif not can_fire(p, fdir):
                why = f'fire {fdir}: WAITING, drone is between junctions at ({p.gx:.2f},{p.gy:.2f}); a cross-lane shot fires at the next junction'
            else:
                why = f'fire {fdir}: FIRED from ({p.gx:.2f},{p.gy:.2f})  [keys={self.fire_dirs} pad={self.pad.fire}]'
            if why and why != getattr(self, '_dbg_fire', None):
                dbg(why)
            self._dbg_fire = why
        if fdir and p.fire_cd <= 0 and not stunned:
            rapid = self.pfx_on(p, 'rapid')
            if p.ammo <= 0 and not rapid:
                self.audio.play('empty')
                p.fire_cd = 0.4
                self.floaters.append(Obj(x=sx(p.gx), y=sy(p.gy) - 18, text='NO CHARGE', t=0.6, color=hexc('#ff6b6b')))
            elif self.shots_of(p) < self.shot_limit(p) and can_fire(p, fdir):
                dx, dy = DIRS[fdir]
                col = self.look_c(p)
                self.bullets.append(Obj(gx=p.gx + dx * 0.25, gy=p.gy + dy * 0.25, dx=dx, dy=dy, speed=14, owner='p', by=p.id, color=col, dead=False))
                if self.pfx_on(p, 'twin'):     # paired shot backwards along the same lane
                    self.bullets.append(Obj(gx=p.gx - dx * 0.25, gy=p.gy - dy * 0.25, dx=-dx, dy=-dy, speed=14, owner='p', by=p.id, color=col, dead=False))
                if not rapid:
                    p.ammo -= 1
                p.fire_cd = 0.085 if rapid else 0.17
                p.face = fdir
                if c.kb:
                    self.fire_tap = None               # the tap has been used
                self.audio.play('shoot')

        for core in self.cores:                    # either player can use either core
            if core.ready and not self.fx_on('lockout') and math.hypot(p.gx - core.gx, p.gy - core.gy) < 0.35 and p.ammo < MAX_AMMO:
                p.ammo = MAX_AMMO
                core.ready, core.cd = False, CORE_CD
                self.audio.play('recharge')
                col = self.core_color(core)
                self.burst(sx(core.gx), sy(core.gy), col, 26, 140)
                self.floaters.append(Obj(x=sx(core.gx), y=sy(core.gy) - 22, text='RECHARGED', t=1.2, color=col))

        for it in list(self.items):
            if math.hypot(p.gx - it.gx, p.gy - it.gy) < 0.45:
                self.items.remove(it)
                self.apply_item(it, p)

    def core_color(self, core):
        """Solo: the classic cyan core; co-op: each core in its owner's colour."""
        return self.look_c(self.players[self.cores.index(core)]) if self.coop else CYAN

    def kill_player(self, p=None):
        """Solo: losing the drone pauses the action ('dying') until it respawns at the core.
        Co-op: the board plays on; the drone respawns at its own core after RESPAWN_T while it has
        drones left, and the game ends once both players are out."""
        p = p or self.players[0]
        if p.dead or p.inv > 0 or self.state != 'play':
            return
        x, y = sx(p.gx), sy(p.gy)
        self.burst(x, y, self.look_c(p), 50, 260, 1.1)
        self.burst(x, y, WHITE, 20, 160, 0.6)
        self.audio.play('die')
        self.shake = 12
        p.lives -= 1
        p.fx = {}                              # the drone's timed effects end with it
        p.dead, p.respawn_t = True, RESPAWN_T
        if not self.coop:
            self.fx = {}
            self.state, self.death_timer = 'dying', RESPAWN_T
        elif all(q.dead and q.lives <= 0 for q in self.players):
            self.state, self.death_timer = 'dying', RESPAWN_T

    def respawn(self, p):
        """Back at its own core; nearby intruders are scattered back to the edges."""
        self.place_player(p)
        c = self.core_for(p)
        self.enemies = [e for e in self.enemies if math.hypot(e.gx - c.gx, e.gy - c.gy) >= 3]

    def friendly_hit(self, q):
        """A partner's shot hit q: a shield blocks it; otherwise KILL or STUN (Options > GAMEPLAY)."""
        x, y = sx(q.gx), sy(q.gy)
        if self.pfx_on(q, 'shield'):
            self.audio.play('absorb')
            self.burst(x, y, ITEMS['shield']['c'], 6, 90, 0.3)
        elif self.cfg['ffEffect'] == 'stun':
            q.fx['stun'] = max(q.fx.get('stun', 0), float(ITEMS['stun']['dur']))
            self.floaters.append(Obj(x=x, y=y - 20, text='STUNNED', t=1.0, color=(191, 244, 255)))
            self.audio.play('clank')
        else:
            self.floaters.append(Obj(x=x, y=y - 20, text='FRIENDLY FIRE', t=1.3, color=hexc('#ff8080')))
            self.kill_player(q)

    # ---------------- update ----------------
    def update(self, dt):
        self.time += dt
        if self.board_fade:
            self.board_fade.t -= dt
            if self.board_fade.t <= 0:
                self.board_fade = None
        self.shake = max(0.0, self.shake - dt * 30)
        for q in list(self.particles):
            q.x += q.vx * dt
            q.y += q.vy * dt
            q.vx *= 0.92
            q.vy *= 0.92
            q.life -= dt
            if q.life <= 0:
                self.particles.remove(q)
        for r in list(self.rings):
            r.r += 900 * dt
            r.t -= dt
            if r.t <= 0:
                self.rings.remove(r)
        for f in list(self.floaters):
            f.y -= 30 * dt
            f.t -= dt
            if f.t <= 0:
                self.floaters.remove(f)

        if self.state == 'dying':
            self.death_timer -= dt
            if self.death_timer <= 0:
                self.bullets = []
                if not self.coop and self.lives > 0:
                    self.respawn(self.players[0])
                    self.state = 'play'
                elif self.demo:
                    self.end_demo(show_scores=True)
                else:
                    self.clear_input()
                    self.audio.play('over')
                    humans = any(p.dev != 'cpu' for p in self.players)
                    if humans and self.qualifies(self.team_score() if self.coop else self.score, self.coop):
                        self.start_entry()          # made the top 10: enter initials first
                    else:
                        self.state = 'gameover'
                        self.go_idx, self.go_ready_at = 0, self.time + 1.2
                    self.save()
            return
        if self.state != 'play':
            return

        if self.banner:
            self.banner.t -= dt
            if self.banner.t <= 0:
                self.banner = None

        self.fire_tap_t -= dt
        for p in self.players:
            if not p.dead:
                self.update_player(p, dt)
            elif p.lives > 0:                   # co-op: back at its own core after a moment
                p.respawn_t -= dt
                if p.respawn_t <= 0:
                    self.respawn(p)

        for fxd in [self.fx] + [p.fx for p in self.players]:
            for k in list(fxd):
                fxd[k] -= dt
                if fxd[k] <= 0:
                    del fxd[k]
        if not self.fx_on('barrier'):          # shields drop when BARRIER ends
            for e in self.enemies:
                e.shielded = False
        frozen, frenzy = self.fx_on('freeze'), self.fx_on('frenzy')

        for core in self.cores:
            if not core.ready:
                core.cd -= dt
                if core.cd <= 0:
                    core.ready = True

        for it in list(self.items):
            it.t -= dt
            if it.t <= 0:
                self.items.remove(it)
        self.item_timer -= dt
        if self.item_timer <= 0:
            self.item_timer = rand(7, 12)
            if len(self.items) < MAX_ITEMS and not self.banner:
                self.spawn_item()

        wi = self.wave_info
        if not self.banner and not frozen and wi.layers > 0 and wi.spawned >= 2 and self.spawn_layer():
            wi.layers -= 1
        if not self.banner and not frozen and wi.spawned < wi.total:
            wi.timer -= dt
            if wi.queue:
                wi.timer = min(wi.timer, 0.8)
            if wi.timer <= 0 and len(self.enemies) < wi.max_alive:
                if self.spawn_enemy(wi.queue[0] if wi.queue else None):
                    wi.spawned += 1
                    if wi.queue:
                        wi.queue.pop(0)
                wi.timer = max(0.5, 1.6 - self.wave * 0.1)

        for e in self.enemies:
            if getattr(e, 'bump_cd', 0) > 0:
                e.bump_cd -= dt
            if e.morph > 0:
                e.morph = max(0.0, e.morph - dt)
            if frozen:
                continue
            if e.warp > 0:
                e.warp -= dt
                continue
            if e.type == 'spectre':
                e.phase_t += dt
                e.phased = e.phase_t % SPECTRE_CYCLE > SPECTRE_SOLID
            step_move(e, e.speed * (1.5 if frenzy else 1) * dt, self.choose_enemy_dir)
            if e.type == 'layer':
                e.lay_t -= dt * (1.7 if frenzy else 1)
                if e.lay_t <= 0:            # blocked (on a mine / board full): retry soon
                    e.lay_t = rand(LAY_MIN, LAY_MAX) if self.lay_enemy_mine(e) else 0.5
            T = ETYPES[e.type]
            if T['fire'] and not e.phased:
                e.fire_cd -= dt * (1.7 if frenzy else 1)
                if e.fire_cd <= 0:
                    base = max(0.9, 2.4 - self.wave * 0.12) * T['fire_mul'] * DIFFICULTY[self.cfg['difficulty']]['fire']
                    e.fire_cd = base * rand(0.8, 1.3)
                    d = None
                    for p in sorted(self.alive_players(), key=lambda q: dist(q, e)):   # the nearest lined-up drone
                        if is_int(e.gy) and is_int(p.gy) and round(e.gy) == round(p.gy) and abs(p.gx - e.gx) > 0.5:
                            d = 'right' if p.gx > e.gx else 'left'
                        elif is_int(e.gx) and is_int(p.gx) and round(e.gx) == round(p.gx) and abs(p.gy - e.gy) > 0.5:
                            d = 'down' if p.gy > e.gy else 'up'
                        if d:
                            break
                    if not d and e.dir and random.random() < (0.4 if e.type == 'daemon' else 0.2):
                        d = e.dir
                    if d:
                        self.enemy_fire(e, d, T.get('bolt_mul', 1.0))
                        if e.type == 'sentinel':
                            self.enemy_fire(e, OPP[d], 1.0, True)

        self.update_mines(dt)
        for em in self.emines:
            if em.arm > 0:
                em.arm -= dt

        for b in self.bullets:
            if frozen and b.owner == 'e':
                continue
            b.gx += b.dx * b.speed * dt
            b.gy += b.dy * b.speed * dt
            if b.gx < -0.7 or b.gx > NX - 0.3 or b.gy < -0.7 or b.gy > NY - 0.3:
                b.dead = True

        for b in self.bullets:                    # player shots: points go to the shooter
            if b.dead or b.owner != 'p':
                continue
            pid = getattr(b, 'by', 0)
            by = self.players[pid] if pid < len(self.players) else self.players[0]
            for e in reversed(self.enemies):
                if e.warp > 0 or e.phased:
                    continue
                if dist(b, e) < (0.5 if e.type == 'daemon' else 0.42):
                    b.dead = True
                    self.hit_enemy(e, by)
                    break
            if b.dead:
                continue
            for em in list(self.emines):          # shooting an enemy mine destroys it
                if math.hypot(b.gx - em.gx, b.gy - em.gy) < 0.4:
                    b.dead = True
                    self.destroy_enemy_mine(em, by=by)
                    self.audio.play('cancel')
                    break
            if b.dead:
                continue
            for it in list(self.items):
                if not ITEMS[it.kind]['good'] and math.hypot(b.gx - it.gx, b.gy - it.gy) < 0.4:
                    b.dead = True
                    self.items.remove(it)
                    if self.cfg['shotHazards'] == 'trigger':   # Options > GAMEPLAY > SHOT HAZARDS
                        self.apply_item(it, by)
                    else:
                        self.add_score(25, sx(it.gx), sy(it.gy) - 12, hexc('#ff8080'), by)
                        self.burst(sx(it.gx), sy(it.gy), hexc('#ff4040'), 14, 120, 0.4)
                        self.audio.play('cancel')
                    break
            if b.dead:
                continue
            for c in self.bullets:
                if c.dead or c.owner != 'e':
                    continue
                if dist(b, c) < 0.32:
                    b.dead = c.dead = True
                    self.add_score(25, p=by)
                    self.burst(sx(b.gx), sy(b.gy), WHITE, 8, 100, 0.3)
                    self.audio.play('cancel')
                    break

        if self.ff_on():                          # friendly fire: shots hit the partner
            for b in self.bullets:
                if b.dead or b.owner != 'p':
                    continue
                q = next((q for q in self.players if q.id != getattr(b, 'by', 0) and not q.dead and q.inv <= 0 and dist(b, q) < 0.32), None)
                if q:
                    b.dead = True
                    self.friendly_hit(q)

        for p in self.players:                    # enemy shots / bodies / mines vs each drone
            if p.dead or self.state != 'play':
                continue
            shielded = self.pfx_on(p, 'shield')
            for em in list(self.emines):
                if em.arm > 0 or math.hypot(em.gx - p.gx, em.gy - p.gy) > 0.4:
                    continue
                if shielded:
                    self.destroy_enemy_mine(em, award=False)
                    self.audio.play('absorb')
                elif p.inv <= 0:
                    self.destroy_enemy_mine(em, award=False)
                    self.audio.play('boom')
                    self.kill_player(p)
                    break
            if p.dead:
                continue
            if shielded:
                for e in list(self.enemies):         # the shield rams intruders: one hit per touch
                    if e.warp > 0 or e.phased or getattr(e, 'bump_cd', 0) > 0 or dist(e, p) >= 0.55:
                        continue
                    e.bump_cd = SHIELD_RAM_CD
                    if e in self.enemies:
                        self.hit_enemy(e, p)
                for b in self.bullets:
                    if not b.dead and b.owner == 'e' and dist(b, p) < 0.55:
                        b.dead = True
                        self.audio.play('absorb')
                        self.burst(sx(b.gx), sy(b.gy), ITEMS['shield']['c'], 6, 90, 0.3)
            elif p.inv <= 0:
                for b in self.bullets:
                    if not b.dead and b.owner == 'e' and dist(b, p) < 0.32:
                        b.dead = True
                        self.kill_player(p)
                        break
                if p.dead:
                    continue
                for e in self.enemies:
                    if e.warp <= 0 and not e.phased and dist(e, p) < 0.55:
                        self.kill_player(p)
                        break
        # intruders and their bolts destroy any bonus they touch (hazards are left alone)
        for it in list(self.items):
            if not self.cfg['foesTakeBonuses'] or not ITEMS[it.kind]['good']:   # Options: FOES TAKE BONUSES
                continue
            hit = any(e.warp <= 0 and not e.phased and math.hypot(e.gx - it.gx, e.gy - it.gy) < 0.45 for e in self.enemies)
            for b in self.bullets:
                if hit:
                    break
                if not b.dead and b.owner == 'e' and math.hypot(b.gx - it.gx, b.gy - it.gy) < 0.4:
                    b.dead = hit = True
            if hit:
                self.items.remove(it)
                self.burst(sx(it.gx), sy(it.gy), ITEMS[it.kind]['c'], 16, 120, 0.45)
                self.floaters.append(Obj(x=sx(it.gx), y=sy(it.gy) - 14, text='LOST', t=0.9, color=hexc('#ff8080')))
                self.audio.play('lost')
        self.bullets = [b for b in self.bullets if not b.dead]

        if self.state == 'play' and wi.spawned >= wi.total and wi.layers == 0 and not self.enemies:
            if wi.clear_t == 0:
                wi.clear_t = 2.0
                parts = []                        # each player still in the game gets their own bonus
                for p in self.players:
                    if p.dead and p.lives <= 0:
                        continue
                    bonus = p.ammo * 10 + self.wave * 200
                    self.add_score(bonus, p=p)
                    parts.append(f'P{p.id + 1} {bonus}' if self.coop else str(bonus))
                self.banner = Obj(text='BOARD SECURED', sub='BONUS ' + ' · '.join(parts), t=2.0)
                self.bullets = []
                self.audio.play('clear')
            else:
                wi.clear_t -= dt
                if wi.clear_t <= 0:
                    self.start_wave(self.wave + 1)

    # ---------------- per-frame ----------------
    def frame(self, dt):
        self.poll_pad(dt)
        if self.state == 'title' and not self.menu:
            self.title_idle += dt
            if self.title_idle >= DEMO_IDLE and self.cfg['demoMode']:
                self.start_demo()
        elif not self.demo:
            self.title_idle = 0.0
        if self.state == 'play' and not self.paused and not self.menu:
            for p in self.players:                 # the computer pilot (demo, or a COMPUTER player)
                if p.dev == 'cpu' and not p.dead:
                    self.demo_pilot(p)
        if self.demo and not self.paused:
            self.demo_t -= dt
            if self.demo_t <= 0:
                self.end_demo(show_scores=True)
        if self.menu == 'scores' and self.menu_t > 0:   # attract-mode table closes by itself
            self.menu_t -= dt
            if self.menu_t <= 0:
                self.menu, self.title_idle = None, 0.0
        if not self.paused and not self.menu:
            self.update(dt)
        else:
            self.time += dt
        self.update_music()
        self.render()

    def update_music(self):
        level = MUSIC_LEVELS[self.cfg['music']]
        if level <= 0 or self.state in ('gameover', 'initials'):
            self.audio.music(None, 0)
            return
        if self.state == 'title':
            key = ('title', 104, False)
        else:
            key = ('play', 118 + min(self.wave - 1, 10) * 2, self.wave >= 3)
        vol = level
        if self.paused or (self.menu and self.state != 'title'):
            vol *= 0.3
        elif self.state == 'dying':
            vol *= 0.5
        self.audio.music(key, vol)
