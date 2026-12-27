# Copyright (c) 2026 Galen Johnson
# SPDX-License-Identifier: MIT
"""Balance and look tables (match the browser version): intruders, cycles/palettes, pickups, colours."""

from .util import hexc


MAX_AMMO = 40


DEMO_IDLE, DEMO_LENGTH = 25, 60   # demo starts after this long idle on the title, and runs this long
DEMO_BONUS_PULL = 12              # how strongly the demo pilot is drawn to bonuses (danger weighs about -10)
DEMO_BONUS_STEER = 4.0            # ...plus this much per lane-cell of distance to the nearest bonus


TAP_MEMORY = 0.35          # seconds a fire-key tap stays valid if the key is already released


MAX_PLAYER_SHOTS = 3


CORE_CD = 6                # seconds for the core to recharge after use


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
    # outside the ladder: one per wave from wave 2, always one hit, fixed 50 points, lays mines
    'layer':     dict(tier=0, name='MINE LAYER', pts=50, fire=False, speed=1.1,  chase=0.1,  fire_mul=1.0),
}


HIT_PTS = 10


SPECTRE_SOLID, SPECTRE_CYCLE = 2.0, 3.2


PALETTES = [
    dict(name='NEON', bg='#040912', trace=(0, 255, 210), chip_top='#0f2238', chip_bot='#091626',
         chip_line=(60, 140, 200), label=(120, 180, 230), eye='#ff2d55', bolt='#ff8aa0',
         enemy=dict(glitch='#ff3b5c', alt=(0, 200, 255), corruptor='#ff4dff', spectre='#3dff8a',
                    sentinel='#9d7bff', daemon='#f4f4ff', shard='#ffa630', layer='#ff8f5a')),
    dict(name='INFERNO', bg='#0d0503', trace=(255, 120, 40), chip_top='#2a1208', chip_bot='#180904',
         chip_line=(200, 90, 40), label=(230, 150, 110), eye='#00e0ff', bolt='#ffe08a',
         enemy=dict(glitch='#ffd23d', alt=(255, 40, 0), corruptor='#ff6a1a', spectre='#ff3b3b',
                    sentinel='#ff8fd0', daemon='#fff2d0', shard='#ffe9a8', layer='#9dff6a')),
    dict(name='TOXIC', bg='#030a03', trace=(140, 255, 60), chip_top='#0f2410', chip_bot='#081408',
         chip_line=(80, 180, 60), label=(150, 220, 120), eye='#ff3df0', bolt='#e6ff9a',
         enemy=dict(glitch='#c6ff3d', alt=(255, 0, 180), corruptor='#3dffc0', spectre='#f0ff8a',
                    sentinel='#ffc23d', daemon='#ffffff', shard='#7dff3d', layer='#ff7ae0')),
    dict(name='ULTRAVIOLET', bg='#07030f', trace=(190, 90, 255), chip_top='#1c0f33', chip_bot='#0f0820',
         chip_line=(140, 80, 220), label=(190, 150, 240), eye='#ffe14d', bolt='#f0b0ff',
         enemy=dict(glitch='#ff5cf0', alt=(80, 255, 200), corruptor='#8f6bff', spectre='#5cc8ff',
                    sentinel='#ffb35c', daemon='#ffffff', shard='#ff9ef5', layer='#7dffb0')),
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
    'twin':    dict(name='TWIN',    good=True,  color='#ff8ad8', weight=10, dur=8,  tag='8 SEC',     info='Every shot also fires backwards, like a Sentinel.'),
    'mines':   dict(name='MINES',   good=True,  color='#b6ff4d', weight=9,  dur=0,  tag='+3 MINES',  info='Adds 3 mines. Drop one with E (DROP MINE).'),
    'life':    dict(name='1UP',     good=True,  color='#7fffb0', weight=3,  dur=0,  tag='+DRONE',    info='An extra drone.'),
    'drain':   dict(name='DRAIN',   good=False, color='#ff4040', weight=8,  dur=0,  tag='-50% CHG',  info='Halves your charge.'),
    'slug':    dict(name='SLUG',    good=False, color='#ff4040', weight=8,  dur=6,  tag='SLOW 6s',   info='Your drone moves at half speed.'),
    'frenzy':  dict(name='FRENZY',  good=False, color='#ff4040', weight=8,  dur=6,  tag='FAST FOES', info='Intruders move and fire faster.'),
    'lockout': dict(name='LOCKOUT', good=False, color='#ff4040', weight=6,  dur=12, tag='CORE OFF',  info='The recharge core shuts down for 12s.'),
    'swarm':   dict(name='SWARM',   good=False, color='#ff4040', weight=6,  dur=0,  tag='+2 FOES',   info='Two extra Glitches warp in at the edges.'),
    'blackout': dict(name='BLACKOUT', good=False, color='#ff4040', weight=6, dur=6, tag='DARK 6s',   info='The board goes dark except around your drone.'),
    'stun':    dict(name='STUN',    good=False, color='#ff4040', weight=6,  dur=1,  tag='FROZEN 1s', info='Your drone freezes for 1 second: no moving or shooting.'),
    'barrier': dict(name='BARRIER', good=False, color='#ff4040', weight=6,  dur=3,  tag='FOE SHIELD', info='Intruders get a one-hit shield for 3 seconds.'),
    'misfire': dict(name='MISFIRE', good=False, color='#ff4040', weight=6,  dur=5,  tag='2P: FF 5s', info='Two players only: friendly fire is on for 5 seconds.'),
}


