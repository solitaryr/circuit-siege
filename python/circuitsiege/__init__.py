# Copyright (c) 2026 Galen Johnson
# SPDX-License-Identifier: MIT
"""
CIRCUIT SIEGE - Python / pygame edition
=======================================

An original lane-grid arcade shooter: you are a security drone patrolling the traces of a
circuit board. Move and shoot only along the traces, recharge at the central core, and purge
the intruders before they purge you. A port of the browser version (../html/index.html) with
the same rules and balance.

Run it with ``python circuit_siege.py`` (from the python/ folder) or ``python -m circuitsiege``.

Modules, lowest level first:
    util      shared helpers          grid      board geometry, lane movement
    tables    balance / look tables   settings  key bindings, settings file
    audio     synthesized sound       gfx       scaled drawing, board rendering
    pads      gamepads                sprites   entity drawing (mixin)
    screens   HUD and screens (mixin) controls  input handling (mixin)
    demo      attract mode (mixin)    game      the Game class
    app       window and main loop
"""
import os
import sys

os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')     # before anything imports pygame

for _mod in ('numpy', 'pygame'):
    try:
        __import__(_mod)
    except ImportError:                                       # pragma: no cover
        sys.exit(f'Circuit Siege needs {_mod}:  pip install -r requirements.txt')

__version__ = '1.9.0'         # matches CHANGELOG.md
