# Copyright (c) 2026 Galen Johnson
# SPDX-License-Identifier: MIT
"""Keyboard handling: tap memory, cross-lane shots, remapping, game over menu, quitting."""
import unittest

from _support import key, new_game, player_shots, pygame, run, start_playing, tap


class FiringTests(unittest.TestCase):
    def setUp(self):
        self.g = start_playing(new_game())

    def test_a_tap_released_before_the_next_update_still_fires(self):
        g = self.g
        for k, d in ((pygame.K_i, (0, -1)), (pygame.K_j, (-1, 0)), (pygame.K_k, (0, 1)), (pygame.K_l, (1, 0))):
            g.bullets, g.player.fire_cd = [], 0
            tap(g, k)                                     # press and release in the same frame
            run(g, 0.05, dt=1 / 20)                       # a slow frame
            self.assertEqual(player_shots(g), [d])

    def test_one_tap_fires_once(self):
        g = self.g
        g.player.gx, g.player.gy = 2.0, 2.0                 # away from the recharge core
        ammo = g.player.ammo
        tap(g, pygame.K_j)
        run(g, 0.5)
        self.assertEqual(g.player.ammo, ammo - 1)           # exactly one shot (shots leave the board fast)

    def test_cross_lane_tap_while_moving_fires_at_the_next_junction(self):
        g = self.g
        key(g, pygame.K_RIGHT)
        run(g, 4 / 60)
        self.assertFalse(g.player.gx.is_integer())
        tap(g, pygame.K_i)
        fired_at = None
        for _ in range(30):
            g.frame(1 / 60)
            if player_shots(g) and fired_at is None:
                fired_at = (g.player.gx, g.player.gy)
        self.assertEqual(fired_at, (6.0, 4.0))


class RemapTests(unittest.TestCase):
    def setUp(self):
        self.g = new_game()
        key(self.g, pygame.K_o)
        key(self.g, pygame.K_DOWN)
        key(self.g, pygame.K_RETURN)                       # Options > Controls

    def test_reserved_keys_are_refused_and_conflicts_moved(self):
        g = self.g
        self.assertEqual(g.menu, 'keys')
        for _ in range(4):
            key(g, pygame.K_DOWN)                          # FIRE UP
        key(g, pygame.K_RETURN)
        key(g, pygame.K_p)
        self.assertTrue(g.capturing and 'reserved' in g.key_msg.text)
        key(g, pygame.K_w)                                 # W is MOVE UP's alternate
        self.assertEqual(g.cfg['keys']['fireUp'][0], 'w')
        self.assertIsNone(g.cfg['keys']['up'][1])


class GameOverAndQuitTests(unittest.TestCase):
    def setUp(self):
        self.g = start_playing(new_game(), wave=7)
        self.g.player.inv = 0
        self.g.lives = 1
        self.g.kill_player()
        run(self.g, 3.6)

    def test_continue_restart_and_title(self):
        g = self.g
        self.assertEqual(g.state, 'gameover')
        key(g, pygame.K_RETURN)                            # CONTINUE
        self.assertEqual((g.state, g.wave, g.cycle, g.lives, g.score), ('play', 7, 2, 3, 0))

    def test_escape_goes_to_title_and_quits_from_there(self):
        g = self.g
        key(g, pygame.K_ESCAPE)
        self.assertEqual(g.state, 'title')
        key(g, pygame.K_ESCAPE)
        self.assertTrue(g.quit)

    def test_gamepad_back_on_the_pause_screen_returns_to_title(self):
        from test_pads_settings import FakeJoy
        from _support import Obj
        g = start_playing(new_game())
        joy = FakeJoy()
        joy.buttons = {}
        g.pads.devices = [Obj(kind='joy', dev=joy, name='Fake', rest=None)]
        run(g, 0.05)
        key(g, pygame.K_p)
        joy.buttons = {6: 1}                                         # BACK / SELECT
        run(g, 0.05)
        self.assertEqual(g.state, 'title')

    def test_q_while_paused_returns_to_title(self):
        g = start_playing(new_game())
        key(g, pygame.K_p)
        key(g, pygame.K_q)
        self.assertEqual(g.state, 'title')


if __name__ == '__main__':
    unittest.main()
