# Copyright (c) 2026 Galen Johnson
# SPDX-License-Identifier: MIT
"""Key bindings and the settings file (fire mode, sound, music, keys, high score)."""

import json
import os
import sys

from .tables import MUSIC_LEVELS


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
