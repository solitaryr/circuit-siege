# Copyright (c) 2026 Galen Johnson
# SPDX-License-Identifier: MIT
"""Gamepad robustness and the settings file."""
import json
import unittest

from _support import Obj, new_game, player_shots, run, settings, start_playing


class FakeJoy:
    """Generic joystick: axis 3 rests at -1 (would read as right stick LEFT), button 3 (Y) stuck down."""

    def __init__(self):
        self.axes = [0.0, 0.0, -1.0, -1.0, 0.0, -1.0]
        self.buttons = {3: 1}

    def get_numaxes(self):
        return len(self.axes)

    def get_axis(self, i):
        return self.axes[i]

    def get_numbuttons(self):
        return 11

    def get_button(self, i):
        return self.buttons.get(i, 0)

    def get_numhats(self):
        return 1

    def get_hat(self, i):
        return (0, 0)


class PadTests(unittest.TestCase):
    def setUp(self):
        self.g = start_playing(new_game())
        self.joy = FakeJoy()
        self.g.pads.devices = [Obj(kind='joy', dev=self.joy, name='Fake', rest=None)]

    def test_stuck_inputs_never_fire_on_their_own(self):
        run(self.g, 1.0)
        self.assertEqual(player_shots(self.g), [])
        self.assertFalse(self.g.pad.last_used)

    def test_a_real_push_takes_over(self):
        g = self.g
        run(g, 0.1)
        self.joy.axes[4] = -0.9                            # right stick up (calibrated axis)
        run(g, 0.1)
        self.assertIn((0, -1), player_shots(g))


class SettingsTests(unittest.TestCase):
    def test_bad_saved_values_fall_back_to_defaults(self):
        with open(settings.CONFIG_FILE, 'w') as f:
            json.dump({'fireMode': 'sideways', 'music': 99, 'sound': 'yes',
                       'keys': {'fireUp': ['p', 't'], 'left': 'nope'}}, f)
        cfg = settings.load_config()
        self.assertEqual((cfg['fireMode'], cfg['music']), ('omni', 2))
        self.assertEqual(cfg['keys']['fireUp'], [None, 't'])          # reserved key dropped
        self.assertEqual(cfg['keys']['left'], settings.DEFAULT_KEYS['left'])

    def test_new_default_key_never_clashes_with_a_saved_binding(self):
        with open(settings.CONFIG_FILE, 'w') as f:
            json.dump({'keys': {'fireRight': ['e', None]}}, f)     # E saved before DROP MINE existed
        cfg = settings.load_config()
        self.assertEqual(cfg['keys']['fireRight'], ['e', None])
        self.assertEqual(cfg['keys']['mine'], [None, None])

    def test_gamepad_drops_mines_rb_in_omni_x_in_facing(self):
        g = start_playing(new_game())
        joy = FakeJoy()
        joy.buttons = {}
        g.pads.devices = [Obj(kind='joy', dev=joy, name='Fake', rest=None)]
        g.mine_stock = 2
        run(g, 0.1)
        joy.buttons = {5: 1}                                  # RB
        run(g, 0.05)
        joy.buttons = {}
        g.player.gx = 7.0
        g.cfg['fireMode'] = 'facing'
        run(g, 0.05)
        joy.buttons = {2: 1}                                  # X
        run(g, 0.05)
        self.assertEqual((len(g.mines), g.mine_stock), (2, 0))

    def test_save_and_load_round_trip(self):
        g = new_game()
        g.cfg['fireMode'], g.hi = 'facing', 4321
        g.save()
        cfg = settings.load_config()
        self.assertEqual((cfg['fireMode'], cfg['hi']), ('facing', 4321))


if __name__ == '__main__':
    unittest.main()
