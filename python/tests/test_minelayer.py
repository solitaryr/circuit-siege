# Copyright (c) 2026 Galen Johnson
# SPDX-License-Identifier: MIT
"""The Mine Layer intruder and its mines."""
import unittest

from _support import Obj, new_game, place_enemy, run, start_playing
from circuitsiege.tables import EMINE_PTS, LAY_MAX, LAY_MIN


def add_layer(g, gx=4.0, gy=2.0):
    g.spawn_layer()
    e = g.enemies[-1]
    e.warp, e.gx, e.gy, e.speed = 0, float(gx), float(gy), 0
    return e


class MineLayerTests(unittest.TestCase):
    def test_one_layer_per_wave_from_wave_two(self):
        g = new_game()
        g.new_game()
        self.assertEqual(g.wave_info.layers, 0)
        g.start_wave(2)
        self.assertEqual(g.wave_info.layers, 1)
        g.banner = None
        g.wave_info.spawned = 2
        g.wave_info.timer = 1e9
        g.player.inv = 1e9
        run(g, 1 / 60)
        self.assertEqual([e.type for e in g.enemies], ['layer'])
        self.assertEqual(g.wave_info.layers, 0)

    def test_always_one_shot_and_fifty_points_whatever_the_cycle(self):
        g = start_playing(new_game(), wave=12)                    # cycle 3
        layer = add_layer(g)
        self.assertEqual((layer.hp, layer.max_hp, layer.cycle), (1, 1, 3))
        g.hit_enemy(layer)
        self.assertNotIn(layer, g.enemies)
        self.assertEqual(g.score, 50)
        self.assertEqual(g.wave_info.queue, [])                   # no ladder replacement

    def test_lays_mines_between_three_and_eight_seconds_apart(self):
        g = start_playing(new_game(), wave=3)
        layer = add_layer(g)
        times, t, last = [], 0.0, 0
        for _ in range(int(80 * 60)):
            layer.gx = float(round(t * 0.7) % 10)                 # keep it moving so drops aren't blocked
            g.frame(1 / 60)
            t += 1 / 60
            if len(g.emines) > last:
                times.append(t)
            if len(g.emines) >= 6:
                g.emines.clear()
            last = len(g.emines)
        gaps = [b - a for a, b in zip(times, times[1:])]
        self.assertGreater(len(gaps), 5)
        self.assertGreaterEqual(min(gaps), LAY_MIN - 0.05)
        self.assertLessEqual(max(gaps), LAY_MAX + 0.6)            # +0.5 s retry if a drop was blocked


class EnemyMineTests(unittest.TestCase):
    def setUp(self):
        self.g = start_playing(new_game(), wave=3)
        self.g.player.inv = 0

    def mine(self, gx, gy, arm=0.0):
        m = Obj(gx=float(gx), gy=float(gy), arm=arm, seed=0)
        self.g.emines.append(m)
        return m

    def test_shooting_an_enemy_mine_scores_ten(self):
        g = self.g
        self.mine(2, 4)
        g.fire_dirs.append('left')
        run(g, 0.4)
        self.assertEqual((g.emines, g.score), ([], EMINE_PTS))

    def test_armed_mine_destroys_the_drone_unarmed_does_not(self):
        g = self.g
        self.mine(g.player.gx, g.player.gy, arm=0.3)
        run(g, 0.1)
        self.assertEqual(g.state, 'play')
        run(g, 0.4)
        self.assertEqual(g.state, 'dying')

    def test_shield_absorbs_a_mine(self):
        g = self.g
        g.apply_item(Obj(kind='shield', gx=0, gy=0))
        self.mine(g.player.gx, g.player.gy)
        run(g, 0.1)
        self.assertEqual((g.state, g.emines), ('play', []))

    def test_intruders_pass_over_enemy_mines(self):
        g = self.g
        m = self.mine(2, 2)
        place_enemy(g, 1, gx=2, gy=2)
        run(g, 0.2)
        self.assertIn(m, g.emines)

    def test_emp_and_own_mine_blast_clear_enemy_mines(self):
        g = self.g
        self.mine(1, 1)
        self.mine(9, 7)
        g.apply_item(Obj(kind='emp', gx=0, gy=0))
        self.assertEqual(g.emines, [])
        near, far = self.mine(3, 2), self.mine(9, 7)
        g.explode_mine(Obj(gx=2.0, gy=2.0))
        self.assertEqual(g.emines, [far])
        self.assertNotIn(near, g.emines)

    def test_enemy_mines_are_cleared_each_wave(self):
        g = self.g
        self.mine(2, 2)
        g.start_wave(g.wave + 1)
        self.assertEqual(g.emines, [])


if __name__ == '__main__':
    unittest.main()
