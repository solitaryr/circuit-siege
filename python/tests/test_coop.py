# Copyright (c) 2026 Galen Johnson
# SPDX-License-Identifier: MIT
"""Two-player co-op: setup screen, devices, cores, scoring, per-player effects, friendly fire,
respawns and the co-op high score table."""
import json
import unittest

from _support import Obj, key, new_game, place_enemy, pygame, run, settings
from circuitsiege.tables import RESPAWN_T
from test_pads_settings import FakeJoy


def start_coop(g, p1='kb', p2='cpu'):
    """A co-op game with the given devices, banner skipped, spawns stopped, both drones safe."""
    g.cfg['setup'] = [dict(dev=p1, icon=0, color=0), dict(dev=p2, icon=1, color=1)]
    g.new_game(two=True)
    g.banner = None
    g.wave_info.timer = 1e9
    g.wave_info.layers = 0
    g.item_timer = 1e9
    for p in g.players:
        p.inv = 1e9
    return g


def shot(g, by, gx, gy, dx=1, dy=0):
    g.bullets.append(Obj(gx=float(gx), gy=float(gy), dx=dx, dy=dy, speed=14, owner='p', by=by, color=(255, 255, 255), dead=False))


class SetupScreenTests(unittest.TestCase):
    def test_two_opens_setup_and_choices_never_clash(self):
        g = new_game()
        key(g, pygame.K_2)
        self.assertEqual(g.menu, 'setup')
        su = g.cfg['setup']
        su[0]['dev'], su[1]['dev'] = 'kb', 'cpu'
        g.setup_idx = g.SETUP.index('P2 CONTROLS')
        for _ in range(12):                                   # cycle P2 all the way round: never the keyboard
            key(g, pygame.K_RIGHT)
            self.assertNotEqual(su[1]['dev'], 'kb')
        g.setup_idx = g.SETUP.index('P1 ICON')
        for _ in range(8):
            key(g, pygame.K_RIGHT)
            self.assertNotEqual(su[0]['icon'], su[1]['icon'])
        g.setup_idx = g.SETUP.index('P1 COLOR')
        for _ in range(8):
            key(g, pygame.K_LEFT)
            self.assertNotEqual(su[0]['color'], su[1]['color'])
        g.render()                                            # the setup screen draws
        self.assertEqual(settings.load_config()['setup'], su)  # saved as you go
        key(g, pygame.K_ESCAPE)
        self.assertIsNone(g.menu)

    def test_solo_player_picks_an_icon_in_options(self):
        g = new_game()
        self.assertEqual(g.cfg['setup'][0]['icon'], 0)        # HEX by default
        key(g, pygame.K_o)
        g.opt_idx = g.OPTIONS.index('DRONE ICON')
        key(g, pygame.K_RIGHT)                                # DART: player 2's icon, so player 2 steps aside
        su = g.cfg['setup']
        self.assertEqual(su[0]['icon'], 1)
        self.assertNotEqual(su[1]['icon'], 1)
        g.opt_idx = g.OPTIONS.index('DRONE COLOR')
        key(g, pygame.K_RIGHT)                                # GOLD: player 2's colour, so player 2 steps aside
        self.assertEqual(su[0]['color'], 1)
        self.assertNotEqual(su[1]['color'], 1)
        g.render()
        key(g, pygame.K_ESCAPE)
        g.new_game()
        self.assertEqual((g.player.icon, g.player.color), (1, 1))
        self.assertEqual(settings.load_config()['setup'][0]['icon'], 1)

    def test_start_needs_connected_gamepads(self):
        g = new_game()
        key(g, pygame.K_2)
        g.cfg['setup'][1]['dev'] = 'pad1'
        g.setup_idx = g.SETUP.index('START GAME')
        key(g, pygame.K_RETURN)
        self.assertEqual((g.state, g.menu), ('title', 'setup'))
        self.assertIn('GAMEPAD 1 is not connected', g.setup_msg)
        g.cfg['setup'][1]['dev'] = 'cpu'
        key(g, pygame.K_RETURN)
        self.assertEqual((g.state, g.coop, [p.dev for p in g.players]), ('play', True, ['kb', 'cpu']))

    def test_two_cores_in_coop_one_in_solo(self):
        g = start_coop(new_game())
        self.assertEqual([(c.gx, c.gy) for c in g.cores], [(3.0, 4.0), (7.0, 4.0)])
        self.assertEqual([(p.gx, p.gy) for p in g.players], [(3.0, 4.0), (7.0, 4.0)])
        g.new_game()
        self.assertEqual((len(g.cores), len(g.players)), (1, 1))

    def test_bad_saved_setup_is_rejected_or_repaired(self):
        with open(settings.CONFIG_FILE, 'w') as f:
            json.dump({'setup': [{'dev': 'telepathy', 'icon': 0, 'color': 0}, {'dev': 'cpu', 'icon': 1, 'color': 1}]}, f)
        self.assertEqual(settings.load_config()['setup'][0]['dev'], 'kb')
        with open(settings.CONFIG_FILE, 'w') as f:
            json.dump({'setup': [{'dev': 'pad1', 'icon': 2, 'color': 3}, {'dev': 'pad1', 'icon': 2, 'color': 3}]}, f)
        su = settings.load_config()['setup']
        self.assertNotEqual(su[0]['dev'], su[1]['dev'])
        self.assertNotEqual(su[0]['icon'], su[1]['icon'])
        self.assertNotEqual(su[0]['color'], su[1]['color'])


