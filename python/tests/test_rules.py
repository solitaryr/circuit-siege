# Copyright (c) 2026 Galen Johnson
# SPDX-License-Identifier: MIT
"""Waves, levels, cycles, replacement and scoring (the approved balance)."""
import unittest

from _support import new_game, place_enemy, start_playing
from circuitsiege.tables import ETYPES, TIERS


class WaveAndCycleTests(unittest.TestCase):
    def setUp(self):
        self.g = new_game()

    def test_waves_follow_the_ladder_and_cycles_repeat_every_five(self):
        g = self.g
        expect = {1: (1, 1), 2: (2, 1), 5: (5, 1), 6: (1, 2), 10: (5, 2), 11: (1, 3)}
        for wave, (cap, cycle) in expect.items():
            g.wave = wave
            self.assertEqual((g.max_tier(), g.cycle_for_wave(wave)), (cap, cycle), f'wave {wave}')

    def test_ladder_order_and_points(self):
        self.assertEqual(TIERS, ['glitch', 'spectre', 'sentinel', 'daemon', 'corruptor'])
        self.assertEqual([ETYPES[t]['pts'] for t in TIERS], [100, 150, 250, 400, 650])
        self.assertEqual(ETYPES['shard']['pts'], 50)

    def test_new_cycle_changes_palette_and_hits(self):
        g = start_playing(self.g, wave=6)
        self.assertEqual(g.cycle, 2)
        e = place_enemy(g, 1, cycle=2)
        self.assertEqual(e.hp, 2)
        self.assertIsNotNone(g.toast)                      # "SYSTEM CYCLE 2" notice


class ReplacementAndScoringTests(unittest.TestCase):
    def setUp(self):
        self.g = start_playing(new_game(), wave=5)

    def test_a_kill_queues_one_replacement_of_the_next_level(self):
        g = self.g
        place_enemy(g, 1)
        other = place_enemy(g, 2, gx=8)
        g.hit_enemy(g.enemies[0])
        self.assertEqual(g.wave_info.queue, [(2, 1)])
        self.assertEqual(other.type, 'spectre')            # survivors are not affected

    def test_replacements_hold_at_the_wave_cap(self):
        g = self.g
        g.wave = 3
        self.assertEqual(g.next_of(place_enemy(g, 3)), (3, 1))

    def test_corruptor_splits_into_two_shards(self):
        g = self.g
        e = place_enemy(g, 5)
        g.hit_enemy(e)
        self.assertEqual(sorted(x.type for x in g.enemies), ['shard', 'shard'])
        self.assertEqual(g.score, 650)

    def test_points_multiply_by_cycle_and_hardened_hits_score_ten(self):
        g = self.g
        e = place_enemy(g, 4, cycle=3)
        g.hit_enemy(e)
        g.hit_enemy(e)
        self.assertEqual((g.score, e.hp), (20, 1))
        g.hit_enemy(e)
        self.assertEqual(g.score, 20 + 400 * 3)

    def test_extra_drone_every_ten_thousand(self):
        g = self.g
        lives = g.lives
        g.add_score(10000)
        self.assertEqual(g.lives, lives + 1)


if __name__ == '__main__':
    unittest.main()
