# Copyright (c) 2026 Galen Johnson
# SPDX-License-Identifier: MIT
"""Small shared helpers: random range, grid rounding, colour parsing, the attribute bag, debug log."""

import math
import random
import sys


TAU = math.tau


def rand(a, b):
    return random.uniform(a, b)


def is_int(v):
    return abs(v - round(v)) < 1e-4


def hexc(s):
    s = s.lstrip('#')
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


class Obj:
    """Tiny attribute bag used for every game entity."""

    def __init__(self, **kw):
        self.__dict__.update(kw)


DEBUG_INPUT = '--debug-input' in sys.argv


def dbg(msg):
    if DEBUG_INPUT:
        print('[input]', msg, flush=True)
