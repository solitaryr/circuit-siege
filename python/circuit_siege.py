#!/usr/bin/env python3
"""
CIRCUIT SIEGE - Python / pygame edition
=======================================

An original lane-grid arcade shooter. You are a security drone patrolling the
traces of a circuit board: move and shoot only along the traces, recharge at the
central core, and purge the intruders before they purge you.

This is a port of the browser version (../html/index.html) with the same rules,
balance, graphics style, synthesized sound and music, keyboard remapping and
gamepad support.

    pip install -r requirements.txt
    python circuit_siege.py

Keys (defaults, remappable in Options > Controls):
    Arrows / WASD move     I J K L fire (omni mode)     Space fire / Shift strafe (facing mode)
    P / Esc pause          H how to play                O options
    M sound fx             N music                      F11 fullscreen
"""

import json
import math
import os
import random
import sys
import threading

try:
    import numpy as np
except ImportError:  # pragma: no cover
    sys.exit("Circuit Siege needs numpy:  pip install -r requirements.txt")
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')
try:
    import pygame
except ImportError:  # pragma: no cover
    sys.exit("Circuit Siege needs pygame:  pip install -r requirements.txt")

try:
    from pygame._sdl2 import controller as sdl_controller
except Exception:  # pragma: no cover - older pygame builds
    sdl_controller = None

TAU = math.tau

# ============================================================
#  Geometry
# ============================================================
NX, NY = 11, 9             # lane counts (vertical, horizontal)
CELL = 60                  # distance between lanes
OX, OY = 48, 88            # top-left node
LW = 20                    # trace width
W = OX * 2 + (NX - 1) * CELL
H = OY + (NY - 1) * CELL + 36
CX, CY = 5, 4              # centre node (recharge core)


def sx(g):
    return OX + g * CELL


def sy(g):
    return OY + g * CELL


DIRS = {'up': (0, -1), 'down': (0, 1), 'left': (-1, 0), 'right': (1, 0)}
OPP = {'up': 'down', 'down': 'up', 'left': 'right', 'right': 'left'}
DIR_LIST = ['up', 'down', 'left', 'right']
ANG = {'right': 0.0, 'down': math.pi / 2, 'left': math.pi, 'up': -math.pi / 2}

MAX_AMMO = 40
DEMO_IDLE, DEMO_LENGTH = 25, 60   # demo starts after this long idle on the title, and runs this long
TAP_MEMORY = 0.35          # seconds a fire-key tap stays valid if the key is already released
MAX_PLAYER_SHOTS = 3
CORE_CD = 6                # seconds for the core to recharge after use


def rand(a, b):
    return random.uniform(a, b)


def is_int(v):
    return abs(v - round(v)) < 1e-4


def at_node(e):
    return is_int(e.gx) and is_int(e.gy)


def in_bounds(gx, gy):
    return -1e-6 <= gx <= NX - 1 + 1e-6 and -1e-6 <= gy <= NY - 1 + 1e-6


def dist(a, b):
    return math.hypot(a.gx - b.gx, a.gy - b.gy)


def hexc(s):
    s = s.lstrip('#')
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


class Obj:
    """Tiny attribute bag used for every game entity."""

    def __init__(self, **kw):
        self.__dict__.update(kw)


def can_go(e, d):
    if not d:
        return False
    dx, dy = DIRS[d]
    if dx and not is_int(e.gy):
        return False
    if dy and not is_int(e.gx):
        return False
    if at_node(e):
        return in_bounds(round(e.gx) + dx, round(e.gy) + dy)
    return True


def can_fire(e, d):
    dx, dy = DIRS[d]
    return is_int(e.gy) if dx else is_int(e.gx)



def step_move(e, amount, choose):
    """Move e along the lanes by `amount` cells; choose(e) picks a direction at each node."""
    guard = 0
    while amount > 1e-6 and guard < 12:
        guard += 1
        if at_node(e):
            e.gx, e.gy = float(round(e.gx)), float(round(e.gy))
            nd = choose(e)
            if not nd or not can_go(e, nd):
                e.dir = None
                return
            e.dir = nd
        if not e.dir:
            return
        dx, dy = DIRS[e.dir]
        if dx:
            target = math.floor(e.gx + 1e-4) + 1 if dx > 0 else math.ceil(e.gx - 1e-4) - 1
            rem = abs(target - e.gx)
        else:
            target = math.floor(e.gy + 1e-4) + 1 if dy > 0 else math.ceil(e.gy - 1e-4) - 1
            rem = abs(target - e.gy)
        m = min(amount, rem)
        e.gx += dx * m
        e.gy += dy * m
        amount -= m
        if m >= rem - 1e-6:
            if dx:
                e.gx = float(target)
            else:
                e.gy = float(target)


# ============================================================
#  Intruders, cycles, palettes, pickups
# ============================================================
# Five levels. Destroying an intruder replaces it with ONE intruder of the next level.
# Waves follow the ladder (wave 1 = Glitch only ... wave 5 = up to Corruptor); wave 6
# starts over in the next CYCLE, where every intruder takes as many hits as its cycle.
TIERS = ['glitch', 'spectre', 'sentinel', 'daemon', 'corruptor']
ETYPES = {
    'glitch':    dict(tier=1, name='GLITCH',    pts=100, fire=True,  speed=1.0,  chase=0.0,  fire_mul=1.0),
    'spectre':   dict(tier=2, name='SPECTRE',   pts=150, fire=True,  speed=1.2,  chase=0.1,  fire_mul=0.8),
    'sentinel':  dict(tier=3, name='SENTINEL',  pts=250, fire=True,  speed=0.85, chase=0.05, fire_mul=0.9),
    'daemon':    dict(tier=4, name='DAEMON',    pts=400, fire=True,  speed=1.6,  chase=0.3,  fire_mul=0.45, bolt_mul=1.3),
    'corruptor': dict(tier=5, name='CORRUPTOR', pts=650, fire=True,  speed=1.35, chase=0.15, fire_mul=0.55),
    'shard':     dict(tier=0, name='SHARD',     pts=50,  fire=False, speed=1.0,  chase=0.0,  fire_mul=1.0),
}
HIT_PTS = 10
SPECTRE_SOLID, SPECTRE_CYCLE = 2.0, 3.2

PALETTES = [
    dict(name='NEON', bg='#040912', trace=(0, 255, 210), chip_top='#0f2238', chip_bot='#091626',
         chip_line=(60, 140, 200), label=(120, 180, 230), eye='#ff2d55', bolt='#ff8aa0',
         enemy=dict(glitch='#ff3b5c', alt=(0, 200, 255), corruptor='#ff4dff', spectre='#3dff8a',
                    sentinel='#9d7bff', daemon='#f4f4ff', shard='#ffa630')),
    dict(name='INFERNO', bg='#0d0503', trace=(255, 120, 40), chip_top='#2a1208', chip_bot='#180904',
         chip_line=(200, 90, 40), label=(230, 150, 110), eye='#00e0ff', bolt='#ffe08a',
         enemy=dict(glitch='#ffd23d', alt=(255, 40, 0), corruptor='#ff6a1a', spectre='#ff3b3b',
                    sentinel='#ff8fd0', daemon='#fff2d0', shard='#ffe9a8')),
    dict(name='TOXIC', bg='#030a03', trace=(140, 255, 60), chip_top='#0f2410', chip_bot='#081408',
         chip_line=(80, 180, 60), label=(150, 220, 120), eye='#ff3df0', bolt='#e6ff9a',
         enemy=dict(glitch='#c6ff3d', alt=(255, 0, 180), corruptor='#3dffc0', spectre='#f0ff8a',
                    sentinel='#ffc23d', daemon='#ffffff', shard='#7dff3d')),
    dict(name='ULTRAVIOLET', bg='#07030f', trace=(190, 90, 255), chip_top='#1c0f33', chip_bot='#0f0820',
         chip_line=(140, 80, 220), label=(190, 150, 240), eye='#ffe14d', bolt='#f0b0ff',
         enemy=dict(glitch='#ff5cf0', alt=(80, 255, 200), corruptor='#8f6bff', spectre='#5cc8ff',
                    sentinel='#ffb35c', daemon='#ffffff', shard='#ff9ef5')),
]
for _p in PALETTES:  # pre-convert colours
    _p['bg_c'] = hexc(_p['bg'])
    _p['eye_c'] = hexc(_p['eye'])
    _p['bolt_c'] = hexc(_p['bolt'])
    _p['enemy_c'] = {k: (v if isinstance(v, tuple) else hexc(v)) for k, v in _p['enemy'].items()}


def pal_for(c):
    return PALETTES[(max(1, c) - 1) % len(PALETTES)]


def ecolor(e):
    return pal_for(getattr(e, 'cycle', 1) or 1)['enemy_c'][e.type]


ITEMS = {
    'data':    dict(name='DATA',    good=True,  color='#ffe14d', weight=22, dur=0,  tag='+PTS',      info='Bonus points: 250 + 50 x wave.'),
    'shield':  dict(name='SHIELD',  good=True,  color='#5cc8ff', weight=12, dur=8,  tag='8 SEC',     info='Blocks every bolt and ram for 8 seconds.'),
    'rapid':   dict(name='RAPID',   good=True,  color='#ff9f1a', weight=12, dur=8,  tag='8 SEC',     info='Double fire rate, 6 shots, no charge used.'),
    'freeze':  dict(name='FREEZE',  good=True,  color='#bff4ff', weight=8,  dur=4,  tag='4 SEC',     info='Intruders and their bolts freeze solid.'),
    'emp':     dict(name='EMP',     good=True,  color='#c38bff', weight=7,  dur=0,  tag='HIT ALL',   info='Wipes all enemy bolts and hits every intruder.'),
    'life':    dict(name='1UP',     good=True,  color='#7fffb0', weight=3,  dur=0,  tag='+DRONE',    info='An extra drone.'),
    'drain':   dict(name='DRAIN',   good=False, color='#ff4040', weight=8,  dur=0,  tag='-50% CHG',  info='Halves your charge.'),
    'slug':    dict(name='SLUG',    good=False, color='#ff4040', weight=8,  dur=6,  tag='SLOW 6s',   info='Your drone moves at half speed.'),
    'frenzy':  dict(name='FRENZY',  good=False, color='#ff4040', weight=8,  dur=6,  tag='FAST FOES', info='Intruders move and fire faster.'),
    'lockout': dict(name='LOCKOUT', good=False, color='#ff4040', weight=6,  dur=12, tag='CORE OFF',  info='The recharge core shuts down for 12s.'),
}
for _i in ITEMS.values():
    _i['c'] = hexc(_i['color'])
GOOD_ITEMS = [k for k, v in ITEMS.items() if v['good']]
BAD_ITEMS = [k for k, v in ITEMS.items() if not v['good']]
ITEM_LIFE, MAX_ITEMS = 8, 2

DEBUG_INPUT = '--debug-input' in sys.argv


def dbg(msg):
    if DEBUG_INPUT:
        print('[input]', msg, flush=True)


CYAN = hexc('#5cf2ff')
MAGENTA = hexc('#ff4dff')
YELLOW = hexc('#ffe14d')
RED = hexc('#ff3b5c')
DIM = hexc('#7fa6bf')
TEXT = hexc('#9fc8e0')
WHITE = (255, 255, 255)

# ============================================================
#  Settings (saved as JSON in the user's config directory)
# ============================================================
ACTIONS = [
    ('up', 'MOVE UP'), ('down', 'MOVE DOWN'), ('left', 'MOVE LEFT'), ('right', 'MOVE RIGHT'),
    ('fireUp', 'FIRE UP'), ('fireDown', 'FIRE DOWN'), ('fireLeft', 'FIRE LEFT'), ('fireRight', 'FIRE RIGHT'),
    ('fire', 'FIRE FORWARD'), ('strafe', 'STRAFE'),
]
ACTION_LABEL = dict(ACTIONS)
DEFAULT_KEYS = {
    'up': ['up', 'w'], 'down': ['down', 's'], 'left': ['left', 'a'], 'right': ['right', 'd'],
    'fireUp': ['i', None], 'fireDown': ['k', None], 'fireLeft': ['j', None], 'fireRight': ['l', None],
    'fire': ['space', None], 'strafe': ['left shift', 'right shift'],
}
RESERVED = {'escape', 'return', 'enter', 'p', 'h', 'o', 'm', 'n', 'q', 'backspace', 'delete', 'tab', 'f11'}
MOVE_ACT = {'up': 'up', 'down': 'down', 'left': 'left', 'right': 'right'}
FIRE_ACT = {'fireUp': 'up', 'fireDown': 'down', 'fireLeft': 'left', 'fireRight': 'right'}
MOVE_IDS = ['up', 'left', 'down', 'right']
FIRE_IDS = ['fireUp', 'fireLeft', 'fireDown', 'fireRight']
MUSIC_LEVELS = [0, 0.15, 0.26, 0.42]
MUSIC_NAMES = ['OFF', 'LOW', 'MED', 'HIGH']


