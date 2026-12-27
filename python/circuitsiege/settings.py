# Copyright (c) 2026 Galen Johnson
# SPDX-License-Identifier: MIT
"""Key bindings and the settings file (fire mode, sound, music, keys, high score)."""

import json
import os
import sys

from .tables import DEFAULT_SETUP, DEVICES, DIFFICULTY, GAMEPLAY_DEFAULTS, LOOK_COLORS, LOOK_ICONS, MAX_SCORES, MUSIC_LEVELS


# ============================================================
#  Settings (saved as JSON in the user's config directory)
# ============================================================
ACTIONS = [
    ('up', 'MOVE UP'), ('down', 'MOVE DOWN'), ('left', 'MOVE LEFT'), ('right', 'MOVE RIGHT'),
    ('fireUp', 'FIRE UP'), ('fireDown', 'FIRE DOWN'), ('fireLeft', 'FIRE LEFT'), ('fireRight', 'FIRE RIGHT'),
    ('fire', 'FIRE FORWARD'), ('strafe', 'STRAFE'), ('mine', 'DROP MINE'),
]


ACTION_LABEL = dict(ACTIONS)


DEFAULT_KEYS = {
    'up': ['up', 'w'], 'down': ['down', 's'], 'left': ['left', 'a'], 'right': ['right', 'd'],
    'fireUp': ['i', None], 'fireDown': ['k', None], 'fireLeft': ['j', None], 'fireRight': ['l', None],
    'fire': ['space', None], 'strafe': ['left shift', 'right shift'], 'mine': ['e', None],
}


RESERVED = {'escape', 'return', 'enter', 'p', 'h', 'o', 'm', 'n', 'q', 'backspace', 'delete', 'tab', 'f11'}


MOVE_ACT = {'up': 'up', 'down': 'down', 'left': 'left', 'right': 'right'}


FIRE_ACT = {'fireUp': 'up', 'fireDown': 'down', 'fireLeft': 'left', 'fireRight': 'right'}


MOVE_IDS = ['up', 'left', 'down', 'right']


FIRE_IDS = ['fireUp', 'fireLeft', 'fireDown', 'fireRight']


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
    cfg = dict(fireMode='omni', sound=True, music=2, keys={k: list(v) for k, v in DEFAULT_KEYS.items()}, hi=0,
               scores=[], coopScores=[], initials='AAA', initials2='AAA', setup=[dict(r) for r in DEFAULT_SETUP],
               **GAMEPLAY_DEFAULTS)
    try:
        with open(CONFIG_FILE) as f:
            saved = json.load(f)
        for k in ('fireMode', 'sound', 'music', 'hi', *GAMEPLAY_DEFAULTS):
            if k in saved:
                cfg[k] = saved[k]
        for k in ('scores', 'coopScores'):
            if isinstance(saved.get(k), list):
                cfg[k] = saved[k]
        for k in ('initials', 'initials2'):
            if isinstance(saved.get(k), str):
                cfg[k] = saved[k]
        su = saved.get('setup')
        if isinstance(su, list) and len(su) == 2 and all(_good_setup(r) for r in su):
            cfg['setup'] = [dict(dev=r['dev'], icon=r['icon'], color=r['color']) for r in su]
        if isinstance(saved.get('keys'), dict):
            for a in DEFAULT_KEYS:
                v = saved['keys'].get(a)
                if isinstance(v, list) and len(v) == 2:
                    cfg['keys'][a] = [x if isinstance(x, str) and x not in RESERVED else None for x in v]
    except (OSError, ValueError):
        pass
    # a key can only do one thing: if a newer default (e.g. DROP MINE = E) collides with a saved
    # binding, the earlier action in the list keeps the key
    seen = set()
    for a, _ in ACTIONS:
        kept = []
        for k in cfg['keys'][a]:
            kept.append(k if k and k not in seen else None)
            seen.add(k)
        cfg['keys'][a] = kept
    if cfg['fireMode'] not in ('omni', 'facing'):
        cfg['fireMode'] = 'omni'
    if not isinstance(cfg['music'], int) or not 0 <= cfg['music'] < len(MUSIC_LEVELS):
        cfg['music'] = 2
    for k in ('foesTakeBonuses', 'friendlyFire', 'mineLayer', 'shake', 'reduceFlashing', 'demoMode'):
        if not isinstance(cfg[k], bool):
            cfg[k] = GAMEPLAY_DEFAULTS[k]
    if cfg['difficulty'] not in DIFFICULTY:
        cfg['difficulty'] = 'normal'
    if cfg['startDrones'] not in (3, 5) or isinstance(cfg['startDrones'], bool):
        cfg['startDrones'] = 3
    if cfg['shotHazards'] not in ('trigger', 'destroy'):
        cfg['shotHazards'] = 'trigger'
    if cfg['ffEffect'] not in ('kill', 'stun'):
        cfg['ffEffect'] = 'kill'
    fix_setup(cfg['setup'])
    cfg['scores'] = clean_scores(cfg['scores'], cfg.get('hi', 0))
    cfg['coopScores'] = clean_coop_scores(cfg['coopScores'])
    for k in ('initials', 'initials2'):
        if not (isinstance(cfg[k], str) and len(cfg[k]) == 3 and cfg[k].isalpha() and cfg[k].isupper()):
            cfg[k] = 'AAA'
    return cfg