for _i in ITEMS.values():
    _i['c'] = hexc(_i['color'])


GOOD_ITEMS = [k for k, v in ITEMS.items() if v['good']]


BAD_ITEMS = [k for k, v in ITEMS.items() if not v['good']]


ITEM_LIFE, MAX_ITEMS = 8, 2
SHIELD_RAM_CD = 0.4       # while shielded, the same intruder can be rammed again after this long
MAX_SCORES = 10           # high score table size
# Options > GAMEPLAY toggles (saved with the other settings)
GAMEPLAY_DEFAULTS = dict(difficulty='normal', startDrones=3, mineLayer=True, shotHazards='trigger',
                         foesTakeBonuses=True, friendlyFire=False, ffEffect='kill', shake=True, reduceFlashing=False, demoMode=True)
# DIFFICULTY scales intruder speed, the delay between their shots, and bolt speed (not points)
DIFFICULTY = {
    'easy':   dict(speed=0.8, fire=1.4,  bolt=0.85, tag='E'),
    'normal': dict(speed=1.0, fire=1.0,  bolt=1.0,  tag='N'),
    'hard':   dict(speed=1.2, fire=0.75, bolt=1.15, tag='H'),
}
# Mines (from the MINES bonus): dropped where the drone is, armed after MINE_ARM seconds; an
# intruder touching an armed mine sets it off, hitting every intruder within MINE_RADIUS cells
# MINE_HITS times. Mines never hurt the drone.
MAX_MINES, MINE_ARM, MINE_RADIUS, MINE_HITS = 9, 0.5, 1.1, 2
# Enemy mines (from the Mine Layer): laid every LAY_MIN-LAY_MAX seconds, armed after EMINE_ARM;
# an armed one destroys the drone on contact (a shield absorbs it). Shoot one for EMINE_PTS.
LAY_MIN, LAY_MAX, EMINE_ARM, EMINE_PTS, MAX_EMINES = 1, 4, 0.6, 10, 8
EMINE_COLOR = (255, 64, 64)


CYAN = hexc('#5cf2ff')


MAGENTA = hexc('#ff4dff')


YELLOW = hexc('#ffe14d')


RED = hexc('#ff3b5c')


DIM = hexc('#7fa6bf')


TEXT = hexc('#9fc8e0')


WHITE = (255, 255, 255)


MUSIC_LEVELS = [0, 0.15, 0.26, 0.42]


MUSIC_NAMES = ['OFF', 'LOW', 'MED', 'HIGH']


# ============================================================
#  Two players
# ============================================================
# Each player's controls ('kb', 'pad1'-'pad4' or 'cpu'), drone icon and colour. The two players
# never share a device, an icon or a colour. (The browser version adds 'touch' for player 1.)
LOOK_ICONS = ['HEX', 'DART', 'DIAMOND', 'ORB']
LOOK_COLORS = [('CYAN', '#5cf2ff'), ('GOLD', '#ffd23d'), ('LIME', '#9dff5c'),
               ('PINK', '#ff7ad9'), ('ORANGE', '#ff9f40'), ('WHITE', '#eef4ff')]
LOOK_C = [hexc(c) for _, c in LOOK_COLORS]
DEVICES = ['kb', 'pad1', 'pad2', 'pad3', 'pad4', 'cpu']
DEFAULT_SETUP = [dict(dev='kb', icon=0, color=0), dict(dev='cpu', icon=1, color=1)]
# timed effects that belong to the player who picked them up; the rest affect the whole board
PLAYER_FX = ('shield', 'rapid', 'twin', 'slug', 'stun')
RESPAWN_T = 2.2            # seconds before a co-op drone comes back (and the solo death pause)
