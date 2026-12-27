# Copyright (c) 2026 Galen Johnson
# SPDX-License-Identifier: MIT
"""Shared test setup: headless SDL, a throwaway config directory, and a fresh Game per test."""
import os
import random
import sys
import tempfile

_CFG = tempfile.mkdtemp(prefix='circuitsiege-test-')
os.environ['SDL_VIDEODRIVER'] = 'dummy'      # never open a window
os.environ['SDL_AUDIODRIVER'] = 'dummy'      # never make a sound
os.environ['XDG_CONFIG_HOME'] = _CFG          # never touch the real settings file
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

import pygame  # noqa: E402

from circuitsiege import gfx, settings  # noqa: E402
from circuitsiege.audio import SR, Audio  # noqa: E402
from circuitsiege.game import Game  # noqa: E402
from circuitsiege.util import Obj  # noqa: E402

settings.CONFIG_FILE = os.path.join(_CFG, 'settings.json')

pygame.mixer.pre_init(SR, -16, 2, 512)
pygame.init()
pygame.display.set_mode((64, 64))
_AUDIO = Audio()


def new_game(scale=1, seed=1):
    """A Game on the title screen, with no gamepads and default settings."""
    random.seed(seed)
    if os.path.exists(settings.CONFIG_FILE):
        os.remove(settings.CONFIG_FILE)
    gfx.set_scale(scale)
    g = Game(gfx.opaque((696 * scale, 604 * scale)), _AUDIO, use_pads=False)
    return g


def start_playing(g, wave=1):
    """Start a game, skip the wave banner, stop spawns, and make the drone safe."""
    g.new_game()
    if wave != 1:
        g.start_wave(wave)
    g.banner = None
    g.wave_info.timer = 1e9
    g.player.inv = 1e9
    return g


def key(g, k, down=True):
    g.handle_event(pygame.event.Event(pygame.KEYDOWN if down else pygame.KEYUP, key=k))


def tap(g, k):
    key(g, k)
    key(g, k, False)


def run(g, seconds, dt=1 / 60):
    for _ in range(int(round(seconds / dt))):
        g.frame(dt)


def place_enemy(g, tier, cycle=1, gx=2.0, gy=1.0):
    """Spawn an intruder of the given level and park it at (gx, gy), active and stationary."""
    g.spawn_enemy((tier, cycle))
    e = g.enemies[-1]
    e.warp, e.gx, e.gy, e.speed, e.fire_cd = 0, float(gx), float(gy), 0, 1e9
    return e


def player_shots(g):
    return [(b.dx, b.dy) for b in g.bullets if b.owner == 'p']


__all__ = ['pygame', 'gfx', 'settings', 'Obj', 'new_game', 'start_playing', 'key', 'tap', 'run', 'place_enemy',
           'player_shots']
