# Copyright (c) 2026 Galen Johnson
# SPDX-License-Identifier: MIT
"""STUN and BARRIER hazards, shield ramming, and the high score table with initials."""
import json
import unittest

from _support import Obj, key, new_game, place_enemy, pygame, run, settings, start_playing
from circuitsiege.tables import DEMO_IDLE, DEMO_LENGTH, MAX_SCORES


def give(g, kind):
    g.apply_item(Obj(kind=kind, gx=g.player.gx, gy=g.player.gy))


class NewHazardTests(unittest.TestCase):
    def setUp(self):
        self.g = start_playing(new_game(), wave=3)

    def test_stun_freezes_the_drone_for_one_second(self):
        g = self.g
        give(g, 'stun')
        g.held.append('right')
        g.fire_dirs.append('left')
        x = g.player.gx
        run(g, 0.5)
        self.assertEqual((g.player.gx, [b for b in g.bullets if b.owner == 'p']), (x, []))
        run(g, 0.7)
        self.assertGreater(g.player.gx, x)

    def test_barrier_absorbs_one_hit_for_three_seconds(self):
        g = self.g
        a, b = place_enemy(g, 1, gx=1), place_enemy(g, 1, gx=9)
        give(g, 'barrier')
        g.hit_enemy(a)
        self.assertIn(a, g.enemies)                       # the shield broke instead
        g.hit_enemy(a)
        self.assertNotIn(a, g.enemies)
        late = place_enemy(g, 1, gx=5, gy=7)              # arrives after the hazard: not shielded
        self.assertFalse(getattr(late, 'shielded', False))
        run(g, 3.2)
        self.assertFalse(b.shielded)                       # shields drop when BARRIER ends


class ShieldRamTests(unittest.TestCase):
    def test_shield_rams_intruders_one_hit_per_touch_and_drone_survives(self):
        g = start_playing(new_game(), wave=12)            # cycle 3: three hits each
        g.player.inv = 0
        give(g, 'shield')
        e = place_enemy(g, 1, cycle=3, gx=g.player.gx, gy=g.player.gy)
        run(g, 1 / 60)
        self.assertEqual(e.hp, 2)
        run(g, 0.3)
        self.assertEqual(e.hp, 2)                         # same touch: no repeat inside the cooldown
        run(g, 0.2)
        self.assertEqual(e.hp, 1)
        self.assertEqual(g.state, 'play')


class HighScoreTests(unittest.TestCase):
    def game_over(self, g, score):
        g.score, g.lives, g.player.inv = score, 1, 0
        g.kill_player()
        run(g, 2.5)

    def test_qualifying_score_enters_initials_and_is_saved(self):
        g = start_playing(new_game())
        self.game_over(g, 5000)
        self.assertEqual(g.state, 'initials')
        for k in (pygame.K_j, pygame.K_p):
            key(g, k)
        key(g, pygame.K_UP)                                # third letter A -> B
        key(g, pygame.K_RETURN)
        self.assertEqual((g.state, g.menu), ('gameover', 'scores'))
        self.assertEqual(g.cfg['scores'][0], {'i': 'JPB', 's': 5000, 'w': 1, 'm': 'N'})
        self.assertEqual(settings.load_config()['scores'][0]['i'], 'JPB')
        key(g, pygame.K_RETURN)                            # close the table -> game over menu
        self.assertEqual((g.menu, g.state), (None, 'gameover'))

    def test_table_keeps_the_best_ten_and_low_scores_skip_entry(self):
        g = start_playing(new_game())
        g.cfg['scores'] = [{'i': 'AAA', 's': 1000 * (MAX_SCORES - n), 'w': 1} for n in range(MAX_SCORES)]   # best first, as stored
        self.game_over(g, 500)                             # below 10th place
        self.assertEqual(g.state, 'gameover')
        g.new_game()
        g.banner, g.wave_info.timer = None, 1e9
        self.game_over(g, 5500)
        key(g, pygame.K_RETURN)
        self.assertEqual(len(g.cfg['scores']), MAX_SCORES)
        self.assertEqual([r['s'] for r in g.cfg['scores']][:6], [10000, 9000, 8000, 7000, 6000, 5500])

    def test_saved_table_is_validated_and_old_high_score_carried_over(self):
        with open(settings.CONFIG_FILE, 'w') as f:
            json.dump({'hi': 7145, 'scores': [{'i': '<b>', 's': 9}, {'i': 'ZZZ', 's': -5}, 'junk', {'i': 'BOB', 's': 12.5}]}, f)
        self.assertEqual(settings.load_config()['scores'], [{'i': '---', 's': 7145, 'w': 0, 'm': ''}])

    def test_demo_never_enters_the_table_and_attract_loop_shows_it(self):
        g = new_game()
        g.cfg['scores'] = [{'i': 'ACE', 's': 100, 'w': 1}]
        g.title_idle = DEMO_IDLE
        g.frame(1 / 60)
        for _ in range(int(DEMO_LENGTH * 60) + 30):
            g.player.inv = 1e9
            g.score = 999999
            g.frame(1 / 60)
        self.assertEqual((g.state, g.menu), ('title', 'scores'))
        self.assertEqual(len(g.cfg['scores']), 1)
        run(g, 8.5)
        self.assertIsNone(g.menu)                          # closes by itself

    def test_options_opens_the_table(self):
        g = new_game()
        key(g, pygame.K_o)
        for _ in range(g.OPTIONS.index('HIGH SCORES')):
            key(g, pygame.K_DOWN)
        key(g, pygame.K_RETURN)
        self.assertEqual(g.menu, 'scores')
        g.render()


if __name__ == '__main__':
    unittest.main()
