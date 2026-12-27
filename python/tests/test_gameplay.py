# Copyright (c) 2026 Galen Johnson
# SPDX-License-Identifier: MIT
"""Options > GAMEPLAY: the submenu and every toggle."""
import json
import unittest

from _support import Obj, key, new_game, place_enemy, pygame, run, settings, start_playing
from circuitsiege.tables import DEMO_IDLE, GAMEPLAY_DEFAULTS


def open_gameplay(g):
    key(g, pygame.K_o)
    for _ in range(g.OPTIONS.index('GAMEPLAY')):
        key(g, pygame.K_DOWN)
    key(g, pygame.K_RETURN)


def toggle(g, label, presses=1):
    g.gp_idx = g.GAMEPLAY.index(label)
    for _ in range(presses):
        key(g, pygame.K_RIGHT)


class GameplayMenuTests(unittest.TestCase):
    def test_submenu_opens_toggles_save_and_escape_returns_to_options(self):
        g = new_game()
        open_gameplay(g)
        self.assertEqual(g.menu, 'gameplay')
        for label in ('DIFFICULTY', 'STARTING DRONES', 'MINE LAYER', 'SHOT HAZARDS', 'FOES TAKE BONUSES',
                      'SCREEN SHAKE', 'REDUCE FLASHING', 'DEMO MODE'):
            toggle(g, label)
        expect = dict(difficulty='hard', startDrones=5, mineLayer=False, shotHazards='destroy',
                      foesTakeBonuses=False, shake=False, reduceFlashing=True, demoMode=False)
        self.assertEqual({k: g.cfg[k] for k in expect}, expect)
        saved = settings.load_config()
        self.assertEqual({k: saved[k] for k in expect}, expect)
        g.render()                                         # the GAMEPLAY screen draws
        key(g, pygame.K_ESCAPE)
        self.assertEqual(g.menu, 'options')
        key(g, pygame.K_ESCAPE)
        self.assertIsNone(g.menu)

    def test_reset_to_defaults(self):
        g = new_game()
        g.cfg.update(difficulty='easy', startDrones=5, mineLayer=False, demoMode=False)
        open_gameplay(g)
        g.gp_idx = g.GAMEPLAY.index('RESET TO DEFAULTS')
        key(g, pygame.K_RETURN)
        self.assertEqual({k: g.cfg[k] for k in GAMEPLAY_DEFAULTS}, GAMEPLAY_DEFAULTS)

    def test_bad_saved_values_are_rejected(self):
        with open(settings.CONFIG_FILE, 'w') as f:
            json.dump({'difficulty': 'insane', 'startDrones': 9, 'shake': 'no', 'shotHazards': 'boom', 'demoMode': False}, f)
        cfg = settings.load_config()
        self.assertEqual((cfg['difficulty'], cfg['startDrones'], cfg['shake'], cfg['shotHazards'], cfg['demoMode']),
                         ('normal', 3, True, 'trigger', False))


class ToggleEffectTests(unittest.TestCase):
    def test_difficulty_scales_speed_fire_and_bolts(self):
        speeds = {}
        for level in ('easy', 'normal', 'hard'):
            g = start_playing(new_game(), wave=4)
            g.cfg['difficulty'] = level
            e = place_enemy(g, 1)
            g.enemy_fire(e, 'right')
            speeds[level] = (round(e.base_speed, 3), round(g.bullets[-1].speed, 3))
        self.assertLess(speeds['easy'][0], speeds['normal'][0])
        self.assertLess(speeds['normal'][0], speeds['hard'][0])
        self.assertLess(speeds['easy'][1], speeds['normal'][1])
        self.assertLess(speeds['normal'][1], speeds['hard'][1])

    def test_starting_drones_and_mine_layer(self):
        g = new_game()
        g.cfg.update(startDrones=5, mineLayer=False)
        g.new_game()
        g.start_wave(4)
        self.assertEqual((g.lives, g.wave_info.layers), (5, 0))

    def test_shot_hazards_destroy_mode_scores_and_skips_the_effect(self):
        g = start_playing(new_game(), wave=3)
        g.cfg['shotHazards'] = 'destroy'
        g.wave_info.layers, g.item_timer = 0, 1e9
        g.player.gx, g.player.gy = 2.0, 4.0
        g.items = [Obj(kind='swarm', gx=6, gy=4, t=8.0)]
        g.fire_tap, g.fire_tap_t = 'right', 0.3
        run(g, 0.4)
        self.assertEqual((g.items, g.enemies, g.score), ([], [], 25))

    def test_reduce_flashing_holds_blinks_steady(self):
        g = new_game()
        g.cfg['reduceFlashing'] = True
        self.assertEqual({g.fl(r, p) for r in (2, 4, 10, 12) for p in (0, 0.5)}, {0})
        g.cfg['reduceFlashing'] = False
        g.time = 0.6
        self.assertEqual(g.fl(2), 1)

    def test_screen_shake_off(self):
        g = start_playing(new_game())
        g.cfg['shake'] = False
        g.shake = 12
        g.render()
        self.assertEqual((g._ox, g._oy), (0, 0))         # rendered without an offset (reset after drawing)

    def test_demo_mode_off_keeps_the_title(self):
        g = new_game()
        g.cfg['demoMode'] = False
        run(g, DEMO_IDLE + 5)
        self.assertEqual((g.state, g.demo), ('title', False))

    def test_high_score_records_the_mode(self):
        g = start_playing(new_game())
        g.cfg.update(difficulty='hard', startDrones=5)
        g.score, g.lives, g.player.inv = 4321, 1, 0
        g.kill_player()
        run(g, 2.5)
        key(g, pygame.K_RETURN)
        self.assertEqual(g.cfg['scores'][0]['m'], 'H5')
        g.render()                                         # table with the MODE column draws


if __name__ == '__main__':
    unittest.main()
