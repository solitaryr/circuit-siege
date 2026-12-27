# Copyright (c) 2026 Galen Johnson
# SPDX-License-Identifier: MIT
"""Keyboard, menu, options, key-remapping and gamepad handling."""

import pygame

from .util import dbg, DEBUG_INPUT, Obj
from .tables import GAMEPLAY_DEFAULTS, MUSIC_LEVELS, MUSIC_NAMES, TAP_MEMORY
from .settings import ACTION_LABEL, ACTIONS, DEFAULT_KEYS, FIRE_ACT, FIRE_IDS, key_name, MOVE_ACT, RESERVED
from .pads import NAV_CODE, stick_dir


class InputMixin:
    """Keyboard, menu, options, key-remapping and gamepad handling."""

    # ---------------- keyboard / virtual key handling ----------------
    def open_menu(self, m):
        self.menu, self.opt_idx, self.help_page = m, 0, 0
        if self.state in ('play', 'dying'):
            self.paused = True

    OPTIONS = ['FIRE MODE', 'CONTROLS', 'GAMEPLAY', 'MUSIC', 'SOUND FX', 'HIGH SCORES', 'QUIT GAME', 'BACK']
    GAMEPLAY = ['DIFFICULTY', 'STARTING DRONES', 'MINE LAYER', 'SHOT HAZARDS', 'FOES TAKE BONUSES',
                'SCREEN SHAKE', 'REDUCE FLASHING', 'DEMO MODE', 'RESET TO DEFAULTS', 'BACK']
    NO_LEFT_RIGHT = ('BACK', 'QUIT GAME', 'HIGH SCORES', 'RESET TO DEFAULTS')   # activated with Enter only

    @staticmethod
    def _on_off(b):
        return '< ON >' if b else '< OFF >'

    def option_value(self, label):
        c = self.cfg
        return {
            'FIRE MODE': f'< OMNI: {self.group_name(FIRE_IDS)} >' if c['fireMode'] == 'omni' else f'< FACING: {self.act_name("fire")} >',
            'CONTROLS': 'CONFIGURE >',
            'GAMEPLAY': 'ADJUST >',
            'MUSIC': f'< {MUSIC_NAMES[c["music"]]} >',
            'SOUND FX': self._on_off(c['sound']),
            'HIGH SCORES': 'VIEW >',
            'QUIT GAME': 'ENTER >',
            'DIFFICULTY': f"< {c['difficulty'].upper()} >",
            'STARTING DRONES': f"< {c['startDrones']} >",
            'MINE LAYER': self._on_off(c['mineLayer']),
            'SHOT HAZARDS': '< TRIGGER >' if c['shotHazards'] == 'trigger' else '< DESTROY +25 >',
            'FOES TAKE BONUSES': self._on_off(c['foesTakeBonuses']),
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
            'MUSIC': 'Background music volume. N toggles music in-game.',
            'SOUND FX': 'Synthesized sound effects. M toggles this in-game.',
            'HIGH SCORES': 'The top 10 scores with initials.',
            'QUIT GAME': 'Close Circuit Siege (settings and high scores are saved).',
            'DIFFICULTY': {'easy': 'Slower intruders; slower, less frequent bolts.', 'normal': 'The standard game.',
                           'hard': 'Faster intruders; faster, more frequent bolts.'}[c['difficulty']],
            'STARTING DRONES': 'Drones at the start of a game, and after Continue.',
            'MINE LAYER': 'One Mine Layer warps in each wave from wave 2.' if c['mineLayer'] else 'No Mine Layers.',
            'SHOT HAZARDS': 'Shooting a hazard sets it off, as if touched.' if c['shotHazards'] == 'trigger'
                            else 'Shooting a hazard destroys it safely for 25 points.',
            'FOES TAKE BONUSES': 'Intruders and their bolts destroy bonuses they touch.' if c['foesTakeBonuses']
                                 else 'Bonuses are safe: intruders and bolts pass over them.',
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
        elif label == 'MUSIC':
            n = len(MUSIC_LEVELS)
            c['music'] = (c['music'] + 1) % n if d == 0 else max(0, min(n - 1, c['music'] + d))
        elif label == 'SOUND FX':
            flip('sound')
        elif label == 'HIGH SCORES' and d == 0:
            self.menu, self.menu_t, self.score_highlight = 'scores', 0.0, -1
        elif label == 'QUIT GAME' and d == 0:
            self.quit = True
        elif label == 'DIFFICULTY':
            order = ['normal', 'hard', 'easy']
            c['difficulty'] = order[(order.index(c['difficulty']) + (-1 if d < 0 else 1)) % 3]
        elif label == 'STARTING DRONES':
            c['startDrones'] = 5 if c['startDrones'] == 3 else 3
        elif label == 'SHOT HAZARDS':
            c['shotHazards'] = 'destroy' if c['shotHazards'] == 'trigger' else 'trigger'
        elif label in ('MINE LAYER', 'FOES TAKE BONUSES', 'SCREEN SHAKE', 'REDUCE FLASHING', 'DEMO MODE'):
            flip({'MINE LAYER': 'mineLayer', 'FOES TAKE BONUSES': 'foesTakeBonuses', 'SCREEN SHAKE': 'shake',
                  'REDUCE FLASHING': 'reduceFlashing', 'DEMO MODE': 'demoMode'}[label])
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
        if self.menu == 'scores':                  # any key except a direction closes the table
            if not d:
                self.menu, self.score_highlight, self.menu_t = None, -1, 0.0
            return
        if code == 'Escape' or (self.menu == 'help' and code in ('KeyH', 'Enter')) or (self.menu == 'options' and code == 'KeyO'):
            self.menu = None
            return
        if self.menu == 'help':
            if d in ('left', 'right'):
                self.help_page = (self.help_page + (1 if d == 'right' else 2)) % 3
                self.audio.play('cancel')
            return
        gp = self.menu == 'gameplay'
        items = self.GAMEPLAY if gp else self.OPTIONS
        n = len(items)
        if d in ('up', 'down'):
            step = n - 1 if d == 'up' else 1
            if gp:
                self.gp_idx = (self.gp_idx + step) % n
            else:
                self.opt_idx = (self.opt_idx + step) % n
        elif d in ('left', 'right') or code in ('Enter', 'Space'):
            label = items[self.gp_idx if gp else self.opt_idx]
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
            [self.continue_game, self.new_game, self.to_title][self.go_idx]()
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
                self.drop_mine()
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
            self.pad.prev = None              # re-learn the resting state of the new device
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

    def poll_pad(self, dt):
        pd = self.pad
        pd.move = pd.fire = None
        pd.fire_btn = pd.strafe = False
        st = self.pads.state()
        if not st:
            return
        now, (lx, ly), (rx, ry) = st
        lmove, rstick = stick_dir(lx, ly), stick_dir(rx, ry)
        if pd.prev is None:
            # First reading of this device = its resting state. Anything already "held"
            # (a stuck button, a stick resting off-centre) is ignored until it is released.
            pd.stuck = {k for k, v in now.items() if v}
            if lmove:
                pd.stuck.add('_lstick')
            if rstick:
                pd.stuck.add('_rstick')
            pd.prev = dict(now, _move=None, _r=None)
            return
        for k in list(pd.stuck):
            if (k == '_lstick' and not lmove) or (k == '_rstick' and not rstick) or (k in now and not now[k]):
                pd.stuck.discard(k)
        now = {k: v and k not in pd.stuck for k, v in now.items()}
        if '_lstick' in pd.stuck:
            lmove = None
        if '_rstick' in pd.stuck:
            rstick = None
        prev = pd.prev
        pressed = lambda k: now.get(k) and not prev.get(k)
        dpad = 'up' if now['up'] else 'down' if now['down'] else 'left' if now['left'] else 'right' if now['right'] else None
        move = dpad or lmove
        face = 'up' if now['y'] else 'down' if now['a'] else 'left' if now['x'] else 'right' if now['b'] else None
        # Only a *change* counts as using the pad (a new press, or a stick newly pushed).
        # Keyboard input hands control back, so a stuck or noisy device can't fight the keys.
        if any(pressed(k) for k in now) or (move and move != prev.get('_move')) or (rstick and rstick != prev.get('_r')):
            if not pd.last_used:
                dbg(f'gamepad became ACTIVE: move={move} rstick={rstick} buttons={[k for k, v in now.items() if v]}')
            pd.last_used = True
            if self.user_activity():
                pd.prev = dict(now, _move=move, _r=rstick)
                return
        now = dict(now, _move=move, _r=rstick)
        pd.prev = now
        if not pd.last_used:
            return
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
