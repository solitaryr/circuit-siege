# Copyright (c) 2026 Galen Johnson
# SPDX-License-Identifier: MIT
"""Gamepad detection, calibration and reading (SDL GameController layout or generic joystick)."""

import pygame

from .util import Obj


try:
    from pygame._sdl2 import controller as sdl_controller
except Exception:  # pragma: no cover - older pygame builds
    sdl_controller = None


# ============================================================
#  Gamepad (SDL GameController layout: Xbox / PlayStation / most USB pads)
# ============================================================
PAD_DEAD = 0.5


NAV_CODE = {'up': 'ArrowUp', 'down': 'ArrowDown', 'left': 'ArrowLeft', 'right': 'ArrowRight'}


def stick_dir(x, y):
    if max(abs(x), abs(y)) < PAD_DEAD:
        return None
    return ('right' if x > 0 else 'left') if abs(x) > abs(y) else ('down' if y > 0 else 'up')


# Devices that SDL may expose as joysticks but that are not game controllers.
NOT_A_PAD = ('accelerometer', 'motion', 'gyro', 'sensor', 'touchpad', 'keyboard', 'mouse', 'pen', 'tablet', 'consumer control', 'system control')


class Pads:
    def __init__(self, enabled=True):
        self.enabled = enabled
        self.devices = []
        if enabled and sdl_controller:
            try:
                sdl_controller.init()
            except Exception:
                pass
        self.rescan()

    def rescan(self):
        self.devices = []
        if not self.enabled:
            return
        for i in range(pygame.joystick.get_count()):
            try:
                if sdl_controller and sdl_controller.is_controller(i):
                    c = sdl_controller.Controller(i)
                    name = c.name if hasattr(c, 'name') else 'controller'
                    self.devices.append(Obj(kind='ctl', dev=c, name=name, rest=None, prev=None, stuck=set()))
                    print(f'Circuit Siege: using game controller "{name}"')
                    continue
                j = pygame.joystick.Joystick(i)
                j.init()
                name = j.get_name()
                if any(w in name.lower() for w in NOT_A_PAD) or j.get_numbuttons() < 4:
                    print(f'Circuit Siege: ignoring input device "{name}" (not a gamepad)')
                    continue
                self.devices.append(Obj(kind='joy', dev=j, name=name, rest=None, prev=None, stuck=set()))
                print(f'Circuit Siege: using joystick "{name}" with an Xbox-style layout')
            except Exception:
                pass

    def state(self, i=0):
        """Returns (buttons dict, (lx, ly), (rx, ry)) for device i (GAMEPAD i+1), or None."""
        if i >= len(self.devices):
            return None
        p = self.devices[i]
        d = p.dev
        try:
            if p.kind == 'ctl':
                b = d.get_button
                ax = lambda a: d.get_axis(a) / 32767.0
                now = dict(
                    a=b(pygame.CONTROLLER_BUTTON_A), b=b(pygame.CONTROLLER_BUTTON_B),
                    x=b(pygame.CONTROLLER_BUTTON_X), y=b(pygame.CONTROLLER_BUTTON_Y),
                    lb=b(pygame.CONTROLLER_BUTTON_LEFTSHOULDER), rb=b(pygame.CONTROLLER_BUTTON_RIGHTSHOULDER),
                    lt=ax(pygame.CONTROLLER_AXIS_TRIGGERLEFT) > 0.5, rt=ax(pygame.CONTROLLER_AXIS_TRIGGERRIGHT) > 0.5,
                    back=b(pygame.CONTROLLER_BUTTON_BACK), start=b(pygame.CONTROLLER_BUTTON_START),
                    up=b(pygame.CONTROLLER_BUTTON_DPAD_UP), down=b(pygame.CONTROLLER_BUTTON_DPAD_DOWN),
                    left=b(pygame.CONTROLLER_BUTTON_DPAD_LEFT), right=b(pygame.CONTROLLER_BUTTON_DPAD_RIGHT))
                return ({k: bool(v) for k, v in now.items()},
                        (ax(pygame.CONTROLLER_AXIS_LEFTX), ax(pygame.CONTROLLER_AXIS_LEFTY)),
                        (ax(pygame.CONTROLLER_AXIS_RIGHTX), ax(pygame.CONTROLLER_AXIS_RIGHTY)))
            # Generic joystick: Xbox-like guess. Axes are measured against their resting
            # position, and any axis that rests near an end (triggers, sensors) is ignored,
            # so an odd device can't hold a stick "pushed" forever.
            na = d.get_numaxes()
            raw = [d.get_axis(i) for i in range(na)]
            if p.rest is None:
                p.rest = raw
            def ax(i):
                if i >= na or abs(p.rest[i]) > 0.5:
                    return 0.0
                return raw[i] - p.rest[i]
            nb = d.get_numbuttons()
            b = lambda i: bool(d.get_button(i)) if i < nb else False
            hx, hy = d.get_hat(0) if d.get_numhats() else (0, 0)
            trig = lambda i: i < na and abs(p.rest[i]) > 0.5 and raw[i] - p.rest[i] > 1.0
            now = dict(a=b(0), b=b(1), x=b(2), y=b(3), lb=b(4), rb=b(5), back=b(6), start=b(7),
                       lt=trig(2), rt=trig(5), up=hy > 0, down=hy < 0, left=hx < 0, right=hx > 0)
            return now, (ax(0), ax(1)), (ax(3), ax(4))
        except Exception:
            return None
