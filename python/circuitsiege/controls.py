# Copyright (c) 2026 Galen Johnson
# SPDX-License-Identifier: MIT
"""Keyboard, menu, options, key-remapping and gamepad handling."""

import pygame

from .util import dbg, DEBUG_INPUT, Obj
from .tables import DEVICES, GAMEPLAY_DEFAULTS, LOOK_COLORS, LOOK_ICONS, MUSIC_LEVELS, MUSIC_NAMES, TAP_MEMORY
from .settings import ACTION_LABEL, ACTIONS, DEFAULT_KEYS, FIRE_ACT, FIRE_IDS, fix_setup, key_name, MOVE_ACT, MOVE_IDS, RESERVED
from .pads import NAV_CODE, stick_dir


class InputMixin:
    """Keyboard, menu, options, key-remapping and gamepad handling."""

    # ---------------- keyboard / virtual key handling ----------------
    def open_menu(self, m):
        self.menu, self.opt_idx, self.help_page = m, 0, 0
        if self.state in ('play', 'dying'):
            self.paused = True

    OPTIONS = ['FIRE MODE', 'CONTROLS', 'GAMEPLAY', 'DRONE ICON', 'DRONE COLOR', 'MUSIC', 'SOUND FX', 'HIGH SCORES', 'QUIT GAME', 'BACK']
    GAMEPLAY = ['DIFFICULTY', 'STARTING DRONES', 'MINE LAYER', 'SHOT HAZARDS', 'FOES TAKE BONUSES',
                'FRIENDLY FIRE', 'FRIENDLY FIRE EFFECT', 'SCREEN SHAKE', 'REDUCE FLASHING', 'DEMO MODE',
                'RESET TO DEFAULTS', 'BACK']
    SETUP = ['P1 CONTROLS', 'P1 ICON', 'P1 COLOR', 'P2 CONTROLS', 'P2 ICON', 'P2 COLOR', 'START GAME', 'BACK']
    NO_LEFT_RIGHT = ('BACK', 'QUIT GAME', 'HIGH SCORES', 'RESET TO DEFAULTS', 'START GAME')   # activated with Enter only

    # ---------------- two-player setup screen ----------------
    @staticmethod
    def dev_name(d):
        return {'kb': 'KEYBOARD', 'cpu': 'COMPUTER', 'solo': 'ANY'}.get(d) or 'GAMEPAD ' + d[3:]

    def pad_live(self, d):
        return d.startswith('pad') and int(d[3]) - 1 < len(self.pads.devices)

    def dev_desc(self, i):
        d = self.cfg['setup'][i]['dev']
        if d == 'kb':
            fire = self.group_name(FIRE_IDS) if self.cfg['fireMode'] == 'omni' else self.act_name('fire')
            return f'Keyboard: {self.group_name(MOVE_IDS)} move, {fire} fire, {self.act_name("mine")} mine.'
        if d == 'cpu':
            return 'The computer flies this drone.'
        return f'{self.dev_name(d)} is connected.' if self.pad_live(d) else f'{self.dev_name(d)} is not connected: plug it in.'

    def cycle_dev(self, i, d):
        """Step player i's device, skipping the other player's."""
        su, other = self.cfg['setup'][i], self.cfg['setup'][1 - i]['dev']
        k = DEVICES.index(su['dev'])
        for _ in range(len(DEVICES)):
            k = (k + (-1 if d < 0 else 1)) % len(DEVICES)
            if DEVICES[k] != other:
                su['dev'] = DEVICES[k]
                break
        self.setup_msg = None

    def cycle_look(self, i, field, n, d):
        su, other = self.cfg['setup'][i], self.cfg['setup'][1 - i][field]
        su[field] = (su[field] + (-1 if d < 0 else 1)) % n
        while su[field] == other:
            su[field] = (su[field] + (-1 if d < 0 else 1)) % n

    def setup_problem(self):
        for i, su in enumerate(self.cfg['setup']):
            if su['dev'].startswith('pad') and not self.pad_live(su['dev']):
                return f'P{i + 1}: {self.dev_name(su["dev"])} is not connected.'
        return None

    def open_setup(self):
        fix_setup(self.cfg['setup'])
        self.menu, self.setup_idx, self.setup_msg = 'setup', 0, None

    def start_coop(self):
        self.setup_msg = self.setup_problem()
        if self.setup_msg:
            self.audio.play('empty')
            return
        self.menu = None
        self.new_game(two=True)

    @staticmethod
    def _on_off(b):
        return '< ON >' if b else '< OFF >'

    def option_value(self, label):
        c = self.cfg
        return {
            'FIRE MODE': f'< OMNI: {self.group_name(FIRE_IDS)} >' if c['fireMode'] == 'omni' else f'< FACING: {self.act_name("fire")} >',
            'CONTROLS': 'CONFIGURE >',
            'GAMEPLAY': 'ADJUST >',
            'DRONE ICON': f"< {LOOK_ICONS[c['setup'][0]['icon']]} >",
            'DRONE COLOR': f"< {LOOK_COLORS[c['setup'][0]['color']][0]} >",
            'MUSIC': f'< {MUSIC_NAMES[c["music"]]} >',
            'SOUND FX': self._on_off(c['sound']),
            'HIGH SCORES': 'VIEW >',
            'QUIT GAME': 'ENTER >',
            'DIFFICULTY': f"< {c['difficulty'].upper()} >",
            'STARTING DRONES': f"< {c['startDrones']} >",
            'MINE LAYER': self._on_off(c['mineLayer']),
            'SHOT HAZARDS': '< TRIGGER >' if c['shotHazards'] == 'trigger' else '< DESTROY +25 >',
            'FOES TAKE BONUSES': self._on_off(c['foesTakeBonuses']),
            'FRIENDLY FIRE': self._on_off(c['friendlyFire']),
            'FRIENDLY FIRE EFFECT': '< KILL >' if c['ffEffect'] == 'kill' else '< STUN >',
            'P1 CONTROLS': f"< {self.dev_name(c['setup'][0]['dev'])} >",
            'P2 CONTROLS': f"< {self.dev_name(c['setup'][1]['dev'])} >",
            'P1 ICON': f"< {LOOK_ICONS[c['setup'][0]['icon']]} >",
            'P2 ICON': f"< {LOOK_ICONS[c['setup'][1]['icon']]} >",
            'P1 COLOR': f"< {LOOK_COLORS[c['setup'][0]['color']][0]} >",
            'P2 COLOR': f"< {LOOK_COLORS[c['setup'][1]['color']][0]} >",
            'START GAME': 'ENTER >',
            'SCREEN SHAKE': self._on_off(c['shake']),
            'REDUCE FLASHING': self._on_off(c['reduceFlashing']),
            'DEMO MODE': self._on_off(c['demoMode']),
        }.get(label, '')

    def option_desc(self, label):
        c = self.cfg
        return {
            'FIRE MODE': 'Fire up/left/down/right with their own keys, independent of movement.' if c['fireMode'] == 'omni'
                         else f'{self.act_name("fire")} shoots the way you face. Hold {self.act_name("strafe")} to strafe.',
            'CONTROLS': 'Assign keys for movement and firing directions.',
            'GAMEPLAY': f"{c['difficulty'].upper()} · {c['startDrones']} drones · Mine Layer {'on' if c['mineLayer'] else 'off'} · more",
            'DRONE ICON': "Your drone's shape (also player 1's in co-op).",
            'DRONE COLOR': "Drone, shot and core colour (P1's in co-op).",
            'MUSIC': 'Background music volume. N toggles music in-game.',
            'SOUND FX': 'Synthesized sound effects. M toggles this in-game.',
            'HIGH SCORES': 'The top 10 solo and co-op scores with initials.',
            'QUIT GAME': 'Close Circuit Siege (settings and high scores are saved).',
            'DIFFICULTY': {'easy': 'Slower intruders; slower, less frequent bolts.', 'normal': 'The standard game.',
                           'hard': 'Faster intruders; faster, more frequent bolts.'}[c['difficulty']],
            'STARTING DRONES': 'Drones at the start of a game, and after Continue.',
            'MINE LAYER': 'One Mine Layer warps in each wave from wave 2.' if c['mineLayer'] else 'No Mine Layers.',
            'SHOT HAZARDS': 'Shooting a hazard sets it off, as if touched.' if c['shotHazards'] == 'trigger'
                            else 'Shooting a hazard destroys it safely for 25 points.',
            'FOES TAKE BONUSES': 'Intruders and their bolts destroy bonuses they touch.' if c['foesTakeBonuses']
                                 else 'Bonuses are safe: intruders and bolts pass over them.',
            'FRIENDLY FIRE': 'Two players: your shots hit your partner.' if c['friendlyFire']
                             else 'Two players: shots pass through your partner.',
            'FRIENDLY FIRE EFFECT': 'A friendly hit destroys the drone (shields block it).' if c['ffEffect'] == 'kill'
                                    else 'A friendly hit freezes the drone for 1 second.',
            'P1 CONTROLS': self.dev_desc(0),
            'P2 CONTROLS': self.dev_desc(1),
            'P1 ICON': 'Drone shape (the two players always differ).',
            'P2 ICON': 'Drone shape (the two players always differ).',
            'P1 COLOR': 'Drone, shot, core and score color.',
            'P2 COLOR': 'Drone, shot, core and score color.',
            'START GAME': self.setup_msg or 'Co-op: own scores and drones; play on while either has drones.',
            'SCREEN SHAKE': 'The board shakes on explosions and hits.',
            'REDUCE FLASHING': 'Blinking and flicker are held steady.' if c['reduceFlashing'] else 'Normal blinking and flicker effects.',
            'DEMO MODE': 'The game plays itself after 25 s on the title.' if c['demoMode'] else 'No self-playing demo.',
            'RESET TO DEFAULTS': 'Restore every gameplay setting above.',
        }.get(label, '')

    def option_toggle(self, label, d):
        c = self.cfg
        flip = lambda k: c.__setitem__(k, not c[k])
        if label == 'FIRE MODE':
            c['fireMode'] = 'facing' if c['fireMode'] == 'omni' else 'omni'
        elif label == 'CONTROLS' and d >= 0:
            self.menu, self.key_row, self.key_col, self.capturing, self.key_msg = 'keys', 0, 0, False, None
        elif label == 'GAMEPLAY' and d >= 0:
            self.menu, self.gp_idx = 'gameplay', 0
        elif label == 'DRONE ICON':
            su, n = c['setup'], len(LOOK_ICONS)
            su[0]['icon'] = (su[0]['icon'] + (-1 if d < 0 else 1)) % n
            if su[1]['icon'] == su[0]['icon']:     # player 2 steps aside
                self.cycle_look(1, 'icon', n, d)
        elif label == 'DRONE COLOR':
            su, n = c['setup'], len(LOOK_COLORS)
            su[0]['color'] = (su[0]['color'] + (-1 if d < 0 else 1)) % n
            if su[1]['color'] == su[0]['color']:   # player 2 steps aside
                self.cycle_look(1, 'color', n, d)
        elif label == 'MUSIC':
            n = len(MUSIC_LEVELS)
            c['music'] = (c['music'] + 1) % n if d == 0 else max(0, min(n - 1, c['music'] + d))
        elif label == 'SOUND FX':
            flip('sound')
        elif label == 'HIGH SCORES' and d == 0:
            self.menu, self.menu_t, self.score_highlight, self.scores_view = 'scores', 0.0, -1, 'solo'
        elif label == 'QUIT GAME' and d == 0:
            self.quit = True
        elif label == 'DIFFICULTY':
            order = ['normal', 'hard', 'easy']
            c['difficulty'] = order[(order.index(c['difficulty']) + (-1 if d < 0 else 1)) % 3]
        elif label == 'STARTING DRONES':
            c['startDrones'] = 5 if c['startDrones'] == 3 else 3
        elif label == 'SHOT HAZARDS':
            c['shotHazards'] = 'destroy' if c['shotHazards'] == 'trigger' else 'trigger'
        elif label in ('MINE LAYER', 'FOES TAKE BONUSES', 'FRIENDLY FIRE', 'SCREEN SHAKE', 'REDUCE FLASHING', 'DEMO MODE'):
            flip({'MINE LAYER': 'mineLayer', 'FOES TAKE BONUSES': 'foesTakeBonuses', 'FRIENDLY FIRE': 'friendlyFire',
                  'SCREEN SHAKE': 'shake', 'REDUCE FLASHING': 'reduceFlashing', 'DEMO MODE': 'demoMode'}[label])
        elif label == 'FRIENDLY FIRE EFFECT':
            c['ffEffect'] = 'stun' if c['ffEffect'] == 'kill' else 'kill'
        elif label in ('P1 CONTROLS', 'P2 CONTROLS'):
            self.cycle_dev(int(label[1]) - 1, d)
        elif label in ('P1 ICON', 'P2 ICON'):
            self.cycle_look(int(label[1]) - 1, 'icon', len(LOOK_ICONS), d)
        elif label in ('P1 COLOR', 'P2 COLOR'):
            self.cycle_look(int(label[1]) - 1, 'color', len(LOOK_COLORS), d)
        elif label == 'START GAME' and d == 0:
            self.start_coop()
        elif label == 'RESET TO DEFAULTS' and d == 0:
            c.update(GAMEPLAY_DEFAULTS)
        elif label == 'BACK':
            self.menu = 'options' if self.menu == 'gameplay' else None

    def keys_menu_key(self, code, name, d):
        rows = len(ACTIONS) + 2
        act = ACTIONS[self.key_row][0] if self.key_row < len(ACTIONS) else None
        keys = self.cfg['keys']
        if self.capturing:
            if code == 'Escape':
                self.capturing = False
                return
            if name in ('backspace', 'delete'):
                keys[act][self.key_col] = None
                self.capturing = False
                self.save()
                return
            if not name:
                return
            if name in RESERVED:
                self.key_msg = Obj(text=f'{key_name(name)} is reserved, pick another key', until=self.time + 2.5, bad=True)
                return
            self.key_msg = None
            for a in keys:
                for i in range(2):
                    if keys[a][i] == name and not (a == act and i == self.key_col):
                        keys[a][i] = None
                        self.key_msg = Obj(text=f'{key_name(name)} was removed from {ACTION_LABEL[a]}', until=self.time + 3, bad=False)
            keys[act][self.key_col] = name
            self.capturing = False
            self.save()
            self.audio.play('cancel')
            return
        if code == 'Escape':
            self.menu = 'options'
            return
        if d == 'up':
            self.key_row = (self.key_row + rows - 1) % rows
        elif d == 'down':
            self.key_row = (self.key_row + 1) % rows
        elif d in ('left', 'right') and act:
            self.key_col = 1 - self.key_col
        elif act and name in ('backspace', 'delete'):
            keys[act][self.key_col] = None
            self.save()
        elif code in ('Enter', 'Space'):
            if act:
                self.capturing, self.key_msg = True, None
            elif self.key_row == len(ACTIONS):
                self.cfg['keys'] = {k: list(v) for k, v in DEFAULT_KEYS.items()}
                self.save()
                self.audio.play('cancel')
                self.key_msg = Obj(text='Controls reset to defaults', until=self.time + 2, bad=False)
            else:
                self.menu = 'options'

    def menu_key(self, code, name, d):
        if self.menu == 'keys':
            self.keys_menu_key(code, name, d)
            return
        if self.menu == 'gameplay' and code == 'Escape':
            self.menu = 'options'
            return
        if self.menu == 'setup' and code == 'Escape':
            self.menu = None
            return
        if self.menu == 'scores':                  # LEFT/RIGHT switch solo/co-op; any other non-direction key closes
            if d in ('left', 'right'):
                self.scores_view = 'coop' if self.scores_view == 'solo' else 'solo'
                self.score_highlight, self.menu_t = -1, 0.0
                self.audio.play('cancel')
            elif not d:
                self.menu, self.score_highlight, self.menu_t = None, -1, 0.0
            return
        if code == 'Escape' or (self.menu == 'help' and code in ('KeyH', 'Enter')) or (self.menu == 'options' and code == 'KeyO'):
            self.menu = None
            return
        if self.menu == 'help':
            if d in ('left', 'right'):
                self.help_page = (self.help_page + (1 if d == 'right' else 3)) % 4
                self.audio.play('cancel')
            return
        attr = {'gameplay': 'gp_idx', 'setup': 'setup_idx', 'options': 'opt_idx'}.get(self.menu)
        if not attr:
            return
        items = {'gameplay': self.GAMEPLAY, 'setup': self.SETUP, 'options': self.OPTIONS}[self.menu]
        n = len(items)
        if d in ('up', 'down'):
            setattr(self, attr, (getattr(self, attr) + (n - 1 if d == 'up' else 1)) % n)
        elif d in ('left', 'right') or code in ('Enter', 'Space'):
            label = items[getattr(self, attr)]
            if label in self.NO_LEFT_RIGHT and d in ('left', 'right'):
                return
            self.option_toggle(label, -1 if d == 'left' else 1 if d == 'right' else 0)
            self.save()
            self.audio.play('cancel')

    def game_over_key(self, code, d, repeat):
        if d in ('up', 'down'):
            self.go_idx = (self.go_idx + (1 if d == 'down' else 2)) % 3
            self.audio.play('cancel')
            return True
        if repeat or self.time < self.go_ready_at:
            return code in ('Enter', 'Space', 'Escape')
        if code in ('Enter', 'Space'):
            [self.continue_game, lambda: self.new_game(self.coop), self.to_title][self.go_idx]()
            return True
        if code == 'Escape':
            self.to_title()
            return True
        return False

    ARROWS = {'ArrowUp': 'up', 'ArrowDown': 'down', 'ArrowLeft': 'left', 'ArrowRight': 'right'}

    def handle_key_down(self, code, name=None, repeat=False):
        """code: virtual code ('Enter', 'Escape', 'Space', 'KeyP', 'ArrowUp', ...). name: pygame key name."""
        act = self.bind_map.get(name) if name else None
        d = self.ARROWS.get(code) or MOVE_ACT.get(act)
        if self.menu:
            if not repeat:
                self.menu_key(code, name, d)
            return
        if self.state == 'initials':
            if not repeat or self.ARROWS.get(code):
                self.initials_key(code, name)
            return
        if self.state == 'gameover' and self.game_over_key(code, d, repeat):
            return
        if self.state == 'title' and code == 'Space':
            if not repeat:
                self.new_game()
            return
        if not repeat and self.state == 'title' and code == 'Key2':
            self.open_setup()                      # two-player setup
            return
        if not repeat and self.state == 'title' and code in ('Escape', 'KeyQ'):
            self.quit = True                       # Esc / Q on the title screen quits
            return
        if not repeat and self.paused and code == 'KeyQ':
            self.to_title()                        # Q while paused abandons the game
            return
        if self.state in ('play', 'dying'):
            if act in MOVE_ACT:
                self._push(self.held, MOVE_ACT[act])
            if act in FIRE_ACT:
                self._push(self.fire_dirs, FIRE_ACT[act])
                self.fire_tap, self.fire_tap_t = FIRE_ACT[act], TAP_MEMORY
            if act == 'fire':
                self.fire_held = True
                self.fire_tap, self.fire_tap_t = 'face', TAP_MEMORY
            if act == 'strafe':
                self.shift_held = True
            if act == 'mine' and not repeat:
                kb = self.players[0] if not self.coop else next((p for p in self.players if p.dev == 'kb'), None)
                if kb:
                    self.drop_mine(kb)
        if repeat:
            return
        if code == 'Enter' and self.state == 'title':
            self.new_game()
        if code == 'KeyH':
            self.open_menu('help')
        if code == 'KeyO':
            self.open_menu('options')
        if code in ('KeyP', 'Escape') and self.state in ('play', 'dying'):
            self.paused = not self.paused
        if code == 'KeyM':
            self.cfg['sound'] = not self.cfg['sound']
            self.save()
        if code == 'KeyN':
            if self.cfg['music'] > 0:
                self.last_music, self.cfg['music'] = self.cfg['music'], 0
            else:
                self.cfg['music'] = self.last_music or 2
            self.save()

    @staticmethod
    def _push(arr, v):
        if v in arr:
            arr.remove(v)
        arr.append(v)

    def handle_key_up(self, name):
        act = self.bind_map.get(name)
        if act in MOVE_ACT and MOVE_ACT[act] in self.held:
            self.held.remove(MOVE_ACT[act])
        if act in FIRE_ACT and FIRE_ACT[act] in self.fire_dirs:
            self.fire_dirs.remove(FIRE_ACT[act])
        if act == 'fire':
            self.fire_held = False
        if act == 'strafe':
            self.shift_held = False

    VCODES = {pygame.K_RETURN: 'Enter', pygame.K_KP_ENTER: 'Enter', pygame.K_ESCAPE: 'Escape', pygame.K_SPACE: 'Space',
              pygame.K_p: 'KeyP', pygame.K_q: 'KeyQ', pygame.K_h: 'KeyH', pygame.K_o: 'KeyO', pygame.K_m: 'KeyM', pygame.K_n: 'KeyN',
              pygame.K_2: 'Key2', pygame.K_KP2: 'Key2',
              pygame.K_UP: 'ArrowUp', pygame.K_DOWN: 'ArrowDown', pygame.K_LEFT: 'ArrowLeft', pygame.K_RIGHT: 'ArrowRight'}

    def handle_event(self, ev):
        if ev.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN) and self.user_activity():
            return                                  # the input that ends the demo is swallowed
        if ev.type == pygame.KEYDOWN:
            self.pad.last_used = False
            name = pygame.key.name(ev.key)
            code = self.VCODES.get(ev.key, 'Key:' + name)
            dbg(f'key DOWN  key={ev.key} name={name!r} -> action={self.bind_map.get(name)} '
                f'(state={self.state} menu={self.menu} paused={self.paused} mode={self.cfg["fireMode"]})')
            self.handle_key_down(code, name, repeat=False)
            dbg(f'          fire_dirs={self.fire_dirs} held={self.held}')
        elif ev.type == pygame.KEYUP:
            dbg(f'key UP    name={pygame.key.name(ev.key)!r}')
            self.handle_key_up(pygame.key.name(ev.key))
        elif ev.type in (pygame.WINDOWFOCUSGAINED,) and DEBUG_INPUT:
            dbg('window focus gained')
        elif ev.type in (pygame.JOYDEVICEADDED, pygame.JOYDEVICEREMOVED):
            had = bool(self.pads.devices)
            self.pads.rescan()
            self.pad.connected = bool(self.pads.devices)
            self.pad.prev = None              # re-learn the resting state of the new device(s)
            if self.pad.connected and not had:
                self.toast = Obj(text='CONTROLLER CONNECTED', until=self.time + 2.5)
            elif had and not self.pad.connected:
                self.toast = Obj(text='CONTROLLER DISCONNECTED', until=self.time + 2.5)
                if self.state == 'play' and not self.menu:
                    self.paused = True
        elif ev.type == pygame.WINDOWFOCUSLOST:
            dbg('window focus LOST (inputs cleared, game paused)')
            self.clear_input()
            if self.state == 'play' and not self.demo:
                self.paused = True

    def _read_pad(self, dv):
        """One gamepad's buttons and sticks this frame, with its own stuck-input filter, or None."""
        st = self.pads.state(self.pads.devices.index(dv))
        if not st:
            return None
        now, (lx, ly), (rx, ry) = st
        lmove, rstick = stick_dir(lx, ly), stick_dir(rx, ry)
        if getattr(dv, 'prev', None) is None:
            # First reading of this device = its resting state. Anything already "held"
            # (a stuck button, a stick resting off-centre) is ignored until it is released.
            dv.stuck = {k for k, v in now.items() if v}
            if lmove:
                dv.stuck.add('_lstick')
            if rstick:
                dv.stuck.add('_rstick')
            dv.prev = dict(now, _move=None, _r=None)
            return None
        for k in list(dv.stuck):
            if (k == '_lstick' and not lmove) or (k == '_rstick' and not rstick) or (k in now and not now[k]):
                dv.stuck.discard(k)
        now = {k: v and k not in dv.stuck for k, v in now.items()}
        if '_lstick' in dv.stuck:
            lmove = None
        if '_rstick' in dv.stuck:
            rstick = None
        prev = dv.prev
        edge = {k for k in now if now[k] and not prev.get(k)}
        dpad = 'up' if now['up'] else 'down' if now['down'] else 'left' if now['left'] else 'right' if now['right'] else None
        move = dpad or lmove
        face = 'up' if now['y'] else 'down' if now['a'] else 'left' if now['x'] else 'right' if now['b'] else None
        # Only a *change* counts as using the pad (a new press, or a stick newly pushed).
        active = bool(edge) or (move and move != prev.get('_move')) or (rstick and rstick != prev.get('_r'))
        dv.prev = dict(now, _move=move, _r=rstick)
        return Obj(now=now, edge=edge, move=move, rstick=rstick, face=face, active=bool(active))

    def poll_pad(self, dt):
        """Every connected gamepad: in a solo game they all drive player 1; in co-op each drives the
        player it is assigned to. Any pad can pause, open menus and navigate them."""
        pd = self.pad
        pd.move = pd.fire = None
        pd.fire_btn = pd.strafe = False
        devs = self.pads.devices
        self.pad_in = [Obj(move=None, fire=None, fire_btn=False, strafe=False) for _ in devs]
        reads = [(i, self._read_pad(dv)) for i, dv in enumerate(devs)]
        reads = [(i, r) for i, r in reads if r]
        if not reads:
            return
        pressed = lambda k: any(k in r.edge for _, r in reads)
        if any(r.active for _, r in reads):
            if not pd.last_used:
                dbg('gamepad became ACTIVE')
            pd.last_used = True
            if self.user_activity():
                return
        in_game = self.state in ('play', 'dying') and not self.paused and not self.menu
        omni = self.cfg['fireMode'] == 'omni'
        if in_game and self.coop:
            for i, r in reads:
                p = next((q for q in self.players if q.dev == f'pad{i + 1}'), None)
                if not p:
                    continue
                st = self.pad_in[i]
                st.move = r.move
                if omni:
                    st.fire = r.rstick or r.face
                else:
                    st.fire_btn = r.now['a'] or r.now['rb'] or r.now['rt']
                st.strafe = r.now['lb'] or r.now['lt']
                if ('rb' in r.edge or 'lb' in r.edge) if omni else 'x' in r.edge:
                    self.drop_mine(p)
            pd.nav_dir = None
            if pressed('start'):
                self.handle_key_down('KeyP')
            if pressed('back'):
                self.handle_key_down('KeyO')
            return
        if not pd.last_used:
            return
        now = {k: any(r.now[k] for _, r in reads) for k in reads[0][1].now}
        move = next((r.move for _, r in reads if r.move), None)
        rstick = next((r.rstick for _, r in reads if r.rstick), None)
        face = next((r.face for _, r in reads if r.face), None)
        in_game = self.state in ('play', 'dying') and not self.paused and not self.menu
        if in_game:
            pd.move = move
            if self.cfg['fireMode'] == 'omni':
                pd.fire = rstick or face
            else:
                pd.fire_btn = now['a'] or now['rb'] or now['rt']
            pd.strafe = now['lb'] or now['lt']
            if (pressed('rb') or pressed('lb')) if self.cfg['fireMode'] == 'omni' else pressed('x'):
                self.drop_mine()
            pd.nav_dir = None
            if pressed('start'):
                self.handle_key_down('KeyP')
            if pressed('back'):
                self.handle_key_down('KeyO')
            return
        if self.menu == 'keys' and self.capturing:
            if pressed('b'):
                self.handle_key_down('Escape')
            return
        if self.menu or self.state in ('gameover', 'initials'):
            if move:
                if move != pd.nav_dir:
                    pd.nav_dir, pd.nav_t = move, 0.4
                    self.handle_key_down(NAV_CODE[move])
                else:
                    pd.nav_t -= dt
                    if pd.nav_t <= 0:
                        pd.nav_t = 0.13
                        self.handle_key_down(NAV_CODE[move])
            else:
                pd.nav_dir = None
        if self.state == 'initials':
            if pressed('a') or pressed('start'):
                self.handle_key_down('Enter')
            if pressed('b'):
                self.handle_key_down('Backspace', 'backspace')
            return
        if self.menu:
            if pressed('a'):
                self.handle_key_down('Enter')
            if pressed('b') or pressed('start'):
                self.handle_key_down('Escape')
            return
        if self.state == 'gameover':
            if pressed('a') or pressed('start'):
                self.handle_key_down('Enter')
            if pressed('b'):
                self.handle_key_down('Escape')
        elif self.state == 'title':
            if pressed('a') or pressed('start'):
                self.handle_key_down('Enter')
            elif pressed('b'):
                self.handle_key_down('Key2')       # two-player setup
        elif self.paused:
            if pressed('a') or pressed('start') or pressed('b'):
                self.handle_key_down('KeyP')
        if self.state == 'title' or self.paused:
            if pressed('y'):
                self.handle_key_down('KeyH')
            if pressed('back') and self.paused:   # quit to title from the pause screen
                self.handle_key_down('KeyQ')
                return
            if pressed('x') or pressed('back'):
                self.handle_key_down('KeyO')