def config_dir():
    if sys.platform.startswith('win'):
        base = os.environ.get('APPDATA', os.path.expanduser('~'))
    elif sys.platform == 'darwin':
        base = os.path.expanduser('~/Library/Application Support')
    else:
        base = os.environ.get('XDG_CONFIG_HOME', os.path.expanduser('~/.config'))
    d = os.path.join(base, 'circuit-siege')
    try:
        os.makedirs(d, exist_ok=True)
    except OSError:
        pass
    return d


CONFIG_FILE = os.path.join(config_dir(), 'settings.json')


def load_config():
    cfg = dict(fireMode='omni', sound=True, music=2, keys={k: list(v) for k, v in DEFAULT_KEYS.items()}, hi=0)
    try:
        with open(CONFIG_FILE) as f:
            saved = json.load(f)
        for k in ('fireMode', 'sound', 'music', 'hi'):
            if k in saved:
                cfg[k] = saved[k]
        if isinstance(saved.get('keys'), dict):
            for a in DEFAULT_KEYS:
                v = saved['keys'].get(a)
                if isinstance(v, list) and len(v) == 2:
                    cfg['keys'][a] = [x if isinstance(x, str) and x not in RESERVED else None for x in v]
    except (OSError, ValueError):
        pass
    if cfg['fireMode'] not in ('omni', 'facing'):
        cfg['fireMode'] = 'omni'
    if not isinstance(cfg['music'], int) or not 0 <= cfg['music'] < len(MUSIC_LEVELS):
        cfg['music'] = 2
    return cfg


def save_config(cfg):
    try:
        with open(CONFIG_FILE, 'w') as f:
            json.dump(cfg, f, indent=1)
    except OSError:
        pass


KEY_LABELS = {'up': 'UP', 'down': 'DOWN', 'left': 'LEFT', 'right': 'RIGHT', 'space': 'SPACE',
              'left shift': 'L-SHIFT', 'right shift': 'R-SHIFT', 'left ctrl': 'L-CTRL', 'right ctrl': 'R-CTRL',
              'left alt': 'L-ALT', 'right alt': 'R-ALT', 'caps lock': 'CAPS', 'page up': 'PG UP',
              'page down': 'PG DN', 'insert': 'INS'}


def key_name(k):
    if not k:
        return '-'
    if k in KEY_LABELS:
        return KEY_LABELS[k]
    if k.startswith('[') and k.endswith(']'):
        return 'NUM ' + k[1:-1].upper()
    return k.upper()


# ============================================================
#  Audio: everything is synthesized with numpy at start-up
# ============================================================
SR = 22050
GAIN = 2.4                 # overall loudness
MUSIC_TRIM = 0.5           # keeps music under the sound effects, as in the web version


def _phase(f0, dur, f1=None, n=None):
    n = n if n is not None else int(SR * dur)
    t = np.arange(n) / SR
    if f1 and f1 != f0:
        k = math.log(f1 / f0)
        return TAU * f0 * dur / k * (np.exp(k * t / dur) - 1.0)
    return TAU * f0 * t


def _wave(kind, ph):
    if kind == 'sine':
        return np.sin(ph)
    if kind == 'square':
        return np.sign(np.sin(ph))
    frac = (ph / TAU) % 1.0
    if kind == 'sawtooth':
        return 2.0 * frac - 1.0
    return 2.0 * np.abs(2.0 * frac - 1.0) - 1.0       # triangle


def _soft_saw(ph, harmonics=8):
    out = np.zeros_like(ph)
    for k in range(1, harmonics + 1):
        out += np.sin(k * ph) / k
    return out * 0.6


def _exp_env(n, v, attack=0.005):
    a = max(1, int(SR * attack))
    env = v * np.exp(np.log(0.0001 / max(v, 1e-6)) * np.arange(n) / max(n, 1))
    env[:a] *= np.linspace(0, 1, a)
    return env


def _sustain_env(n, v, attack, release):
    env = np.full(n, v)
    a = min(n, max(1, int(SR * attack)))
    r = min(n - a, max(1, int(SR * release)))
    env[:a] = np.linspace(0, v, a)
    if r > 0:
        env[n - r:] = np.linspace(v, 0, r)
    return env


def tone(f, d, kind='square', v=0.06, f2=None):
    n = int(SR * d)
    return _wave(kind, _phase(f, d, f2, n)) * _exp_env(n, v)


def noise(d, v=0.15, smooth=0.3):
    n = int(SR * d)
    x = np.random.uniform(-1, 1, n) * np.linspace(1, 0, n)
    if smooth > 0:      # cheap one-pole low-pass whose cutoff falls over time (like the web version)
        y = np.empty(n)
        acc = 0.0
        coef = np.linspace(1 - smooth, 0.05, n)
        for i in range(n):
            acc += coef[i] * (x[i] - acc)
            y[i] = acc
        x = y * 1.6
    return x * v


def noise_fast(d, v=0.15, kernel=12):
    """Vectorised filtered noise for the music renderer (no per-sample Python loop)."""
    n = int(SR * d)
    k = np.exp(-np.arange(kernel) / (kernel / 3.0))
    x = np.convolve(np.random.uniform(-1, 1, n + kernel), k / k.sum() * 3.0, mode='valid')[:n]
    return x * np.linspace(1, 0, n) * v


def mix(parts):
    """parts: list of (array, delay_seconds)"""
    n = max(int(SR * dly) + len(a) for a, dly in parts)
    out = np.zeros(n)
    for a, dly in parts:
        s = int(SR * dly)
        out[s:s + len(a)] += a
    return out


def make_sound(arr, gain=GAIN):
    data = np.clip(arr * gain, -1, 1)
    data = (data * 32767).astype(np.int16)
    channels = pygame.mixer.get_init()[2]
    if channels == 2:
        data = np.ascontiguousarray(np.column_stack([data, data]))
    return pygame.sndarray.make_sound(data)


def build_sfx():
    S = {
        'shoot':    tone(1400, 0.09, 'square', 0.04, 500),
        'eshoot':   tone(300, 0.14, 'sawtooth', 0.035, 120),
        'empty':    tone(120, 0.06, 'square', 0.04),
        'hit':      mix([(noise(0.25, 0.18, 0.5), 0), (tone(600, 0.2, 'triangle', 0.05, 80), 0)]),
        'cancel':   tone(2200, 0.05, 'triangle', 0.04, 1200),
        'split':    mix([(noise(0.2, 0.12, 0.6), 0), (tone(900, 0.15, 'square', 0.04, 1800), 0)]),
        'clank':    mix([(tone(1900, 0.07, 'square', 0.05, 900), 0), (noise(0.08, 0.1, 0.8), 0)]),
        'mutate':   mix([(tone(200, 0.25, 'sawtooth', 0.05, 700), 0), (tone(210, 0.25, 'sawtooth', 0.04, 720), 0.05)]),
        'warp':     tone(80, 0.5, 'sine', 0.05, 600),
        'die':      mix([(noise(0.9, 0.3, 0.4), 0), (tone(400, 0.9, 'sawtooth', 0.06, 40), 0)]),
        'recharge': mix([(tone(f, 0.12, 'triangle', 0.06), i * 0.06) for i, f in enumerate([523, 659, 784, 1046])]),
        'packet':   mix([(tone(f, 0.08, 'square', 0.04), i * 0.05) for i, f in enumerate([880, 1320, 1760])]),
        'power':    mix([(tone(f, 0.1, 'triangle', 0.06), i * 0.05) for i, f in enumerate([523, 784, 1046, 1568])]),
        'malus':    mix([(tone(400, 0.35, 'sawtooth', 0.06, 90), 0), (tone(415, 0.35, 'square', 0.03, 95), 0.04)]),
        'emp':      mix([(noise(0.6, 0.25, 0.7), 0), (tone(1600, 0.5, 'sine', 0.07, 60), 0)]),
        'absorb':   tone(2600, 0.06, 'sine', 0.05, 1800),
        'clear':    mix([(tone(f, 0.16, 'triangle', 0.06), i * 0.08) for i, f in enumerate([392, 523, 659, 784, 1046, 1318])]),
        'life':     mix([(tone(f, 0.1, 'square', 0.05), i * 0.09) for i, f in enumerate([660, 880, 660, 1320])]),
        'over':     mix([(tone(f, 0.35, 'triangle', 0.07), i * 0.3) for i, f in enumerate([440, 370, 311, 220])]),
    }
    return {k: make_sound(v) for k, v in S.items()}


# ---- music: an original 8-bar synthwave loop in A minor ----
def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12)


PROG = [
    (45, (69, 72, 76)), (41, (69, 72, 77)), (48, (67, 72, 76)), (43, (67, 71, 74)),
    (38, (69, 74, 77)), (45, (69, 72, 76)), (41, (69, 72, 77)), (40, (68, 71, 76)),
]
LEAD = [
    [(0, 76, 3), (3, 74, 1), (4, 72, 2), (6, 69, 2), (8, 72, 4), (12, 76, 4)],
    [(0, 77, 4), (4, 76, 2), (6, 72, 2), (8, 69, 6), (14, 72, 2)],
    [(0, 79, 3), (3, 77, 1), (4, 76, 4), (8, 72, 2), (10, 74, 2), (12, 76, 4)],
    [(0, 74, 6), (6, 71, 2), (8, 67, 4), (12, 71, 2), (14, 74, 2)],
    [(0, 77, 2), (2, 76, 2), (4, 74, 4), (8, 69, 2), (10, 72, 2), (12, 74, 4)],
    [(0, 76, 4), (4, 72, 2), (6, 76, 2), (8, 81, 6), (14, 79, 2)],
    [(0, 77, 3), (3, 76, 1), (4, 74, 2), (6, 72, 2), (8, 69, 4), (12, 72, 4)],
    [(0, 71, 4), (4, 68, 2), (6, 71, 2), (8, 76, 8)],
]


