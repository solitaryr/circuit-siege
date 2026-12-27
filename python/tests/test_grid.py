# Copyright (c) 2026 Galen Johnson
# SPDX-License-Identifier: MIT
"""Lane movement and firing rules (circuitsiege.grid)."""
import unittest

import _support  # noqa: F401  (headless setup)
from circuitsiege.grid import NX, can_fire, can_go, step_move
from circuitsiege.util import Obj


def ent(gx, gy, d=None):
    return Obj(gx=float(gx), gy=float(gy), dir=d)


class GridTests(unittest.TestCase):
    def test_moves_along_a_lane_and_stops_at_the_edge(self):
        e = ent(NX - 2, 4)
        step_move(e, 3.0, lambda _: 'right')
        self.assertEqual((e.gx, e.gy), (NX - 1, 4))     # clamped at the board edge
        self.assertIsNone(e.dir)

    def test_turns_only_at_junctions(self):
        e = ent(3.5, 4, 'right')
        self.assertFalse(can_go(e, 'up'))                 # mid-lane: no turning
        step_move(e, 0.75, lambda _: 'up')
        self.assertEqual((e.gx, e.gy), (4.0, 3.75))       # reached the junction, then turned

    def test_shots_only_travel_along_the_current_lane(self):
        mid = ent(3.5, 4)
        self.assertTrue(can_fire(mid, 'left') and can_fire(mid, 'right'))
        self.assertFalse(can_fire(mid, 'up') or can_fire(mid, 'down'))
        node = ent(3, 4)
        self.assertTrue(all(can_fire(node, d) for d in ('up', 'down', 'left', 'right')))


if __name__ == '__main__':
    unittest.main()
