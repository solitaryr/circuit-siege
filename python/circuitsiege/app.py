# Copyright (c) 2026 Galen Johnson
# SPDX-License-Identifier: MIT
"""Window, render-scale selection, fullscreen and the main loop."""

import math
import sys

import pygame

from . import gfx
from .util import dbg, DEBUG_INPUT
from .grid import H, W
from .settings import CONFIG_FILE
from .audio import Audio, SR
from .gfx import opaque, set_scale
from .pads import sdl_controller
from .game import Game


# ============================================================
#  Main loop
# ============================================================
def render_scale_for(ww, wh):
    """Integer scale at least as large as the window needs (the canvas is only ever scaled
    *down* to fit, which stays sharp), capped to keep memory and fill-rate sensible."""
    return max(1, min(3, math.ceil(min(ww / W, wh / H) - 0.05)))


def main():
    use_pads = '--no-gamepad' not in sys.argv
    if DEBUG_INPUT:
        dbg(f'pygame {pygame.version.ver}, SDL {pygame.get_sdl_version()}, Python {sys.version.split()[0]}, config {CONFIG_FILE}')
    pygame.mixer.pre_init(SR, -16, 2, 512)
    pygame.init()
    pygame.display.set_caption('Circuit Siege')
    dbg(f'video driver: {pygame.display.get_driver()}, joysticks seen: {pygame.joystick.get_count()}')
    for i in range(pygame.joystick.get_count()):
        try:
            j = pygame.joystick.Joystick(i)
            dbg(f'  device {i}: {j.get_name()!r} buttons={j.get_numbuttons()} axes={j.get_numaxes()} '
                f'controller={bool(sdl_controller and sdl_controller.is_controller(i))}')
        except Exception as ex:
            dbg(f'  device {i}: error {ex}')
    info = pygame.display.Info()
    start = max(1, min((info.current_w - 80) // W, (info.current_h - 120) // H)) if info.current_w > 0 else 1
    windowed_size = (W * start, H * start)
    window = pygame.display.set_mode(windowed_size, pygame.RESIZABLE)
    set_scale(render_scale_for(*window.get_size()))
    canvas = opaque((W * gfx.S, H * gfx.S))
    audio = Audio()
    game = Game(canvas, audio, use_pads=use_pads)
    clock = pygame.time.Clock()
    fullscreen = False

    def rescale():
        nonlocal canvas
        sc = render_scale_for(*window.get_size())
        if sc != gfx.S:
            set_scale(sc)
            canvas = opaque((W * gfx.S, H * gfx.S))
            game.set_canvas(canvas)

    fps_t, fps_n, fps_worst = 0.0, 0, 0.0
    while not game.quit:
        raw = clock.tick(60) / 1000.0
        dt = min(0.05, raw)
        if DEBUG_INPUT:
            fps_t += raw
            fps_n += 1
            fps_worst = max(fps_worst, raw)
            if fps_t >= 2.0:
                dbg(f'frame rate {fps_n / fps_t:.0f} fps (slowest frame {fps_worst * 1000:.0f} ms), '
                    f'render scale {gfx.S}x, window {window.get_size()}')
                fps_t, fps_n, fps_worst = 0.0, 0, 0.0
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                game.quit = True
            elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_F11:
                fullscreen = not fullscreen
                window = pygame.display.set_mode((0, 0), pygame.FULLSCREEN) if fullscreen \
                    else pygame.display.set_mode(windowed_size, pygame.RESIZABLE)
                rescale()
            elif ev.type in (pygame.VIDEORESIZE, pygame.WINDOWSIZECHANGED):
                rescale()
            else:
                game.handle_event(ev)
        game.frame(dt)
        ww, wh = window.get_size()
        k = min(ww / canvas.get_width(), wh / canvas.get_height())
        tw, th = int(canvas.get_width() * k), int(canvas.get_height() * k)
        window.fill((2, 5, 11))
        if (tw, th) == canvas.get_size():
            window.blit(canvas, ((ww - tw) // 2, (wh - th) // 2))
        else:
            window.blit(pygame.transform.smoothscale(canvas, (tw, th)), ((ww - tw) // 2, (wh - th) // 2))
        pygame.display.flip()
    game.save()
    pygame.quit()