class CoopPlayTests(unittest.TestCase):
    def setUp(self):
        self.g = start_coop(new_game(), 'kb', 'pad1')         # pad 1 not plugged in: P2 stands still

    def test_keyboard_drives_only_its_player(self):
        g = self.g
        x1, x2 = g.players[0].gx, g.players[1].gx
        key(g, pygame.K_LEFT)
        run(g, 0.3)
        self.assertLess(g.players[0].gx, x1)
        self.assertEqual(g.players[1].gx, x2)
        g.players[0].mine_stock = g.players[1].mine_stock = 1
        key(g, pygame.K_e)
        self.assertEqual([m.by for m in g.mines], [0])

    def test_points_go_to_the_shooter_and_extra_drones_are_per_player(self):
        g = self.g
        e = place_enemy(g, 1, gx=9, gy=2)
        shot(g, 1, 8, 2)
        run(g, 0.1)
        self.assertNotIn(e, g.enemies)
        self.assertEqual((g.players[0].score, g.players[1].score), (0, 100))
        g.players[1].score, lives = 9990, g.players[1].lives
        g.add_score(20, p=g.players[1])
        self.assertEqual((g.players[1].lives, g.players[0].lives), (lives + 1, g.cfg['startDrones']))

    def test_personal_and_board_wide_pickups(self):
        g = self.g
        p1, p2 = g.players
        g.apply_item(Obj(kind='shield', gx=0, gy=0), p2)
        g.apply_item(Obj(kind='mines', gx=0, gy=0), p2)
        g.apply_item(Obj(kind='freeze', gx=0, gy=0), p1)
        g.apply_item(Obj(kind='lockout', gx=0, gy=0), p1)
        self.assertEqual((list(p1.fx), list(p2.fx), p1.mine_stock, p2.mine_stock), ([], ['shield'], 0, 3))
        self.assertIn('freeze', g.fx)
        self.assertEqual([c.ready for c in g.cores], [False, False])

    def test_misfire_only_spawns_in_coop(self):
        g = self.g
        g.items = []
        for _ in range(400):
            g.spawn_item()
            g.items = g.items[-1:]
            if g.items[-1].kind == 'misfire':
                break
        self.assertEqual(g.items[-1].kind, 'misfire')
        g.new_game()
        kinds = set()
        for _ in range(400):
            g.items = []
            g.spawn_item()
            kinds |= {i.kind for i in g.items}
        self.assertNotIn('misfire', kinds)


class FriendlyFireTests(unittest.TestCase):
    def setUp(self):
        self.g = start_coop(new_game(), 'kb', 'pad1')
        p1, p2 = self.g.players
        p1.gx, p1.gy, p2.gx, p2.gy = 2.0, 6.0, 5.0, 6.0
        p2.inv = 0

    def fire_at_p2(self):
        shot(self.g, 0, 2.3, 6)
        run(self.g, 0.3)

    def test_off_by_default_shots_pass_through(self):
        self.fire_at_p2()
        self.assertFalse(self.g.players[1].dead)

    def test_kill_and_shield(self):
        g = self.g
        g.cfg['friendlyFire'] = True
        g.players[1].fx['shield'] = 5.0
        self.fire_at_p2()
        self.assertFalse(g.players[1].dead)                   # the shield blocks it
        del g.players[1].fx['shield']
        lives = g.players[1].lives
        self.fire_at_p2()
        self.assertEqual((g.players[1].dead, g.players[1].lives, g.state), (True, lives - 1, 'play'))

    def test_stun_effect(self):
        g = self.g
        g.cfg.update(friendlyFire=True, ffEffect='stun')
        self.fire_at_p2()
        self.assertFalse(g.players[1].dead)
        self.assertIn('stun', g.players[1].fx)

    def test_misfire_turns_it_on_for_five_seconds(self):
        g = self.g
        g.apply_item(Obj(kind='misfire', gx=0, gy=0), g.players[0])
        self.assertTrue(g.ff_on())
        self.fire_at_p2()
        self.assertTrue(g.players[1].dead)
        run(g, 5)
        self.assertFalse(g.ff_on())