def render_music(mode, bpm, hot):
    """Render one seamless loop. Title: 8 bars, calm. Play: 16 bars (lead on the second pass)."""
    spb = 60.0 / bpm / 4
    steps = 128 if mode == 'title' else 256
    n = int(steps * spb * SR)
    tail = int(SR * 2.5)
    out = np.zeros(n + tail)
    send = np.zeros(n + tail)

    def put(arr, t, buf=out):
        s = int(t * SR)
        buf[s:s + len(arr)] += arr[:len(buf) - s]

    play = mode == 'play'
    for step in range(steps):
        t = step * spb
        bar, s = (step // 16) % 8, step % 16
        bass, tri = PROG[bar]
        if play:
            if s % 4 == 0 or (bar % 2 == 1 and s == 10):
                put(tone(150, 0.32, 'sine', 0.45, 42), t)
            if s in (4, 12):
                put(noise_fast(0.16, 0.2), t)
                put(tone(200, 0.08, 'triangle', 0.1, 120), t)
            if s % 4 == 2:
                h = np.diff(np.random.uniform(-1, 1, int(SR * 0.05) + 1)) * np.linspace(0.09, 0, int(SR * 0.05))
                put(h, t)
            elif hot and s % 2 == 1:
                h = np.diff(np.random.uniform(-1, 1, int(SR * 0.03) + 1)) * np.linspace(0.035, 0, int(SR * 0.03))
                put(h, t)
            if s % 2 == 0:
                d = spb * 1.8
                nn = int(SR * d)
                put(_soft_saw(_phase(mtof(bass + (12 if s % 4 == 2 else 0)), d, n=nn), 6) * _exp_env(nn, 0.14), t)
        # arpeggio
        note = tri[[0, 1, 2, 1][s % 4]] + 12 * ((s // 4) % 2)
        d = spb * 0.9
        nn = int(SR * d)
        a = _soft_saw(_phase(mtof(note), d, n=nn), 5 if play else 3) * _exp_env(nn, 0.03 if play else 0.025)
        put(a, t)
        put(a * 0.5, t, send)
        # pad
        if s == 0:
            d = spb * 16
            nn = int(SR * d)
            env = _sustain_env(nn, 0.02, 0.35, 0.3)
            for m in tri:
                for det in (-9, 9):
                    put(_soft_saw(_phase(mtof(m - 12) * 2 ** (det / 1200), d, n=nn), 5) * env, t)
        # lead: always on the title loop, second pass in game
        if not play or step >= 128:
            for st, m, ln in LEAD[bar]:
                if st == s:
                    d = spb * ln
                    nn = int(SR * d)
                    env = _sustain_env(nn, 1.0, 0.01, 0.08)
                    ld = (np.sign(np.sin(_phase(mtof(m), d, n=nn))) * 0.045 * 0.7
                          + _soft_saw(_phase(mtof(m) * 2 ** (12 / 1200), d, n=nn), 6) * 0.018) * env
                    put(ld, t)
                    put(ld * 0.6, t, send)
    # feedback echo (3 sixteenths), then fold the tail back so the loop is seamless
    D = int(spb * 3 * SR)
    echo = np.zeros_like(send)
    g = 0.28
    for k in range(1, 9):
        echo[k * D:] += send[:len(send) - k * D] * g
        g *= 0.32
    out += echo
    loop = out[:n].copy()
    loop[:tail] += out[n:n + tail]
    return np.tanh(loop * 1.4) / 1.4


class Audio:
    def __init__(self):
        self.ok = pygame.mixer.get_init() is not None
        self.sfx = build_sfx() if self.ok else {}
        self.muted = False
        self.demo = False                 # sound effects are silent during the demo
        self.music_cache = {}
        self.music_key = None
        self.music_chan = pygame.mixer.Channel(0) if self.ok else None
        self.rendered = {}          # key -> numpy loop, filled by a background thread
        if self.ok:
            pygame.mixer.set_reserved(1)
            keys = [('title', 104, False)] + [('play', 118 + i * 2, i >= 2) for i in range(11)]
            threading.Thread(target=self._prerender, args=(keys,), daemon=True).start()

    def _prerender(self, keys):
        import time as _t
        for k in keys:
            if k not in self.rendered:
                self.rendered[k] = render_music(*k)
                _t.sleep(0.05)            # leave the game loop plenty of room

    def play(self, name):
        if self.ok and not self.muted and not self.demo:
            self.sfx[name].play()

    def music(self, key, volume):
        """key: None (off) or (mode, bpm, hot)."""
        if not self.ok:
            return
        if key != self.music_key:
            self.music_key = key
            if key is None:
                self.music_chan.fadeout(400)
            else:
                if key not in self.music_cache:
                    arr = self.rendered.get(key)
                    self.music_cache[key] = make_sound(arr if arr is not None else render_music(*key))
                self.music_chan.play(self.music_cache[key], loops=-1, fade_ms=300)
        if key is not None:
            self.music_chan.set_volume(min(1.0, volume * GAIN * MUSIC_TRIM))


# ============================================================
#  Drawing helpers
#  All game code draws in logical 696x604 coordinates; these helpers multiply by the
#  render scale S so the canvas is drawn at (close to) the window's real resolution.
#  That keeps text and lines sharp instead of stretching a small image.
# ============================================================
S = 1                      # render scale, set by set_scale()
_fonts = {}
_text_cache = {}
_glow_cache = {}


def opaque(size):
    """A surface with NO alpha channel. On Wayland, pygame.Surface(size) inherits the
    window's ARGB format, so 'solid' surfaces end up partly transparent (black boxes,
    see-through board). Explicit XRGB masks keep the canvas and boards truly opaque."""
    return pygame.Surface((max(1, round(size[0])), max(1, round(size[1]))), 0, 32, (0xff0000, 0x00ff00, 0x0000ff, 0))


def set_scale(s):
    global S
    S = s
    _fonts.clear()
    _text_cache.clear()
    _glow_cache.clear()


def _w(width):
    return 0 if width == 0 else max(1, round(width * S))


def _pts(pts):
    return [(px * S, py * S) for px, py in pts]


def font(px):
    f = _fonts.get(px)
    if f is None:
        f = pygame.font.SysFont('liberationmono,couriernew,courier,dejavusansmono,monospace', px, bold=True)
        _fonts[px] = f
    return f


def _text_surface(s, px, color, blur):
    key = (s, px, color, blur)
    surf = _text_cache.get(key)
    if surf is None:
        base = font(px).render(s, True, color)
        if blur:
            pad = blur
            w, h = base.get_width() + pad * 2, base.get_height() + pad * 2
            g = pygame.Surface((w, h), pygame.SRCALPHA)
            g.blit(base, (pad, pad))
            small = pygame.transform.smoothscale(g, (max(1, w // 4), max(1, h // 4)))
            g = pygame.transform.smoothscale(small, (w, h))
            g.set_alpha(150)
            out = pygame.Surface((w, h), pygame.SRCALPHA)
            out.blit(g, (0, 0))
            out.blit(base, (pad, pad))
            surf = (out, pad)
        else:
            surf = (base, 0)
        if len(_text_cache) > 800:
            _text_cache.clear()
        _text_cache[key] = surf
    return surf


def text(dst, s, x, y, size, color, align='center', blur=0, alpha=255):
    surf, pad = _text_surface(str(s), max(6, round(size * S)), tuple(color[:3]), round(blur * S))
    w, h = surf.get_width() - pad * 2, surf.get_height() - pad * 2
    X, Y = x * S, y * S
    x0 = X - w / 2 if align == 'center' else X - w if align == 'right' else X
    if alpha < 255:
        surf = surf.copy()
        surf.set_alpha(alpha)
    dst.blit(surf, (round(x0 - pad), round(Y - h / 2 - pad)))


def glow(dst, x, y, color, r, strength=0.55):
    R = max(2, int(r * S))
    key = (tuple(color[:3]), R, strength)
    g = _glow_cache.get(key)
    if g is None:
        g = pygame.Surface((R * 2, R * 2), pygame.SRCALPHA)
        c = color[:3]
        for i in range(R, 0, -1):
            a = strength * (1 - i / R) ** 2
            pygame.draw.circle(g, (int(c[0] * a), int(c[1] * a), int(c[2] * a)), (R, R), i)
        _glow_cache[key] = g
    dst.blit(g, (x * S - R, y * S - R), special_flags=pygame.BLEND_RGB_ADD)


def rot(pts, a, cx, cy):
    ca, sa = math.cos(a), math.sin(a)
    return [(cx + px * ca - py * sa, cy + px * sa + py * ca) for px, py in pts]


def _alpha_draw(dst, alpha, pts, fn, pad=6):
    """pts are already in canvas pixels."""
    xs = [q[0] for q in pts]
    ys = [q[1] for q in pts]
    x0, y0 = int(min(xs)) - pad, int(min(ys)) - pad
    w, h = int(max(xs)) - x0 + pad * 2, int(max(ys)) - y0 + pad * 2
    if w <= 0 or h <= 0:
        return
    tmp = pygame.Surface((w, h), pygame.SRCALPHA)
    fn(tmp, [(px - x0, py - y0) for px, py in pts])
    tmp.set_alpha(alpha)
    dst.blit(tmp, (x0, y0))


def poly(dst, color, pts, width=0, alpha=255):
    P = _pts(pts)
    if alpha >= 255:
        pygame.draw.polygon(dst, color, P, _w(width))
    elif alpha > 0:
        _alpha_draw(dst, alpha, P, lambda s, q: pygame.draw.polygon(s, color[:3], q, _w(width)))


def circle(dst, color, x, y, r, width=0, alpha=255):
    R = max(1, round(r * S))
    if alpha >= 255:
        pygame.draw.circle(dst, color, (round(x * S), round(y * S)), R, _w(width))
    elif alpha > 0:
        size = R * 2 + 8
        tmp = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.circle(tmp, color[:3], (size // 2, size // 2), R, _w(width))
        tmp.set_alpha(alpha)
        dst.blit(tmp, (round(x * S) - size // 2, round(y * S) - size // 2))


def lines(dst, color, pts, width=1, closed=False, alpha=255):
    P = _pts(pts)
    if alpha >= 255:
        pygame.draw.lines(dst, color, closed, P, _w(width))
    elif alpha > 0:
        _alpha_draw(dst, alpha, P, lambda s, q: pygame.draw.lines(s, color[:3], closed, q, _w(width)))


def line(dst, color, p1, p2, width=1, alpha=255):
    if alpha >= 255:
        pygame.draw.line(dst, color, (p1[0] * S, p1[1] * S), (p2[0] * S, p2[1] * S), _w(width))
    else:
        lines(dst, color, [p1, p2], width, False, alpha)


def rect(dst, color, r, width=0, border_radius=0):
    x, y, w, h = r
    pygame.draw.rect(dst, color, (round(x * S), round(y * S), max(1, round(w * S)), max(1, round(h * S))),
                     _w(width), border_radius=round(border_radius * S))


def arc(dst, color, x, y, r, a0, a1, width=2):
    """Clockwise arc (screen coordinates) from angle a0 to a1, in radians."""
    steps = max(2, int(abs(a1 - a0) * r * S / 3))
    pts = [(x + math.cos(a0 + (a1 - a0) * i / steps) * r, y + math.sin(a0 + (a1 - a0) * i / steps) * r)
           for i in range(steps + 1)]
    lines(dst, color, pts, width)


def fill_add(dst, color, r):
    x, y, w, h = r
    dst.fill(color, (x * S, y * S, max(1, w * S), max(1, h * S)), special_flags=pygame.BLEND_RGB_ADD)


def ngon(n, r, a0=0.0):
    return [(math.cos(a0 + i * TAU / n) * r, math.sin(a0 + i * TAU / n) * r) for i in range(n)]


def build_board(pal):
    surf = opaque((W * S, H * S))
    surf.fill(pal['bg_c'])
    layer = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
    tr = pal['trace']
    cl = pal['chip_line']
    # pygame *replaces* pixels when drawing on a transparent layer instead of blending,
    # so the dot texture, the wide traces and the chips each go on their own layer.
    for y in range(0, H, 6):
        for x in range(0, W, 6):
            rect(layer, (*cl, 26), (x, y, 1, 1))
    surf.blit(layer, (0, 0))
    layer.fill((0, 0, 0, 0))
    top, bot, left, right = sy(0), sy(NY - 1), sx(0), sx(NX - 1)
    for i in range(NX):
        line(layer, (*tr, 13), (sx(i), top), (sx(i), bot), LW)
    for j in range(NY):
        line(layer, (*tr, 13), (left, sy(j)), (right, sy(j)), LW)
    surf.blit(layer, (0, 0))
    layer.fill((0, 0, 0, 0))
    for i in range(NX):
        line(layer, (*tr, 56), (sx(i), top), (sx(i), bot), 1)
    for j in range(NY):
        line(layer, (*tr, 56), (left, sy(j)), (right, sy(j)), 1)
    for i in range(NX):
        for j in range(NY):
            circle(layer, (*tr, 46), sx(i), sy(j), 3)
    labels = ['U1', 'U7', 'IC3', 'R12', 'Q4', 'C9', 'X2', 'U13', 'MCU', 'RAM', 'IO', 'D5', 'L3', 'K8']
    rng = random.Random(1337)
    pad = LW // 2 + 4
    ct, cb = hexc(pal['chip_top']), hexc(pal['chip_bot'])
    small = font(max(6, round(8 * S)))
    for i in range(NX - 1):
        for j in range(NY - 1):
            x0, y0 = sx(i) + pad, sy(j) + pad
            w = h = CELL - pad * 2
            for k in range(4):
                t = (k + 0.5) / 4
                rect(layer, (170, 190, 210, 64), (x0 + t * w - 1.5, y0 - 3, 3, 3))
                rect(layer, (170, 190, 210, 64), (x0 + t * w - 1.5, y0 + h, 3, 3))
            rows = round(h * S)
            for row in range(rows):
                f = row / max(1, rows - 1)
                c = tuple(int(ct[q] + (cb[q] - ct[q]) * f) for q in range(3))
                yy = y0 * S + row
                pygame.draw.line(layer, (*c, 255), (x0 * S + S, yy), ((x0 + w) * S - S, yy))
            rect(layer, (*cl, 115), (x0, y0, w, h), 1, border_radius=3)
            circle(layer, (*cl, 90), x0 + 5, y0 + 5, 1.6)
            if rng.random() < 0.55:
                lab = small.render(labels[int(rng.random() * len(labels))], True, pal['label'])
                lab.set_alpha(72)
                layer.blit(lab, ((x0 + w / 2) * S - lab.get_width() / 2, (y0 + h / 2) * S - lab.get_height() / 2))
            else:
                lines(layer, (*tr, 26), [(x0 + 6, y0 + h - 7), (x0 + w / 2, y0 + h - 7), (x0 + w / 2, y0 + 8), (x0 + w - 6, y0 + 8)])
    rect(layer, (*tr, 64), (left - LW, top - LW, right - left + LW * 2, bot - top + LW * 2), 2, border_radius=8)
    surf.blit(layer, (0, 0))
    return surf


# ============================================================
#  Gamepad (SDL GameController layout: Xbox / PlayStation / most USB pads)
# ============================================================
PAD_DEAD = 0.5
NAV_CODE = {'up': 'ArrowUp', 'down': 'ArrowDown', 'left': 'ArrowLeft', 'right': 'ArrowRight'}


def stick_dir(x, y):
    if max(abs(x), abs(y)) < PAD_DEAD:
        return None
    return ('right' if x > 0 else 'left') if abs(x) > abs(y) else ('down' if y > 0 else 'up')


# Devices that SDL may expose as joysticks but that are not game controllers.
NOT_A_PAD = ('accelerometer', 'motion', 'gyro', 'sensor', 'touchpad', 'keyboard', 'mouse', 'pen', 'tablet', 'consumer control', 'system control')


class Pads:
    def __init__(self, enabled=True):
        self.enabled = enabled
        self.devices = []
        if enabled and sdl_controller:
            try:
                sdl_controller.init()
            except Exception:
                pass
        self.rescan()

    def rescan(self):
        self.devices = []
        if not self.enabled:
            return
        for i in range(pygame.joystick.get_count()):
            try:
                if sdl_controller and sdl_controller.is_controller(i):
                    c = sdl_controller.Controller(i)
                    name = c.name if hasattr(c, 'name') else 'controller'
                    self.devices.append(Obj(kind='ctl', dev=c, name=name, rest=None))
                    print(f'Circuit Siege: using game controller "{name}"')
                    continue
                j = pygame.joystick.Joystick(i)
                j.init()
                name = j.get_name()
                if any(w in name.lower() for w in NOT_A_PAD) or j.get_numbuttons() < 4:
                    print(f'Circuit Siege: ignoring input device "{name}" (not a gamepad)')
                    continue
                self.devices.append(Obj(kind='joy', dev=j, name=name, rest=None))
                print(f'Circuit Siege: using joystick "{name}" with an Xbox-style layout')
            except Exception:
                pass

    def state(self):
        """Returns (buttons dict, (lx, ly), (rx, ry)) for the first device, or None."""
        if not self.devices:
            return None
        p = self.devices[0]
        d = p.dev
        try:
            if p.kind == 'ctl':
                b = d.get_button
                ax = lambda a: d.get_axis(a) / 32767.0
                now = dict(
                    a=b(pygame.CONTROLLER_BUTTON_A), b=b(pygame.CONTROLLER_BUTTON_B),
                    x=b(pygame.CONTROLLER_BUTTON_X), y=b(pygame.CONTROLLER_BUTTON_Y),
                    lb=b(pygame.CONTROLLER_BUTTON_LEFTSHOULDER), rb=b(pygame.CONTROLLER_BUTTON_RIGHTSHOULDER),
                    lt=ax(pygame.CONTROLLER_AXIS_TRIGGERLEFT) > 0.5, rt=ax(pygame.CONTROLLER_AXIS_TRIGGERRIGHT) > 0.5,
                    back=b(pygame.CONTROLLER_BUTTON_BACK), start=b(pygame.CONTROLLER_BUTTON_START),
                    up=b(pygame.CONTROLLER_BUTTON_DPAD_UP), down=b(pygame.CONTROLLER_BUTTON_DPAD_DOWN),
                    left=b(pygame.CONTROLLER_BUTTON_DPAD_LEFT), right=b(pygame.CONTROLLER_BUTTON_DPAD_RIGHT))
                return ({k: bool(v) for k, v in now.items()},
                        (ax(pygame.CONTROLLER_AXIS_LEFTX), ax(pygame.CONTROLLER_AXIS_LEFTY)),
                        (ax(pygame.CONTROLLER_AXIS_RIGHTX), ax(pygame.CONTROLLER_AXIS_RIGHTY)))
            # Generic joystick: Xbox-like guess. Axes are measured against their resting
            # position, and any axis that rests near an end (triggers, sensors) is ignored,
            # so an odd device can't hold a stick "pushed" forever.
            na = d.get_numaxes()
            raw = [d.get_axis(i) for i in range(na)]
            if p.rest is None:
                p.rest = raw
            def ax(i):
                if i >= na or abs(p.rest[i]) > 0.5:
                    return 0.0
                return raw[i] - p.rest[i]
            nb = d.get_numbuttons()
            b = lambda i: bool(d.get_button(i)) if i < nb else False
            hx, hy = d.get_hat(0) if d.get_numhats() else (0, 0)
            trig = lambda i: i < na and abs(p.rest[i]) > 0.5 and raw[i] - p.rest[i] > 1.0
            now = dict(a=b(0), b=b(1), x=b(2), y=b(3), lb=b(4), rb=b(5), back=b(6), start=b(7),
                       lt=trig(2), rt=trig(5), up=hy > 0, down=hy < 0, left=hx < 0, right=hx > 0)
            return now, (ax(0), ax(1)), (ax(3), ax(4))
        except Exception:
            return None


# ============================================================
#  The game
# ============================================================
class Game:
    def __init__(self, canvas, audio, use_pads=True):
        self.cv = canvas
        self.audio = audio
        self.cfg = load_config()
        self.audio.muted = not self.cfg['sound']
        self.hi = int(self.cfg.get('hi', 0) or 0)
        self.boards = [build_board(p) for p in PALETTES]
        self.pads = Pads(enabled=use_pads)
        self.pad = Obj(connected=bool(self.pads.devices), last_used=False, move=None, fire=None,
                       fire_btn=False, strafe=False, prev=None, stuck=set(), nav_dir=None, nav_t=0.0)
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
        self.score, self.lives, self.next_life = 0, 3, 10000
        self.demo, self.demo_t, self.title_idle = False, 0.0, 0.0
        self.ai = Obj(move=None, fire=None)
        self.rebuild_bindings()
        self.reset_world()
        self.wave = 1
        self.cycle = 1
        self.board_fade = None
        self.reset_player()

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
        self.core = Obj(ready=True, cd=0.0)
        self.items, self.item_timer, self.fx, self.rings = [], 8.0, {}, []
        self.banner = None
        self.wave_info = None
        self.death_timer = 0.0

    def reset_player(self):
        self.player = Obj(gx=float(CX), gy=float(CY), dir=None, face='up', speed=4.2, ammo=MAX_AMMO, inv=2.5, fire_cd=0.0)

    def fx_on(self, k):
        return self.fx.get(k, 0) > 0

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

    def new_game(self):
        self.score, self.lives, self.next_life = 0, 3, 10000
        self.cycle, self.board_fade = 1, None
        self.reset_world()
        self.reset_player()
        self.start_wave(1)
        self.state, self.paused = 'play', False
        self.clear_input()

    def continue_game(self):
        w = self.wave
        self.score, self.lives, self.next_life = 0, 3, 10000
        self.board_fade = None
        self.reset_world()
        self.reset_player()
        self.start_wave(w)
        self.banner.sub = f'CONTINUE · CYCLE {self.cycle}'
        self.state, self.paused = 'play', False
        self.clear_input()

    # ---------------- demo / attract mode ----------------
    # After DEMO_IDLE seconds untouched on the title screen, the game plays itself for up to
    # DEMO_LENGTH seconds (or until the pilot runs out of drones), then returns to the title.
    # Any key, gamepad press, stick movement or click returns to the title immediately.
    # Demo games never touch the high score or settings, and sound effects are muted.
    def start_demo(self):
        self.new_game()
        self.demo = self.audio.demo = True
        self.demo_t = DEMO_LENGTH
        self.start_wave(random.randint(2, 5))      # several intruder types on show
        self.ai.move = self.ai.fire = None

    def end_demo(self):
        self.demo = self.audio.demo = False
        self.to_title()
        self.score, self.wave, self.lives = 0, 1, 3  # don't leave the demo's numbers in the HUD
        self.title_idle = 0.0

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

    def demo_score_node(self, gx, gy):
        """How attractive a junction is for the pilot: danger is bad, firing lines and bonuses good."""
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
        for it in self.items:
            d = math.hypot(it.gx - gx, it.gy - gy)
            if ITEMS[it.kind]['good']:
                s += 4 / (1 + d)
            elif d < 0.5:
                s -= 8
        if self.player.ammo < 10 and self.core.ready and not self.fx_on('lockout'):
            s += 8 / (1 + math.hypot(CX - gx, CY - gy))
        return s - 0.15 * (abs(gx - CX) + abs(gy - CY)) + random.random() * 0.6

    def demo_pilot(self):
        p, ai = self.player, self.ai
        best, bd = None, 1e9

        def consider(q, d):
            nonlocal best, bd
            dd = dist(p, q)
            if d and dd < bd:
                best, bd = d, dd
        for e in self.enemies:
            if e.warp <= 0 and not e.phased:
                consider(e, self.lane_to(p, e))
        for b in self.bullets:
            if b.owner == 'e':
                d = self.lane_to(p, b)
                if d and b.dx == -DIRS[d][0] and b.dy == -DIRS[d][1]:
                    consider(b, d)
        for it in self.items:
            if not ITEMS[it.kind]['good']:
                consider(it, self.lane_to(p, it))
        ai.fire = best
        if at_node(p) or not p.dir:
            gx, gy = round(p.gx), round(p.gy)
            pick, bs = None, self.demo_score_node(gx, gy) + 0.3
            for d in DIR_LIST:
                if not can_go(Obj(gx=float(gx), gy=float(gy)), d):
                    continue
                sc = self.demo_score_node(gx + DIRS[d][0], gy + DIRS[d][1]) - (0.4 if d == OPP.get(p.dir) else 0)
                if sc > bs:
                    pick, bs = d, sc
            ai.move = pick
        else:
            dx, dy = DIRS[p.dir]
            bolt = any(b.owner == 'e' and self.lane_to(p, b) == p.dir and b.dx == -dx and b.dy == -dy and dist(p, b) < 2.2
                       for b in self.bullets)
            foe = any(e.warp <= 0 and not e.phased and self.lane_to(p, e) == p.dir and dist(p, e) < 1.3 for e in self.enemies)
            ai.move = OPP[p.dir] if bolt or foe else p.dir

    def to_title(self):
        self.state, self.paused, self.menu = 'title', False, None
        self.cycle, self.board_fade = 1, None
        self.reset_world()
        self.reset_player()
        self.clear_input()

    def start_wave(self, n):
        self.wave = n
        c = self.cycle_for_wave(n)
        if c != self.cycle:
            self.set_cycle(c)
            self.audio.play('mutate')
            self.toast = Obj(text=f'SYSTEM CYCLE {c}: {pal_for(c)["name"]} · INTRUDERS TAKE {c} HITS', until=self.time + 3.5)
        self.wave_info = Obj(total=8 + 2 * ((n - 1) % len(TIERS)) + 2 * (c - 1), spawned=0, timer=2.0,
                             max_alive=min(3 + n // 2, 8), queue=[], clear_t=0.0)
        cap = self.max_tier()
        if n == 1:
            sub = 'DEFEND THE BOARD'
        elif cap == 1:
            sub = f'CYCLE {c} · INTRUDERS TAKE {c} HITS'
        else:
            sub = ('NEW THREAT: ' if c == 1 else 'MAX THREAT: ') + ETYPES[TIERS[cap - 1]]['name']
        self.banner = Obj(text=f'WAVE {n}', sub=sub, t=2.2)
        self.bullets = [b for b in self.bullets if b.owner == 'p']

    def add_score(self, n, x=None, y=None, color=WHITE):
        self.score += n
        if x is not None:
            self.floaters.append(Obj(x=x, y=y, text=str(n), t=1.0, color=color))
        if self.score >= self.next_life:
            self.next_life += 10000
            self.lives += 1
            self.audio.play('life')
            self.floaters.append(Obj(x=sx(self.player.gx), y=sy(self.player.gy) - 20, text='1UP', t=1.5, color=hexc('#7fffb0')))
        if self.score > self.hi and not self.demo:
            self.hi = self.score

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
        p = self.player
        nodes = []
        for i in range(NX):
            for j in range(NY):
                if i not in (0, NX - 1) and j not in (0, NY - 1):
                    continue
                if abs(i - p.gx) + abs(j - p.gy) < 5:
                    continue
                if any(math.hypot(e.gx - i, e.gy - j) < 1 for e in self.enemies):
                    continue
                nodes.append((i, j))
        if not nodes:
            return False
        gx, gy = random.choice(nodes)
        e = Obj(gx=float(gx), gy=float(gy), dir=None, base_speed=min(1.6 + self.wave * 0.15, 3.6),
                base_chase=min(0.3 + self.wave * 0.05, 0.75), warp=0.9, fire_cd=rand(1, 2.5),
                seed=random.random() * 100)
        tier, cyc = spec if spec else (self.fresh_tier(), self.cycle)
        self.set_tier(e, tier, cyc)
        self.enemies.append(e)
        self.audio.play('warp')
        return True

    def choose_enemy_dir(self, e):
        opts = [d for d in DIR_LIST if can_go(e, d)]
        o2 = [d for d in opts if d != OPP.get(e.dir)] or opts
        if not o2:
            return None
        if random.random() < e.chase:
            dx, dy = self.player.gx - e.gx, self.player.gy - e.gy
            h = 'right' if dx > 0.1 else 'left' if dx < -0.1 else None
            v = 'down' if dy > 0.1 else 'up' if dy < -0.1 else None
            prefs = [h, v] if abs(dx) >= abs(dy) else [v, h]
            for d in prefs:
                if d and d in o2:
                    return d
        return random.choice(o2)

    def hit_enemy(self, e):
        T = ETYPES[e.type]
        x, y = sx(e.gx), sy(e.gy)
        col = ecolor(e)
        if e.hp > 1:
            e.hp -= 1
            e.morph = 0.25
            self.burst(x, y, WHITE, 8, 140, 0.3)
            self.burst(x, y, col, 6, 120, 0.4)
            self.add_score(HIT_PTS)
            self.audio.play('clank')
            return
        self.add_score(T['pts'] * (e.cycle or 1), x, y - 10, col)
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
                                speed=min((5 + self.wave * 0.35) * mul, 11), owner='e', fast=mul > 1,
                                color=pal_for(e.cycle)['bolt_c'], dead=False))
        if not quiet:
            self.audio.play('eshoot')

    # ---------------- pickups ----------------
    def spawn_item(self):
        keys = list(ITEMS)
        r = random.random() * sum(ITEMS[k]['weight'] for k in keys)
        kind = keys[0]
        for k in keys:
            r -= ITEMS[k]['weight']
            if r <= 0:
                kind = k
                break
        for _ in range(30):
            gx, gy = int(rand(0, NX)), int(rand(0, NY))
            if (gx == CX and gy == CY) or math.hypot(gx - self.player.gx, gy - self.player.gy) < 3:
                continue
            if any(it.gx == gx and it.gy == gy for it in self.items):
                continue
            self.items.append(Obj(kind=kind, gx=gx, gy=gy, t=float(ITEM_LIFE)))
            return

    def apply_item(self, it):
        I = ITEMS[it.kind]
        x, y = sx(it.gx), sy(it.gy)
        self.burst(x, y, I['c'], 22, 150)
        self.floaters.append(Obj(x=x, y=y - 16, text=I['name'], t=1.3, color=I['c']))
        if I['dur']:
            self.fx[it.kind] = float(I['dur'])
        k = it.kind
        if k == 'data':
            self.add_score(250 + self.wave * 50, x, y - 30, I['c'])
        elif k == 'emp':
            self.rings.append(Obj(x=sx(self.player.gx), y=sy(self.player.gy), r=0.0, t=0.6, color=I['c']))
            self.bullets = [b for b in self.bullets if b.owner == 'p']
            for e in list(self.enemies):
                if e in self.enemies and e.warp <= 0:
                    self.hit_enemy(e)
            self.audio.play('emp')
            self.shake = max(self.shake, 8)
        elif k == 'life':
            self.lives += 1
            self.audio.play('life')
        elif k == 'drain':
            self.player.ammo //= 2
        elif k == 'lockout':
            self.core.ready = False
            self.core.cd = max(self.core.cd, 0.01)
        if k not in ('emp', 'life'):
            self.audio.play('power' if I['good'] else 'malus')

    # ---------------- player ----------------
    def _pending_cross_shot(self):
        """Omni fire direction that can't be fired from the current spot (mid-lane, across it)."""
        if self.demo or self.cfg['fireMode'] != 'omni':
            return None
        tap = self.fire_tap if self.fire_tap_t > 0 and self.fire_tap != 'face' else None
        d = (self.fire_dirs[-1] if self.fire_dirs else None) or self.pad.fire or tap
        return d if d and not can_fire(self.player, d) else None

    def _shot_ready(self):
        p = self.player
        rapid = self.fx_on('rapid')
        mine = sum(1 for b in self.bullets if b.owner == 'p')
        return p.fire_cd <= 0.05 and (p.ammo > 0 or rapid) and mine < (6 if rapid else MAX_PLAYER_SHOTS)

    def update_player(self, dt):
        p = self.player
        p.fire_cd -= dt
        p.inv -= dt
        want = self.ai.move if self.demo else (self.held[-1] if self.held else None) or self.pad.move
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
            pend = self._pending_cross_shot()

            def choose(e):                     # called only at junctions, where any shot can fire
                if pend and self._shot_ready():
                    return None
                return want if can_go(e, want) else None
            step_move(p, p.speed * (0.5 if self.fx_on('slug') else 1) * dt, choose)
            if self.cfg['fireMode'] == 'facing':
                lock = self.shift_held or self.pad.strafe
            else:
                lock = bool(self.fire_dirs) or bool(self.pad.fire) or (self.demo and bool(self.ai.fire))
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
        self.fire_tap_t -= dt
        tap = self.fire_tap if self.fire_tap_t > 0 else None
        fdir = None
        if self.demo:
            fdir = self.ai.fire
        elif self.cfg['fireMode'] == 'omni':
            fdir = (self.fire_dirs[-1] if self.fire_dirs else None) or self.pad.fire or (tap if tap != 'face' else None)
        elif self.fire_held or self.pad.fire_btn or tap == 'face':
            fdir = p.face
        if DEBUG_INPUT:
            mine_ = sum(1 for b in self.bullets if b.owner == 'p')
            if not fdir:
                why = None
            elif p.fire_cd > 0:
                why = None                         # normal cooldown between shots, not interesting
            elif p.ammo <= 0 and not self.fx_on('rapid'):
                why = f'fire {fdir}: BLOCKED, no charge'
            elif mine_ >= (6 if self.fx_on('rapid') else MAX_PLAYER_SHOTS):
                why = f'fire {fdir}: BLOCKED, {mine_} shots already on screen'
            elif not can_fire(p, fdir):
                why = f'fire {fdir}: WAITING, drone is between junctions at ({p.gx:.2f},{p.gy:.2f}); a cross-lane shot fires at the next junction'
            else:
                why = f'fire {fdir}: FIRED from ({p.gx:.2f},{p.gy:.2f})  [keys={self.fire_dirs} pad={self.pad.fire}]'
            if why and why != getattr(self, '_dbg_fire', None):
                dbg(why)
            self._dbg_fire = why
        if fdir and p.fire_cd <= 0:
            mine = sum(1 for b in self.bullets if b.owner == 'p')
            rapid = self.fx_on('rapid')
            if p.ammo <= 0 and not rapid:
                self.audio.play('empty')
                p.fire_cd = 0.4
                self.floaters.append(Obj(x=sx(p.gx), y=sy(p.gy) - 18, text='NO CHARGE', t=0.6, color=hexc('#ff6b6b')))
            elif mine < (6 if rapid else MAX_PLAYER_SHOTS) and can_fire(p, fdir):
                dx, dy = DIRS[fdir]
                self.bullets.append(Obj(gx=p.gx + dx * 0.25, gy=p.gy + dy * 0.25, dx=dx, dy=dy, speed=14, owner='p', dead=False))
                if not rapid:
                    p.ammo -= 1
                p.fire_cd = 0.085 if rapid else 0.17
                p.face = fdir
                self.fire_tap = None                   # the tap has been used
                self.audio.play('shoot')

        if self.core.ready and not self.fx_on('lockout') and math.hypot(p.gx - CX, p.gy - CY) < 0.35 and p.ammo < MAX_AMMO:
            p.ammo = MAX_AMMO
            self.core.ready, self.core.cd = False, CORE_CD
            self.audio.play('recharge')
            self.burst(sx(CX), sy(CY), CYAN, 26, 140)
            self.floaters.append(Obj(x=sx(CX), y=sy(CY) - 22, text='RECHARGED', t=1.2, color=CYAN))

        for it in list(self.items):
            if math.hypot(p.gx - it.gx, p.gy - it.gy) < 0.45:
                self.items.remove(it)
                self.apply_item(it)

    def kill_player(self):
        if self.player.inv > 0 or self.state != 'play':
            return
        x, y = sx(self.player.gx), sy(self.player.gy)
        self.burst(x, y, CYAN, 50, 260, 1.1)
        self.burst(x, y, WHITE, 20, 160, 0.6)
        self.audio.play('die')
        self.shake = 12
        self.lives -= 1
        self.fx = {}
        self.state = 'dying'
        self.death_timer = 2.2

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
                if self.lives > 0:
                    self.reset_player()
                    self.enemies = [e for e in self.enemies if math.hypot(e.gx - CX, e.gy - CY) >= 3]
                    self.state = 'play'
                elif self.demo:
                    self.end_demo()
                else:
                    self.state = 'gameover'
                    self.go_idx, self.go_ready_at = 0, self.time + 1.2
                    self.clear_input()
                    self.audio.play('over')
                    self.save()
            return
        if self.state != 'play':
            return

        if self.banner:
            self.banner.t -= dt
            if self.banner.t <= 0:
                self.banner = None

        self.update_player(dt)

        for k in list(self.fx):
            self.fx[k] -= dt
            if self.fx[k] <= 0:
                del self.fx[k]
        frozen, frenzy = self.fx_on('freeze'), self.fx_on('frenzy')

        if not self.core.ready:
            self.core.cd -= dt
            if self.core.cd <= 0:
                self.core.ready = True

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

        p = self.player
        for e in self.enemies:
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
            T = ETYPES[e.type]
            if T['fire'] and not e.phased:
                e.fire_cd -= dt * (1.7 if frenzy else 1)
                if e.fire_cd <= 0:
                    base = max(0.9, 2.4 - self.wave * 0.12) * T['fire_mul']
                    e.fire_cd = base * rand(0.8, 1.3)
                    d = None
                    if is_int(e.gy) and is_int(p.gy) and round(e.gy) == round(p.gy) and abs(p.gx - e.gx) > 0.5:
                        d = 'right' if p.gx > e.gx else 'left'
                    elif is_int(e.gx) and is_int(p.gx) and round(e.gx) == round(p.gx) and abs(p.gy - e.gy) > 0.5:
                        d = 'down' if p.gy > e.gy else 'up'
                    elif e.dir and random.random() < (0.4 if e.type == 'daemon' else 0.2):
                        d = e.dir
                    if d:
                        self.enemy_fire(e, d, T.get('bolt_mul', 1.0))
                        if e.type == 'sentinel':
                            self.enemy_fire(e, OPP[d], 1.0, True)

        for b in self.bullets:
            if frozen and b.owner == 'e':
                continue
            b.gx += b.dx * b.speed * dt
            b.gy += b.dy * b.speed * dt
            if b.gx < -0.7 or b.gx > NX - 0.3 or b.gy < -0.7 or b.gy > NY - 0.3:
                b.dead = True

        for b in self.bullets:
            if b.dead or b.owner != 'p':
                continue
            for e in reversed(self.enemies):
                if e.warp > 0 or e.phased:
                    continue
                if dist(b, e) < (0.5 if e.type == 'daemon' else 0.42):
                    b.dead = True
                    self.hit_enemy(e)
                    break
            if b.dead:
                continue
            for it in list(self.items):
                if not ITEMS[it.kind]['good'] and math.hypot(b.gx - it.gx, b.gy - it.gy) < 0.4:
                    b.dead = True
                    self.items.remove(it)
                    self.add_score(25, sx(it.gx), sy(it.gy) - 12, hexc('#ff8080'))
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
                    self.add_score(25)
                    self.burst(sx(b.gx), sy(b.gy), WHITE, 8, 100, 0.3)
                    self.audio.play('cancel')
                    break

        if self.fx_on('shield'):
            for b in self.bullets:
                if not b.dead and b.owner == 'e' and dist(b, p) < 0.55:
                    b.dead = True
                    self.audio.play('absorb')
                    self.burst(sx(b.gx), sy(b.gy), ITEMS['shield']['c'], 6, 90, 0.3)
        elif p.inv <= 0:
            for b in self.bullets:
                if not b.dead and b.owner == 'e' and dist(b, p) < 0.32:
                    b.dead = True
                    self.kill_player()
                    break
            for e in self.enemies:
                if e.warp <= 0 and not e.phased and dist(e, p) < 0.55:
                    self.kill_player()
                    break
        self.bullets = [b for b in self.bullets if not b.dead]

        if self.state == 'play' and wi.spawned >= wi.total and not self.enemies:
            if wi.clear_t == 0:
                wi.clear_t = 2.0
                bonus = p.ammo * 10 + self.wave * 200
                self.add_score(bonus)
                self.banner = Obj(text='BOARD SECURED', sub=f'BONUS {bonus}', t=2.0)
                self.bullets = []
                self.audio.play('clear')
            else:
                wi.clear_t -= dt
                if wi.clear_t <= 0:
                    self.start_wave(self.wave + 1)

    # ---------------- keyboard / virtual key handling ----------------
    def open_menu(self, m):
        self.menu, self.opt_idx, self.help_page = m, 0, 0
        if self.state in ('play', 'dying'):
            self.paused = True

    OPTIONS = ['FIRE MODE', 'CONTROLS', 'MUSIC', 'SOUND FX', 'QUIT GAME', 'BACK']

    def option_value(self, i):
        c = self.cfg
        return [
            f'< OMNI: {self.group_name(FIRE_IDS)} >' if c['fireMode'] == 'omni' else f'< FACING: {self.act_name("fire")} >',
            'CONFIGURE >',
            f'< {MUSIC_NAMES[c["music"]]} >',
            '< ON >' if c['sound'] else '< OFF >',
            'ENTER >',
            '',
        ][i]

    def option_desc(self, i):
        c = self.cfg
        return [
            'Fire up/left/down/right with their own keys, independent of movement.' if c['fireMode'] == 'omni'
            else f'{self.act_name("fire")} shoots the way you face. Hold {self.act_name("strafe")} to strafe.',
            'Assign keys for movement and firing directions.',
            'Background music volume. N toggles music in-game.',
            'Synthesized sound effects. M toggles this in-game.',
            'Close Circuit Siege (settings and high score are saved).',
            '',
        ][i]

    def option_toggle(self, i, d):
        c = self.cfg
        if i == 0:
            c['fireMode'] = 'facing' if c['fireMode'] == 'omni' else 'omni'
        elif i == 1:
            if d >= 0:
                self.menu, self.key_row, self.key_col, self.capturing, self.key_msg = 'keys', 0, 0, False, None
        elif i == 2:
            n = len(MUSIC_LEVELS)
            c['music'] = (c['music'] + 1) % n if d == 0 else max(0, min(n - 1, c['music'] + d))
        elif i == 3:
            c['sound'] = not c['sound']
        elif i == 4:
            if d == 0:
                self.quit = True
        elif i == 5:
            self.menu = None

    def keys_menu_key(self, code, name, d):
        rows = len(ACTIONS) + 2
        act = ACTIONS[self.key_row][0] if self.key_row < len(ACTIONS) else None
        keys = self.cfg['keys']
        if self.capturing:
            if code == 'Escape':
                self.capturing = False
                return
            if name in ('backspace', 'delete'):
                keys[act][self.key_col] = None
                self.capturing = False
                self.save()
                return
            if not name:
                return
            if name in RESERVED:
                self.key_msg = Obj(text=f'{key_name(name)} is reserved, pick another key', until=self.time + 2.5, bad=True)
                return
            self.key_msg = None
            for a in keys:
                for i in range(2):
                    if keys[a][i] == name and not (a == act and i == self.key_col):
                        keys[a][i] = None
                        self.key_msg = Obj(text=f'{key_name(name)} was removed from {ACTION_LABEL[a]}', until=self.time + 3, bad=False)
            keys[act][self.key_col] = name
            self.capturing = False
            self.save()
            self.audio.play('cancel')
            return
        if code == 'Escape':
            self.menu = 'options'
            return
        if d == 'up':
            self.key_row = (self.key_row + rows - 1) % rows
        elif d == 'down':
            self.key_row = (self.key_row + 1) % rows
        elif d in ('left', 'right') and act:
            self.key_col = 1 - self.key_col
        elif act and name in ('backspace', 'delete'):
            keys[act][self.key_col] = None
            self.save()
        elif code in ('Enter', 'Space'):
            if act:
                self.capturing, self.key_msg = True, None
            elif self.key_row == len(ACTIONS):
                self.cfg['keys'] = {k: list(v) for k, v in DEFAULT_KEYS.items()}
                self.save()
                self.audio.play('cancel')
                self.key_msg = Obj(text='Controls reset to defaults', until=self.time + 2, bad=False)
            else:
                self.menu = 'options'

    def menu_key(self, code, name, d):
        if self.menu == 'keys':
            self.keys_menu_key(code, name, d)
            return
        if code == 'Escape' or (self.menu == 'help' and code in ('KeyH', 'Enter')) or (self.menu == 'options' and code == 'KeyO'):
            self.menu = None
            return
        if self.menu == 'help':
            if d in ('left', 'right'):
                self.help_page = (self.help_page + (1 if d == 'right' else 2)) % 3
                self.audio.play('cancel')
            return
        n = len(self.OPTIONS)
        if d == 'up':
            self.opt_idx = (self.opt_idx + n - 1) % n
        elif d == 'down':
            self.opt_idx = (self.opt_idx + 1) % n
        elif d in ('left', 'right') or code in ('Enter', 'Space'):
            if self.OPTIONS[self.opt_idx] in ('BACK', 'QUIT GAME') and d in ('left', 'right'):
                return
            self.option_toggle(self.opt_idx, -1 if d == 'left' else 1 if d == 'right' else 0)
            self.save()
            self.audio.play('cancel')

    def game_over_key(self, code, d, repeat):
        if d in ('up', 'down'):
            self.go_idx = (self.go_idx + (1 if d == 'down' else 2)) % 3
            self.audio.play('cancel')
            return True
        if repeat or self.time < self.go_ready_at:
            return code in ('Enter', 'Space', 'Escape')
        if code in ('Enter', 'Space'):
            [self.continue_game, self.new_game, self.to_title][self.go_idx]()
            return True
        if code == 'Escape':
            self.to_title()
            return True
        return False

    ARROWS = {'ArrowUp': 'up', 'ArrowDown': 'down', 'ArrowLeft': 'left', 'ArrowRight': 'right'}

    def handle_key_down(self, code, name=None, repeat=False):
        """code: virtual code ('Enter', 'Escape', 'Space', 'KeyP', 'ArrowUp', ...). name: pygame key name."""
        act = self.bind_map.get(name) if name else None
        d = self.ARROWS.get(code) or MOVE_ACT.get(act)
        if self.menu:
            if not repeat:
                self.menu_key(code, name, d)
            return
        if self.state == 'gameover' and self.game_over_key(code, d, repeat):
            return
        if self.state == 'title' and code == 'Space':
            if not repeat:
                self.new_game()
            return
        if not repeat and self.state == 'title' and code in ('Escape', 'KeyQ'):
            self.quit = True                       # Esc / Q on the title screen quits
            return
        if not repeat and self.paused and code == 'KeyQ':
            self.to_title()                        # Q while paused abandons the game
            return
        if self.state in ('play', 'dying'):
            if act in MOVE_ACT:
                self._push(self.held, MOVE_ACT[act])
            if act in FIRE_ACT:
                self._push(self.fire_dirs, FIRE_ACT[act])
                self.fire_tap, self.fire_tap_t = FIRE_ACT[act], TAP_MEMORY
            if act == 'fire':
                self.fire_held = True
                self.fire_tap, self.fire_tap_t = 'face', TAP_MEMORY
            if act == 'strafe':
                self.shift_held = True
        if repeat:
            return
        if code == 'Enter' and self.state == 'title':
            self.new_game()
        if code == 'KeyH':
            self.open_menu('help')
        if code == 'KeyO':
            self.open_menu('options')
        if code in ('KeyP', 'Escape') and self.state in ('play', 'dying'):
            self.paused = not self.paused
        if code == 'KeyM':
            self.cfg['sound'] = not self.cfg['sound']
            self.save()
        if code == 'KeyN':
            if self.cfg['music'] > 0:
                self.last_music, self.cfg['music'] = self.cfg['music'], 0
            else:
                self.cfg['music'] = self.last_music or 2
            self.save()

    @staticmethod
    def _push(arr, v):
        if v in arr:
            arr.remove(v)
        arr.append(v)

    def handle_key_up(self, name):
        act = self.bind_map.get(name)
        if act in MOVE_ACT and MOVE_ACT[act] in self.held:
            self.held.remove(MOVE_ACT[act])
        if act in FIRE_ACT and FIRE_ACT[act] in self.fire_dirs:
            self.fire_dirs.remove(FIRE_ACT[act])
        if act == 'fire':
            self.fire_held = False
        if act == 'strafe':
            self.shift_held = False

    VCODES = {pygame.K_RETURN: 'Enter', pygame.K_KP_ENTER: 'Enter', pygame.K_ESCAPE: 'Escape', pygame.K_SPACE: 'Space',
              pygame.K_p: 'KeyP', pygame.K_q: 'KeyQ', pygame.K_h: 'KeyH', pygame.K_o: 'KeyO', pygame.K_m: 'KeyM', pygame.K_n: 'KeyN',
              pygame.K_UP: 'ArrowUp', pygame.K_DOWN: 'ArrowDown', pygame.K_LEFT: 'ArrowLeft', pygame.K_RIGHT: 'ArrowRight'}

    def handle_event(self, ev):
        if ev.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN) and self.user_activity():
            return                                  # the input that ends the demo is swallowed
        if ev.type == pygame.KEYDOWN:
            self.pad.last_used = False
            name = pygame.key.name(ev.key)
            code = self.VCODES.get(ev.key, 'Key:' + name)
            dbg(f'key DOWN  key={ev.key} name={name!r} -> action={self.bind_map.get(name)} '
                f'(state={self.state} menu={self.menu} paused={self.paused} mode={self.cfg["fireMode"]})')
            self.handle_key_down(code, name, repeat=False)
            dbg(f'          fire_dirs={self.fire_dirs} held={self.held}')
        elif ev.type == pygame.KEYUP:
            dbg(f'key UP    name={pygame.key.name(ev.key)!r}')
            self.handle_key_up(pygame.key.name(ev.key))
        elif ev.type in (pygame.WINDOWFOCUSGAINED,) and DEBUG_INPUT:
            dbg('window focus gained')
        elif ev.type in (pygame.JOYDEVICEADDED, pygame.JOYDEVICEREMOVED):
            had = bool(self.pads.devices)
            self.pads.rescan()
            self.pad.connected = bool(self.pads.devices)
            self.pad.prev = None              # re-learn the resting state of the new device
            if self.pad.connected and not had:
                self.toast = Obj(text='CONTROLLER CONNECTED', until=self.time + 2.5)
            elif had and not self.pad.connected:
                self.toast = Obj(text='CONTROLLER DISCONNECTED', until=self.time + 2.5)
                if self.state == 'play' and not self.menu:
                    self.paused = True
        elif ev.type == pygame.WINDOWFOCUSLOST:
            dbg('window focus LOST (inputs cleared, game paused)')
            self.clear_input()
            if self.state == 'play' and not self.demo:
                self.paused = True

    def poll_pad(self, dt):
        pd = self.pad
        pd.move = pd.fire = None
        pd.fire_btn = pd.strafe = False
        st = self.pads.state()
        if not st:
            return
        now, (lx, ly), (rx, ry) = st
        lmove, rstick = stick_dir(lx, ly), stick_dir(rx, ry)
        if pd.prev is None:
            # First reading of this device = its resting state. Anything already "held"
            # (a stuck button, a stick resting off-centre) is ignored until it is released.
            pd.stuck = {k for k, v in now.items() if v}
            if lmove:
                pd.stuck.add('_lstick')
            if rstick:
                pd.stuck.add('_rstick')
            pd.prev = dict(now, _move=None, _r=None)
            return
        for k in list(pd.stuck):
            if (k == '_lstick' and not lmove) or (k == '_rstick' and not rstick) or (k in now and not now[k]):
                pd.stuck.discard(k)
        now = {k: v and k not in pd.stuck for k, v in now.items()}
        if '_lstick' in pd.stuck:
            lmove = None
        if '_rstick' in pd.stuck:
            rstick = None
        prev = pd.prev
        pressed = lambda k: now.get(k) and not prev.get(k)
        dpad = 'up' if now['up'] else 'down' if now['down'] else 'left' if now['left'] else 'right' if now['right'] else None
        move = dpad or lmove
        face = 'up' if now['y'] else 'down' if now['a'] else 'left' if now['x'] else 'right' if now['b'] else None
        # Only a *change* counts as using the pad (a new press, or a stick newly pushed).
        # Keyboard input hands control back, so a stuck or noisy device can't fight the keys.
        if any(pressed(k) for k in now) or (move and move != prev.get('_move')) or (rstick and rstick != prev.get('_r')):
            if not pd.last_used:
                dbg(f'gamepad became ACTIVE: move={move} rstick={rstick} buttons={[k for k, v in now.items() if v]}')
            pd.last_used = True
            if self.user_activity():
                pd.prev = dict(now, _move=move, _r=rstick)
                return
        now = dict(now, _move=move, _r=rstick)
        pd.prev = now
        if not pd.last_used:
            return
        in_game = self.state in ('play', 'dying') and not self.paused and not self.menu
        if in_game:
            pd.move = move
            if self.cfg['fireMode'] == 'omni':
                pd.fire = rstick or face
            else:
                pd.fire_btn = now['a'] or now['rb'] or now['rt']
            pd.strafe = now['lb'] or now['lt']
            pd.nav_dir = None
            if pressed('start'):
                self.handle_key_down('KeyP')
            if pressed('back'):
                self.handle_key_down('KeyO')
            return
        if self.menu == 'keys' and self.capturing:
            if pressed('b'):
                self.handle_key_down('Escape')
            return
        if self.menu or self.state == 'gameover':
            if move:
                if move != pd.nav_dir:
                    pd.nav_dir, pd.nav_t = move, 0.4
                    self.handle_key_down(NAV_CODE[move])
                else:
                    pd.nav_t -= dt
                    if pd.nav_t <= 0:
                        pd.nav_t = 0.13
                        self.handle_key_down(NAV_CODE[move])
            else:
                pd.nav_dir = None
        if self.menu:
            if pressed('a'):
                self.handle_key_down('Enter')
            if pressed('b') or pressed('start'):
                self.handle_key_down('Escape')
            return
        if self.state == 'gameover':
            if pressed('a') or pressed('start'):
                self.handle_key_down('Enter')
            if pressed('b'):
                self.handle_key_down('Escape')
        elif self.state == 'title':
            if pressed('a') or pressed('start'):
                self.handle_key_down('Enter')
        elif self.paused:
            if pressed('a') or pressed('start') or pressed('b'):
                self.handle_key_down('KeyP')
        if self.state == 'title' or self.paused:
            if pressed('y'):
                self.handle_key_down('KeyH')
            if pressed('x') or pressed('back'):
                self.handle_key_down('KeyO')

    # ---------------- per-frame ----------------
    def frame(self, dt):
        self.poll_pad(dt)
        if self.state == 'title' and not self.menu:
            self.title_idle += dt
            if self.title_idle >= DEMO_IDLE:
                self.start_demo()
        elif not self.demo:
            self.title_idle = 0.0
        if self.demo and not self.paused:
            self.demo_pilot()
            self.demo_t -= dt
            if self.demo_t <= 0:
                self.end_demo()
        if not self.paused and not self.menu:
            self.update(dt)
        else:
            self.time += dt
        self.update_music()
        self.render()

    def update_music(self):
        level = MUSIC_LEVELS[self.cfg['music']]
        if level <= 0 or self.state == 'gameover':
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

    # ============================================================
    #  Rendering
    # ============================================================
    def render(self):
        cv = self.cv
        world = cv
        ox = oy = 0
        if self.shake > 0:
            ox, oy = rand(-self.shake, self.shake), rand(-self.shake, self.shake)
        cv.blit(self.boards[(self.cycle - 1) % len(PALETTES)], (ox * S, oy * S))
        if self.board_fade:
            src = self.board_fade.src.copy()
            src.set_alpha(int(255 * max(0.0, self.board_fade.t / 1.2)))
            cv.blit(src, (ox * S, oy * S))
        self._ox, self._oy = ox, oy
        if self.state != 'title':
            self.draw_core()
            self.draw_items()
            for e in self.enemies:
                self.draw_enemy(e)
            for b in self.bullets:
                self.draw_bullet(b)
            if self.state == 'play':
                self.draw_player(self.player, sx(self.player.gx) + ox, sy(self.player.gy) + oy)
            self.draw_shield()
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
        self._ox = self._oy = 0
        self.draw_hud()
        if self.state == 'title':
            self.draw_title()
        if self.demo:
            text(cv, 'DEMO', W / 2, OY - 18, 18, MAGENTA, blur=6, alpha=int(255 * (0.65 + math.sin(self.time * 4) * 0.35)))
            if int(self.time * 2) % 2 == 0:
                band = pygame.Surface((round(340 * S), round(30 * S)), pygame.SRCALPHA)
                band.fill((2, 5, 11, 180))
                cv.blit(band, ((W / 2 - 170) * S, (sy(NY - 1) - 50) * S))
                text(cv, 'PRESS ANY BUTTON TO PLAY' if self.pad.last_used else 'PRESS ANY KEY TO PLAY',
                     W / 2, sy(NY - 1) - 35, 16, YELLOW, blur=5)
        if self.banner and self.state == 'play':
            a = min(1.0, self.banner.t * 2)
            band = pygame.Surface((cv.get_width(), round(90 * S)), pygame.SRCALPHA)
            band.fill((2, 5, 11, int(153 * a)))
            cv.blit(band, (0, (H / 2 - 50) * S))
            text(cv, self.banner.text, W / 2, H / 2 - 14, 34, CYAN, blur=10, alpha=int(255 * a))
            text(cv, self.banner.sub, W / 2, H / 2 + 20, 14, MAGENTA, blur=5, alpha=int(255 * a))
        if self.state == 'gameover':
            self.draw_game_over()
        if self.paused:
            self.overlay(0.6)
            text(cv, 'PAUSED', W / 2, H / 2, 40, CYAN, blur=10)
            hint = 'START/A resume  ·  Y how to play  ·  X options' if self.pad.last_used else 'P resume  ·  H help  ·  O options  ·  Q quit to title'
            text(cv, hint, W / 2, H / 2 + 36, 14, DIM)
        if self.menu == 'help':
            self.draw_help()
        elif self.menu == 'options':
            self.draw_options()
        elif self.menu == 'keys':
            self.draw_keys()
        if self.toast and self.time < self.toast.until:
            rect(cv, (2, 6, 14), (W / 2 - 220, 58, 440, 28))
            rect(cv, (60, 160, 170), (W / 2 - 220, 58, 440, 28), 1)
            text(cv, self.toast.text, W / 2, 72, 13, CYAN, blur=4)

    def overlay(self, a):
        o = pygame.Surface(self.cv.get_size(), pygame.SRCALPHA)
        o.fill((2, 5, 11, int(255 * a)))
        self.cv.blit(o, (0, 0))

    # ---- sprites ----
    def draw_player(self, p, x, y, title=False):
        if not title and p.inv > 0 and int(self.time * 12) % 2 == 0:
            return
        cv = self.cv
        a = ANG[p.face]
        glow(cv, x, y, CYAN, 22, 0.35)
        hexp = rot(ngon(6, 11, math.pi / 6), a, x, y)
        poly(cv, CYAN, hexp, 0, 46)
        lines(cv, CYAN, hexp, 2, True)
        poly(cv, (232, 255, 255), rot([(15, 0), (7, -4), (7, 4)], a, x, y))
        circle(cv, WHITE, x, y, 3 + math.sin(self.time * 8) * 0.8)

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
            jx = rand(-3, 3) if random.random() < 0.15 else 0
            jy = rand(-2, 2) if random.random() < 0.15 else 0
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
                ga = int(255 * (0.15 + (0.1 if math.sin(t * 40) > 0 else 0)))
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
        if self.state != 'title' and not self.menu and self.fx_on('freeze'):
            rect(cv, (191, 244, 255), (x - 15.5, y - 15.5, 31, 31), 1)
        elif self.state != 'title' and self.fx_on('frenzy') and int(self.time * 12 + e.seed) % 2:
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
            glow(cv, x, y, CYAN, 12, 0.4)
            line(cv, (216, 255, 255), (x - b.dx * 12, y - b.dy * 12), (x + b.dx * 4, y + b.dy * 4), 3)
        elif b.fast:
            glow(cv, x, y, b.color, 12, 0.45)
            line(cv, b.color, (x, y), (x - b.dx * 14, y - b.dy * 14), 3)
            circle(cv, WHITE, x, y, 3.5)
        else:
            glow(cv, x, y, b.color, 10, 0.4)
            circle(cv, b.color, x, y, 3.5)
            circle(cv, b.color, x - b.dx * 6, y - b.dy * 6, 2.5, 0, 90)

    def draw_core(self):
        cv = self.cv
        x, y = sx(CX) + self._ox, sy(CY) + self._oy
        if self.fx_on('lockout'):
            c = (255, 64, 64)
            rect(cv, c, (x - 10, y - 10, 20, 20), 2)
            line(cv, c, (x - 6, y - 6), (x + 6, y + 6), 2)
            line(cv, c, (x + 6, y - 6), (x - 6, y + 6), 2)
            arc(cv, c, x, y, 15, -math.pi / 2, -math.pi / 2 + self.fx['lockout'] / ITEMS['lockout']['dur'] * TAU)
        elif self.core.ready:
            pulse = 1 + math.sin(self.time * 4) * 0.12
            glow(cv, x, y, CYAN, 26, 0.35)
            lines(cv, CYAN, rot([(-10 * pulse, -10 * pulse), (10 * pulse, -10 * pulse), (10 * pulse, 10 * pulse), (-10 * pulse, 10 * pulse)], self.time * 1.2, x, y), 2, True)
            lines(cv, CYAN, rot([(-7, -7), (7, -7), (7, 7), (-7, 7)], -self.time * 1.2, x, y), 1, True, 128)
            circle(cv, CYAN, x, y, 3.5, 0, 150)
        else:
            k = 1 - self.core.cd / CORE_CD
            rect(cv, (30, 70, 80), (x - 10, y - 10, 20, 20), 2)
            if k > 0.01:
                arc(cv, CYAN, x, y, 14, -math.pi / 2, -math.pi / 2 + k * TAU)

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
        elif kind == 'shield':
            lines(cv, G, P([(0, -7), (6, -4), (5, 3), (0, 7), (-5, 3), (-6, -4)]), lw, True)
        elif kind == 'rapid':
            poly(cv, G, P([(2, -8), (-4, 1), (0, 1), (-2, 8), (4, -1), (0, -1)]))
        elif kind == 'freeze':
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

    def draw_items(self):
        for it in self.items:
            if it.t < 2 and int(self.time * 10) % 2:
                continue
            self.draw_item(it.kind, sx(it.gx) + self._ox, sy(it.gy) + math.sin(self.time * 5 + it.gx) * 2 + self._oy)

    def draw_shield(self):
        if not self.fx_on('shield') or self.state != 'play':
            return
        if self.fx['shield'] < 2 and int(self.time * 10) % 2:
            return
        x, y = sx(self.player.gx) + self._ox, sy(self.player.gy) + self._oy
        C = ITEMS['shield']['c']
        pts = rot(ngon(6, 21), self.time * 1.5, x, y)
        glow(self.cv, x, y, C, 30, 0.25)
        poly(self.cv, C, pts, 0, 31)
        lines(self.cv, C, pts, 2, True)

    # ---- HUD / screens ----
    def draw_hud(self):
        cv = self.cv
        rect(cv, (2, 6, 14), (0, 0, W, 50))
        line(cv, (0, 70, 60), (0, 50), (W, 50))
        lab = hexc('#6fa8c8')
        text(cv, 'SCORE', 16, 14, 11, lab, 'left')
        text(cv, f'{self.score if self.state != "title" else 0:07d}', 16, 32, 18, (232, 255, 255), 'left', blur=4)
        text(cv, 'HIGH', 150, 14, 11, lab, 'left')
        text(cv, f'{self.hi:07d}', 150, 32, 18, YELLOW, 'left', blur=3)
        text(cv, 'WAVE', 284, 14, 11, lab, 'left')
        text(cv, f'{self.wave:02d}', 284, 32, 18, MAGENTA, 'left', blur=3)
        text(cv, 'DRONES', 350, 14, 11, lab, 'left')
        for i in range(min(self.lives if self.state != 'title' else 3, 6)):
            lines(cv, CYAN, rot(ngon(6, 6, math.pi / 6), 0, 358 + i * 18, 32), 1, True)
        ax, aw = 476, W - 476 - 16
        ammo = self.player.ammo
        low = ammo <= 10 and self.state != 'title'
        text(cv, 'CHARGE', ax, 14, 11, hexc('#ff6b6b') if low and int(self.time * 4) % 2 else lab, 'left')
        seg = aw / MAX_AMMO
        for i in range(MAX_AMMO):
            c = (hexc('#ff6b6b') if low else CYAN) if i < ammo else (14, 38, 44)
            rect(cv, c, (ax + i * seg, 26, max(1, seg - 1.5), 12))
        # footer
        wi = self.wave_info
        rem = max(0, wi.total - wi.spawned) + len(self.enemies) if wi else 0
        foot = hexc('#4f7f9c')
        text(cv, f'INTRUDERS: {rem}', 16, H - 14, 11, foot, 'left')
        if self.state != 'title':
            top = ETYPES[TIERS[self.max_tier() - 1]]
            text(cv, f'MAX LV {self.max_tier()} {top["name"]} · CYCLE {self.cycle}', 120, H - 14, 11,
                 pal_for(self.cycle)['enemy_c'][TIERS[self.max_tier() - 1]], 'left')
        active = [k for k in self.fx if k in ITEMS]
        if self.state == 'play' and active:
            x = W - 22
            for k in sorted(active, key=lambda k: ITEMS[k]['good']):
                secs = f'{math.ceil(self.fx[k])}s'
                text(cv, secs, x, H - 14, 11, ITEMS[k]['c'], 'right')
                self.draw_item(k, x - len(secs) * 7 - 10, H - 14, 0.55)
                x -= len(secs) * 7 + 30
        else:
            if self.pad.last_used:
                f = 'R-STICK/YXAB fire' if self.cfg['fireMode'] == 'omni' else 'A/RT fire · LB strafe'
                hint = f'D-PAD move · {f} · START pause · BACK options'
            else:
                f = f'{self.group_name(FIRE_IDS)} fire' if self.cfg['fireMode'] == 'omni' else f'{self.act_name("fire")} fire · {self.act_name("strafe")} strafe'
                hint = f'MOVE {self.group_name(MOVE_IDS)} · {f} · P pause · H help'
            text(cv, hint, W - 16, H - 14, 11, foot, 'right')

    def draw_title(self):
        cv = self.cv
        self.overlay(0.82)
        flick = 100 if random.random() < 0.03 else 255
        text(cv, 'CIRCUIT', W / 2, 96, 48, CYAN, blur=12, alpha=flick)
        text(cv, 'SIEGE', W / 2, 142, 48, MAGENTA, blur=12, alpha=flick)
        text(cv, 'Patrol the traces. Purge the intruders. Guard the core.', W / 2, 180, 13, TEXT)
        ly = 218
        lx = lambda i: W / 2 + (i - 3) * 94
        self.draw_player(Obj(face='right', inv=0), lx(0), ly, title=True)
        text(cv, 'YOU', lx(0), ly + 26, 11, CYAN)
        for i, k in enumerate(TIERS + ['shard']):
            T = ETYPES[k]
            self.draw_enemy_at(k, lx(i + 1), ly, i + 1)
            col = PALETTES[0]['enemy_c'][k]
            text(cv, T['name'], lx(i + 1), ly + 26, 10, col)
            text(cv, (f'LV{T["tier"]} ' if T['tier'] else '') + str(T['pts']), lx(i + 1), ly + 38, 10, col)

        def row(kinds, y, gap, title, tcol):
            text(cv, title, W / 2, y - 24, 11, tcol)
            for i, k in enumerate(kinds):
                x = W / 2 + (i - (len(kinds) - 1) / 2) * gap
                I = ITEMS[k]
                self.draw_item(k, x, y, 0.75)
                text(cv, I['name'], x, y + 19, 10, I['c'])
                text(cv, I['tag'], x, y + 31, 9, DIM)
        row(GOOD_ITEMS, 306, 98, '- BONUSES -', hexc('#7fffb0'))
        row(BAD_ITEMS, 386, 112, '- HAZARDS: avoid them or shoot them -', hexc('#ff6b6b'))
        omni = self.cfg['fireMode'] == 'omni'
        cy = 446
        if self.pad.last_used:
            text(cv, 'MOVE: D-PAD / LEFT STICK   ·   ' + ('FIRE: RIGHT STICK or Y X A B' if omni else 'FIRE: A / RT  ·  STRAFE: LB'), W / 2, cy, 13, TEXT)
            text(cv, 'Y  HOW TO PLAY        X  OPTIONS', W / 2, cy + 26, 14, MAGENTA, blur=4)
        else:
            fire = f'FIRE: {self.group_name(FIRE_IDS)}' if omni else f'FIRE: {self.act_name("fire")}  ·  STRAFE: {self.act_name("strafe")}'
            text(cv, f'MOVE: {self.group_name(MOVE_IDS)}   ·   ' + fire, W / 2, cy, 13, TEXT)
            text(cv, 'H  HOW TO PLAY        O  OPTIONS        ESC  QUIT', W / 2, cy + 26, 14, MAGENTA, blur=4)
        if int(self.time * 2) % 2 == 0:
            text(cv, 'PRESS START' if self.pad.last_used else 'PRESS ENTER', W / 2, cy + 66, 22, YELLOW, blur=8)
        if self.pad.connected:
            text(cv, 'CONTROLLER READY', W / 2, cy + 92, 11, CYAN)

    def draw_game_over(self):
        cv = self.cv
        self.overlay(0.75)
        text(cv, 'SYSTEM COMPROMISED', W / 2, H / 2 - 92, 36, RED, blur=10)
        text(cv, f'FINAL SCORE {self.score}', W / 2, H / 2 - 46, 20, (232, 255, 255), blur=4)
        if self.score >= self.hi and self.score > 0:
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
        what = [f'Replay wave {self.wave} (cycle {self.cycle}) with 3 drones. Score resets to 0.',
                'Start a new game from wave 1.', 'Return to the title screen.'][self.go_idx]
        text(cv, what, W / 2, H / 2 + 140, 13, (232, 255, 255))
        text(cv, 'D-PAD select  ·  A confirm  ·  B title screen' if self.pad.last_used
             else 'UP/DOWN select  ·  ENTER confirm  ·  ESC title screen', W / 2, H / 2 + 168, 13, DIM)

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
            line('Shots only travel along traces. A cross-lane shot fires at the next junction.')
            y[0] += 8
            head('SURVIVAL')
            line('Your drone holds 40 charge (shots). Drive over the CORE at the board center')
            line('to refill it; the core then needs 6 seconds to recharge itself.')
            line('Shoot enemy bolts out of the air (+25). Grab bonuses; avoid or shoot hazards.')
            line('Wave bonus = charge left x10 + wave x200. Extra drone every 10,000 points.')
        elif self.help_page == 1:
            head('INTRUDERS')
            rows = [('glitch', 'Basic intruder. Fires along lanes when lined up with you.'),
                    ('spectre', 'Phases out every few seconds: shots pass through it.'),
                    ('sentinel', 'Slow, heavy turret. Fires forward and backward at once.'),
                    ('daemon', 'Fast hunter with high-velocity bolts.'),
                    ('corruptor', 'Rapid fire. Top of the ladder: splits into two Shards.'),
                    ('shard', 'Corruptor fragment. Fast; never shoots, never replaced.')]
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
        else:
            def lst(kinds):
                for k in kinds:
                    I = ITEMS[k]
                    self.draw_item(k, L + 30, y[0] + 4, 0.85)
                    text(cv, I['name'].ljust(8), L + 52, y[0] + 4, 12, I['c'], 'left')
                    text(cv, I['info'], L + 130, y[0] + 4, 11, TEXT, 'left')
                    y[0] += 27
            head('BONUSES')
            lst(GOOD_ITEMS)
            y[0] += 4
            head('HAZARDS')
            lst(BAD_ITEMS)
            y[0] += 6
            line('Pickups appear at random junctions and vanish after 8 seconds (they blink')
            line('first). Shoot a hazard to destroy it (+25); shots pass over bonuses.')
            line('Timed effects show in the bottom-right corner and end if you lose a drone.')
        text(cv, f'PAGE {self.help_page + 1}/3  ·  LEFT/RIGHT turn page', W / 2, H - 64, 12, DIM)
        if int(self.time * 2) % 2 == 0:
            text(cv, 'ESC / H / ENTER TO RETURN', W / 2, H - 42, 14, YELLOW, blur=4)

    def draw_options(self):
        cv = self.cv
        self.panel('OPTIONS')
        for i, label in enumerate(self.OPTIONS):
            y = 112 + i * 60
            sel = i == self.opt_idx
            if sel:
                rect(cv, (8, 26, 32), (60, y - 22, W - 120, 56))
                rect(cv, (50, 125, 135), (60, y - 22, W - 120, 56), 1)
            if label == 'BACK':
                text(cv, 'BACK', W / 2, y + 6, 18, YELLOW if sel else DIM, blur=5 if sel else 0)
                continue
            text(cv, label, 84, y, 18, WHITE if sel else DIM, 'left')
            text(cv, self.option_value(i), W - 84, y, 18, YELLOW if sel else TEXT, 'right', blur=5 if sel else 0)
            text(cv, self.option_desc(i), 84, y + 22, 12, hexc('#6f93ab'), 'left')
        text(cv, 'UP/DOWN select  ·  LEFT/RIGHT/ENTER change  ·  ESC back', W / 2, H - 60, 13, DIM)
        text(cv, 'Settings are saved automatically.', W / 2, H - 40, 12, hexc('#4f7f9c'))

    def draw_keys(self):
        cv = self.cv
        self.panel('CONTROLS')
        omni = self.cfg['fireMode'] == 'omni'
        col_x, cell_w = [400, 560], 140

        def row_y(i):
            return 126 + i * 30 + (8 if i >= 4 else 0) + (8 if i >= 8 else 0) + (12 if i >= len(ACTIONS) else 0)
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
                    if int(self.time * 3) % 2 == 0:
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


# ============================================================
#  Main loop
# ============================================================
def render_scale_for(ww, wh):
    """Integer scale at least as large as the window needs (the canvas is only ever scaled
    *down* to fit, which stays sharp), capped to keep memory and fill-rate sensible."""
    return max(1, min(3, math.ceil(min(ww / W, wh / H) - 0.05)))


def main():
    use_pads = '--no-gamepad' not in sys.argv
    if DEBUG_INPUT:
        dbg(f'pygame {pygame.version.ver}, SDL {pygame.get_sdl_version()}, Python {sys.version.split()[0]}, config {CONFIG_FILE}')
    pygame.mixer.pre_init(SR, -16, 2, 512)
    pygame.init()
    pygame.display.set_caption('Circuit Siege')
    dbg(f'video driver: {pygame.display.get_driver()}, joysticks seen: {pygame.joystick.get_count()}')
    for i in range(pygame.joystick.get_count()):
        try:
            j = pygame.joystick.Joystick(i)
            dbg(f'  device {i}: {j.get_name()!r} buttons={j.get_numbuttons()} axes={j.get_numaxes()} '
                f'controller={bool(sdl_controller and sdl_controller.is_controller(i))}')
        except Exception as ex:
            dbg(f'  device {i}: error {ex}')
    info = pygame.display.Info()
    start = max(1, min((info.current_w - 80) // W, (info.current_h - 120) // H)) if info.current_w > 0 else 1
    windowed_size = (W * start, H * start)
    window = pygame.display.set_mode(windowed_size, pygame.RESIZABLE)
    set_scale(render_scale_for(*window.get_size()))
    canvas = opaque((W * S, H * S))
    audio = Audio()
    game = Game(canvas, audio, use_pads=use_pads)
    clock = pygame.time.Clock()
    fullscreen = False

    def rescale():
        nonlocal canvas
        sc = render_scale_for(*window.get_size())
        if sc != S:
            set_scale(sc)
            canvas = opaque((W * S, H * S))
            game.set_canvas(canvas)

    fps_t, fps_n, fps_worst = 0.0, 0, 0.0
    while not game.quit:
        raw = clock.tick(60) / 1000.0
        dt = min(0.05, raw)
        if DEBUG_INPUT:
            fps_t += raw
            fps_n += 1
            fps_worst = max(fps_worst, raw)
            if fps_t >= 2.0:
                dbg(f'frame rate {fps_n / fps_t:.0f} fps (slowest frame {fps_worst * 1000:.0f} ms), '
                    f'render scale {S}x, window {window.get_size()}')
                fps_t, fps_n, fps_worst = 0.0, 0, 0.0
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                game.quit = True
            elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_F11:
                fullscreen = not fullscreen
                window = pygame.display.set_mode((0, 0), pygame.FULLSCREEN) if fullscreen \
                    else pygame.display.set_mode(windowed_size, pygame.RESIZABLE)
                rescale()
            elif ev.type in (pygame.VIDEORESIZE, pygame.WINDOWSIZECHANGED):
                rescale()
            else:
                game.handle_event(ev)
        game.frame(dt)
        ww, wh = window.get_size()
        k = min(ww / canvas.get_width(), wh / canvas.get_height())
        tw, th = int(canvas.get_width() * k), int(canvas.get_height() * k)
        window.fill((2, 5, 11))
        if (tw, th) == canvas.get_size():
            window.blit(canvas, ((ww - tw) // 2, (wh - th) // 2))
        else:
            window.blit(pygame.transform.smoothscale(canvas, (tw, th)), ((ww - tw) // 2, (wh - th) // 2))
        pygame.display.flip()
    game.save()
    pygame.quit()


if __name__ == '__main__':
    main()
