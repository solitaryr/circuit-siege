# Copyright (c) 2026 Galen Johnson
# SPDX-License-Identifier: MIT
"""Demo mode, rendering every screen, and audio synthesis."""
import unittest

from _support import gfx, key, new_game, pygame, run
from circuitsiege import audio
from circuitsiege.tables import DEMO_IDLE, DEMO_LENGTH


class DemoTests(unittest.TestCase):
    def setUp(self):
        self.g = new_game()

    def test_starts_after_idle_and_input_returns_to_title(self):
        g = self.g
        run(g, DEMO_IDLE - 1)
        self.assertFalse(g.demo)
        run(g, 1.5)
        self.assertTrue(g.demo and g.state == 'play')
        key(g, pygame.K_RETURN)
        self.assertEqual((g.demo, g.state), (False, 'title'))       # Enter swallowed, no game started

    def test_ends_by_itself_and_never_touches_the_high_score(self):
        g = self.g
        g.title_idle = DEMO_IDLE
        g.frame(1 / 60)
        g.player.inv = 1e9
        for _ in range(int(DEMO_LENGTH * 60) + 30):
            g.player.inv = 1e9
            g.frame(1 / 60)
        self.assertEqual((g.demo, g.state, g.hi), (False, 'title', 0))

    def test_pilot_plays(self):
        g = self.g
        g.title_idle = DEMO_IDLE
        shots = 0
        for _ in range(20 * 60):
            g.player.inv = 1e9
            g.frame(1 / 60)
            shots += any(b.owner == 'p' for b in g.bullets)
        self.assertGreater(shots, 0)


class RenderTests(unittest.TestCase):
    def test_every_screen_renders_at_two_scales(self):
        for scale in (1, 2):
            g = new_game(scale=scale)
            g.render()
            g.new_game()
            run(g, 1)
            for menu in ('help', 'options', 'keys'):
                g.menu = menu
                for page in range(3):
                    g.help_page = page
                    g.render()
            g.menu, g.state = None, 'gameover'
            g.render()
            self.assertEqual(g.cv.get_size(), (696 * scale, 604 * scale))

    def test_canvas_and_boards_have_no_alpha_channel(self):
        g = new_game()
        self.assertEqual(g.cv.get_masks()[3], 0)
        self.assertTrue(all(b.get_masks()[3] == 0 for b in g.boards))
        gfx.set_scale(1)


class AudioTests(unittest.TestCase):
    def test_sound_effects_and_music_loops(self):
        a = audio.Audio()
        if a.ok:
            self.assertIn('shoot', a.sfx)
        loop = audio.render_music('play', 120, False)
        self.assertAlmostEqual(len(loop) / audio.SR, 256 * 60 / 120 / 4, delta=0.01)   # 16 bars


if __name__ == '__main__':
    unittest.main()
