# Copyright (c) 2026 Galen Johnson
# SPDX-License-Identifier: MIT
"""Bonuses and hazards."""
import unittest

from _support import Obj, key, new_game, place_enemy, player_shots, pygame, run, start_playing
from circuitsiege.grid import CX, CY, sx, sy


def give(g, kind):
    g.apply_item(Obj(kind=kind, gx=g.player.gx, gy=g.player.gy))


class PickupTests(unittest.TestCase):
    def setUp(self):
        self.g = start_playing(new_game(), wave=3)
        self.g.player.inv = 0

    def test_shield_absorbs_bolts_and_rams(self):
        g = self.g
        give(g, 'shield')
        p = g.player
        g.bullets.append(Obj(gx=p.gx + 0.3, gy=p.gy, dx=-1, dy=0, speed=0, owner='e', fast=False, color=(255, 0, 0), dead=False))
        place_enemy(g, 1, gx=p.gx, gy=p.gy)
        run(g, 0.2)
        self.assertEqual(g.state, 'play')
        self.assertFalse(any(b.owner == 'e' for b in g.bullets))

    def test_rapid_fires_without_using_charge(self):
        g = self.g
        g.player.gx, g.player.gy = 2.0, 2.0                 # away from the recharge core
        give(g, 'rapid')
        ammo = g.player.ammo
        g.fire_dirs.append('right')                         # long way across, so several shots are in flight
        run(g, 0.3)
        self.assertGreater(len(player_shots(g)), 1)
        self.assertEqual(g.player.ammo, ammo)

    def test_freeze_stops_intruders(self):
        g = self.g
        e = place_enemy(g, 1)
        e.speed = 3
        give(g, 'freeze')
        before = (e.gx, e.gy)
        run(g, 0.5)
        self.assertEqual((e.gx, e.gy), before)

    def test_emp_hits_every_intruder_and_clears_bolts(self):
        g = self.g
        for x in (1, 3, 8):
            place_enemy(g, 1, gx=x)
        g.bullets.append(Obj(gx=5, gy=5, dx=1, dy=0, speed=0, owner='e', fast=False, color=(255, 0, 0), dead=False))
        give(g, 'emp')
        self.assertEqual(g.enemies, [])
        self.assertFalse(any(b.owner == 'e' for b in g.bullets))

    def test_drain_halves_charge(self):
        g = self.g
        g.player.ammo = 31
        give(g, 'drain')
        self.assertEqual(g.player.ammo, 15)

    def test_slug_halves_speed(self):
        g = self.g
        give(g, 'slug')
        g.held.append('right')
        run(g, 0.5)
        self.assertAlmostEqual(g.player.gx - CX, 4.2 * 0.5 * 0.5, delta=0.1)

    def test_lockout_disables_the_core(self):
        g = self.g
        give(g, 'lockout')
        g.player.gx, g.player.gy, g.player.ammo = float(CX), float(CY), 1
        run(g, 0.1)
        self.assertEqual(g.player.ammo, 1)

    def test_shooting_a_hazard_destroys_it_but_shots_pass_over_bonuses(self):
        g = self.g
        g.items = [Obj(kind='drain', gx=2, gy=CY, t=8.0), Obj(kind='data', gx=8, gy=CY, t=8.0)]
        g.fire_dirs.append('left')
        run(g, 0.6)
        g.fire_dirs = ['right']
        run(g, 0.6)
        self.assertEqual([i.kind for i in g.items], ['data'])

    def test_twin_fires_a_backwards_pair_for_one_charge(self):
        g = self.g
        g.player.gx, g.player.gy = 2.0, 2.0                 # away from the recharge core
        give(g, 'twin')
        ammo = g.player.ammo
        g.fire_tap, g.fire_tap_t = 'up', 0.3
        run(g, 1 / 60)
        self.assertEqual(sorted(player_shots(g)), [(0, -1), (0, 1)])
        self.assertEqual(g.player.ammo, ammo - 1)
        self.assertEqual(g.shot_limit(), 6)
        give(g, 'rapid')
        self.assertEqual(g.shot_limit(), 12)

    def test_swarm_adds_two_glitches_outside_the_wave_count(self):
        g = self.g
        spawned = g.wave_info.spawned
        give(g, 'swarm')
        self.assertEqual([e.type for e in g.enemies], ['glitch', 'glitch'])
        self.assertEqual(g.wave_info.spawned, spawned)

    def test_blackout_darkens_the_board_except_around_the_drone(self):
        g = self.g
        g.player.gx, g.player.gy = 2.0, 2.0
        g.render()
        far_before = sum(g.cv.get_at((560, 480))[:3])
        give(g, 'blackout')
        g.render()
        near = sum(g.cv.get_at((sx(2) + 2, sy(2) + 2))[:3])
        far = sum(g.cv.get_at((560, 480))[:3])
        self.assertLess(far, max(8, far_before // 4))       # board far from the drone goes dark
        self.assertGreater(near, far)                         # the drone's surroundings stay lit
        run(g, 6.2)
        self.assertNotIn('blackout', g.fx)

    def test_mines_drop_arm_and_blast_nearby_intruders(self):
        g = self.g
        key(g, pygame.K_e)                                   # no mines yet: nothing happens
        self.assertEqual(g.mines, [])
        give(g, 'mines')
        self.assertEqual(g.mine_stock, 3)
        g.player.gx, g.player.gy = 2.0, 2.0
        key(g, pygame.K_e)
        key(g, pygame.K_e)                                   # same spot: no stacking
        self.assertEqual((len(g.mines), g.mine_stock), (1, 2))
        g.player.gx = 1.0                                    # step off, but stay inside the blast radius
        place_enemy(g, 1, gx=2, gy=2)                        # touches it before it arms
        run(g, 0.1)
        self.assertEqual(len(g.mines), 1)
        g.enemies = []
        run(g, 0.6)                                          # now armed
        near = place_enemy(g, 1, cycle=2, gx=3, gy=2)        # one cell away, 2 hits: destroyed
        tough = place_enemy(g, 4, cycle=3, gx=2, gy=3)       # 3 hits: dented to 1
        far = place_enemy(g, 1, gx=8, gy=8)
        place_enemy(g, 1, gx=2, gy=2)                        # sets it off
        run(g, 1 / 60)
        self.assertEqual(g.mines, [])
        self.assertNotIn(near, g.enemies)
        self.assertEqual(tough.hp, 1)
        self.assertIn(far, g.enemies)
        self.assertEqual(g.state, 'play')                    # the drone is never hurt

    def test_phased_spectre_floats_over_a_mine(self):
        g = self.g
        give(g, 'mines')
        g.player.gx, g.player.gy = 2.0, 2.0
        g.drop_mine()
        run(g, 0.6)
        sp = place_enemy(g, 2, gx=2, gy=2)
        sp.phase_t, sp.phased = 2.5, True
        run(g, 1 / 60)
        self.assertEqual(len(g.mines), 1)

    def test_mine_stock_survives_losing_a_drone(self):
        g = self.g
        give(g, 'mines')
        g.lives = 2
        g.kill_player()
        run(g, 2.5)
        self.assertEqual((g.state, g.mine_stock), ('play', 3))

    def test_a_shot_hazard_takes_effect_from_any_distance(self):
        g = self.g
        g.wave_info.layers = 0
        g.item_timer = 1e9
        for kind in ('drain', 'slug', 'frenzy', 'lockout', 'swarm', 'blackout'):
            g.enemies, g.bullets, g.fx, g.player.fx = [], [], {}, {}
            g.player.gx, g.player.gy, g.player.ammo, g.player.fire_cd = 2.0, float(CY), 30, 0
            g.items = [Obj(kind=kind, gx=6, gy=CY, t=8.0)]          # four cells away
            g.fire_tap, g.fire_tap_t = 'right', 0.3
            run(g, 0.3)
            self.assertEqual(g.items, [], kind)
            if kind == 'drain':
                self.assertEqual(g.player.ammo, 14, kind)            # 30 - 1 shot = 29, halved
            elif kind == 'swarm':
                self.assertEqual([e.type for e in g.enemies], ['glitch', 'glitch'], kind)
            else:                                                     # SLUG is the shooter's own effect
                self.assertIn(kind, g.player.fx if kind == 'slug' else g.fx, kind)

    def test_intruders_and_their_bolts_destroy_bonuses_but_not_hazards(self):
        g = self.g
        g.player.gx, g.player.gy = 9.0, 7.0                  # well away from everything
        g.items = [Obj(kind='data', gx=2, gy=2, t=8.0), Obj(kind='drain', gx=4, gy=2, t=8.0), Obj(kind='rapid', gx=7, gy=2, t=8.0)]
        place_enemy(g, 1, gx=2, gy=2)                         # sits on the Data bonus
        place_enemy(g, 1, gx=4, gy=2)                         # sits on the Drain hazard
        g.bullets.append(Obj(gx=6.2, gy=2.0, dx=1, dy=0, speed=0, owner='e', fast=False, color=(255, 0, 0), dead=False))
        g.bullets[-1].gx = 7.0                                # an enemy bolt reaching the Rapid bonus
        score, fx = g.score, dict(g.fx)
        run(g, 1 / 60)
        self.assertEqual([i.kind for i in g.items], ['drain'])
        self.assertFalse(any(b.owner == 'e' for b in g.bullets))   # the bolt was used up
        self.assertEqual((g.score, g.fx), (score, fx))              # no bonus effects happened

    def test_option_lets_bonuses_survive_intruders(self):
        g = self.g
        g.cfg['foesTakeBonuses'] = False
        g.player.gx, g.player.gy = 9.0, 7.0
        g.items = [Obj(kind='data', gx=2, gy=2, t=8.0), Obj(kind='rapid', gx=7, gy=2, t=8.0)]
        place_enemy(g, 1, gx=2, gy=2)
        g.bullets.append(Obj(gx=7.0, gy=2.0, dx=1, dy=0, speed=0, owner='e', fast=False, color=(255, 0, 0), dead=False))
        run(g, 1 / 60)
        self.assertEqual(sorted(i.kind for i in g.items), ['data', 'rapid'])
        self.assertTrue(any(b.owner == 'e' for b in g.bullets))   # the bolt passes over

    def test_timed_effects_end_with_the_drone(self):
        g = self.g
        give(g, 'shield')
        give(g, 'slug')
        give(g, 'frenzy')
        del g.player.fx['shield']
        g.kill_player()
        self.assertEqual((g.fx, g.player.fx), ({}, {}))


if __name__ == '__main__':
    unittest.main()