class CoopDeathTests(unittest.TestCase):
    def test_respawn_at_own_core_and_game_over_when_both_are_out(self):
        g = start_coop(new_game(), 'kb', 'pad1')
        p1, p2 = g.players
        p2.gx, p2.gy, p2.inv = 9.0, 1.0, 0
        g.kill_player(p2)
        self.assertEqual((g.state, p2.dead), ('play', True))  # the board plays on
        run(g, RESPAWN_T + 0.1)
        self.assertEqual((p2.dead, p2.gx, p2.gy), (False, 7.0, 4.0))
        p1.score, p2.score = 3000, 2500
        for p in g.players:
            p.lives, p.inv = 1, 0
            g.kill_player(p)
        self.assertEqual(g.state, 'dying')
        run(g, RESPAWN_T + 0.1)
        self.assertEqual(g.state, 'initials')
        for k in (pygame.K_a, pygame.K_c, pygame.K_e, pygame.K_RETURN):   # player 1
            key(g, k)
        self.assertEqual(g.state, 'initials')
        for k in (pygame.K_z, pygame.K_o, pygame.K_e, pygame.K_RETURN):   # player 2
            key(g, k)
        self.assertEqual((g.state, g.menu, g.scores_view), ('gameover', 'scores', 'coop'))
        self.assertEqual(g.cfg['coopScores'][0], {'a': 'ACE', 'b': 'ZOE', 's': 5500, 'w': 1, 'm': 'N'})
        self.assertEqual(g.cfg['scores'], [])                 # the solo table is untouched
        g.render()

    def test_computer_partner_is_cpu_in_the_table(self):
        g = start_coop(new_game(), 'kb', 'cpu')
        g.cfg['friendlyFire'] = True
        for p in g.players:
            p.lives, p.inv, p.score = 1, 0, 1000
        g.kill_player(g.players[1])
        g.kill_player(g.players[0])
        run(g, RESPAWN_T + 0.1)
        key(g, pygame.K_RETURN)
        self.assertEqual(g.cfg['coopScores'][0]['b'], 'CPU')
        self.assertEqual(g.cfg['coopScores'][0]['m'], 'NF')

    def test_scores_screen_switches_tables(self):
        g = new_game()
        g.cfg['coopScores'] = [{'a': 'ACE', 'b': 'CPU', 's': 900, 'w': 2, 'm': 'N'}]
        g.menu = 'scores'
        key(g, pygame.K_RIGHT)
        self.assertEqual((g.menu, g.scores_view), ('scores', 'coop'))
        g.render()
        key(g, pygame.K_RETURN)
        self.assertIsNone(g.menu)

    def test_saved_coop_table_is_validated(self):
        with open(settings.CONFIG_FILE, 'w') as f:
            json.dump({'coopScores': [{'a': 'ACE', 'b': 'CPU', 's': 50, 'w': 1, 'm': 'HF'},
                                      {'a': '<b>', 'b': 'CPU', 's': 99}, {'a': 'ACE', 'b': 'BOB', 's': -1}, 'junk']}, f)
        self.assertEqual(settings.load_config()['coopScores'], [{'a': 'ACE', 'b': 'CPU', 's': 50, 'w': 1, 'm': 'HF'}])


class CoopGamepadAndCpuTests(unittest.TestCase):
    def test_each_gamepad_drives_its_own_player(self):
        g = new_game()
        j1, j2 = FakeJoy(), FakeJoy()
        j1.buttons = j2.buttons = {}
        g.pads.devices = [Obj(kind='joy', dev=j1, name='A', rest=None), Obj(kind='joy', dev=j2, name='B', rest=None)]
        start_coop(g, 'pad1', 'pad2')
        run(g, 0.05)                                          # learn the resting state
        x1, x2 = g.players[0].gx, g.players[1].gx
        j2.axes[0] = -0.9                                     # pad 2: left stick left
        run(g, 0.3)
        self.assertEqual(g.players[0].gx, x1)
        self.assertLess(g.players[1].gx, x2)

    def test_computer_partner_plays_and_whole_coop_game_renders(self):
        g = start_coop(new_game(), 'cpu', 'cpu')             # (the setup screen never allows this; fine for a soak)
        for p in g.players:
            p.inv, p.lives = 0, 50
        g.wave_info.timer = 1.0
        g.item_timer = 3.0
        moved = False
        for _ in range(60 * 40):
            g.frame(1 / 60)
            moved = moved or g.players[1].gx != 7.0
        self.assertTrue(moved)
        self.assertGreater(g.team_score(), 0)
        self.assertEqual(g.state, 'play')


if __name__ == '__main__':
    unittest.main()
