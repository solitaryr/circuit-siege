#!/usr/bin/env python3
# Copyright (c) 2026 Galen Johnson
# SPDX-License-Identifier: MIT
"""
CIRCUIT SIEGE - Python / pygame edition: launcher.

    pip install -r requirements.txt
    python circuit_siege.py                 # or:  python -m circuitsiege

Options:
    --no-gamepad      ignore all gamepads / joysticks
    --debug-input     log keys, gamepad activity, shot attempts and frame rate to the terminal

The game itself lives in the circuitsiege/ package next to this file.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # so it runs from any directory

from circuitsiege.app import main  # noqa: E402

if __name__ == '__main__':
    main()