def _good_setup(r):
    ok_int = lambda v, n: isinstance(v, int) and not isinstance(v, bool) and 0 <= v < n
    return (isinstance(r, dict) and r.get('dev') in DEVICES and ok_int(r.get('icon'), len(LOOK_ICONS))
            and ok_int(r.get('color'), len(LOOK_COLORS)))


def fix_setup(su):
    """Keep the two players apart: different devices, icons and colours."""
    if su[0]['dev'] == su[1]['dev']:
        su[1]['dev'] = 'kb' if su[0]['dev'] == 'cpu' else 'cpu'
    if su[0]['icon'] == su[1]['icon']:
        su[1]['icon'] = (su[0]['icon'] + 1) % len(LOOK_ICONS)
    if su[0]['color'] == su[1]['color']:
        su[1]['color'] = (su[0]['color'] + 1) % len(LOOK_COLORS)


def _initials_ok(i):
    return isinstance(i, str) and len(i) == 3 and all(c.isupper() or c == '-' for c in i)


def _score_ok(s_):
    return isinstance(s_, int) and not isinstance(s_, bool) and 0 < s_ <= 10 ** 9


def _wave(w):
    return w if isinstance(w, int) and not isinstance(w, bool) and 0 <= w < 10000 else 0


def clean_coop_scores(rows):
    """Validate the co-op table: [{'a': 'ABC', 'b': 'CPU', 's': team score, 'w': wave, 'm': mode}], best first."""
    good = []
    modes = {d + f + ff for d in 'ENH' for f in ('', '5') for ff in ('', 'F')}
    for r in rows if isinstance(rows, list) else []:
        if isinstance(r, dict) and _initials_ok(r.get('a')) and _initials_ok(r.get('b')) and _score_ok(r.get('s')):
            m = r.get('m', '')
            good.append({'a': r['a'], 'b': r['b'], 's': r['s'], 'w': _wave(r.get('w', 0)),
                         'm': m if isinstance(m, str) and m in modes else ''})
    return sorted(good, key=lambda r: -r['s'])[:MAX_SCORES]


def clean_scores(rows, legacy_hi=0):
    """Validate the saved high score table: [{'i': 'ABC', 's': score, 'w': wave}], best first."""
    good = []
    for r in rows if isinstance(rows, list) else []:
        if not isinstance(r, dict):
            continue
        i, s_, w = r.get('i'), r.get('s'), r.get('w', 0)
        if (isinstance(i, str) and len(i) == 3 and all(c.isupper() or c == '-' for c in i)
                and isinstance(s_, int) and not isinstance(s_, bool) and 0 < s_ <= 10 ** 9):
            m = r.get('m', '')
            good.append({'i': i, 's': s_, 'w': w if isinstance(w, int) and not isinstance(w, bool) and 0 <= w < 10000 else 0,
                         'm': m if isinstance(m, str) and m in ('E', 'N', 'H', 'E5', 'N5', 'H5') else ''})
    if not good and isinstance(legacy_hi, int) and legacy_hi > 0:
        good.append({'i': '---', 's': legacy_hi, 'w': 0, 'm': ''})   # carry over the old single high score
    return sorted(good, key=lambda r: -r['s'])[:MAX_SCORES]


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
