# Copyright (c) 2026 Galen Johnson
# SPDX-License-Identifier: MIT
"""Board geometry and lane movement: every entity moves and shoots only along the traces."""

import math

from .util import is_int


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


def at_node(e):
    return is_int(e.gx) and is_int(e.gy)


def in_bounds(gx, gy):
    return -1e-6 <= gx <= NX - 1 + 1e-6 and -1e-6 <= gy <= NY - 1 + 1e-6


def dist(a, b):
    return math.hypot(a.gx - b.gx, a.gy - b.gy)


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
