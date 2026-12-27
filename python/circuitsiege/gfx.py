# Copyright (c) 2026 Galen Johnson
# SPDX-License-Identifier: MIT
"""Scaled drawing helpers and board rendering. Game code draws in logical 696x604 coordinates;
these helpers multiply by the render scale S (read it as gfx.S, it changes on resize)."""

import math
import random

import pygame

from .util import hexc, TAU
from .grid import CELL, H, LW, NX, NY, sx, sy, W


# ============================================================
#  Drawing helpers
#  All game code draws in logical 696x604 coordinates; these helpers multiply by the
#  render scale S so the canvas is drawn at (close to) the window's real resolution.
#  That keeps text and lines sharp instead of stretching a small image.
# ============================================================
S = 1                      # render scale, set by set_scale()


_fonts = {}


_text_cache = {}


_glow_cache = {}


def opaque(size):
    """A surface with NO alpha channel. On Wayland, pygame.Surface(size) inherits the
    window's ARGB format, so 'solid' surfaces end up partly transparent (black boxes,
    see-through board). Explicit XRGB masks keep the canvas and boards truly opaque."""
    return pygame.Surface((max(1, round(size[0])), max(1, round(size[1]))), 0, 32, (0xff0000, 0x00ff00, 0x0000ff, 0))


def set_scale(s):
    global S
    S = s
    _fonts.clear()
    _text_cache.clear()
    _glow_cache.clear()


def _w(width):
    return 0 if width == 0 else max(1, round(width * S))


def _pts(pts):
    return [(px * S, py * S) for px, py in pts]


def font(px):
    f = _fonts.get(px)
    if f is None:
        f = pygame.font.SysFont('liberationmono,couriernew,courier,dejavusansmono,monospace', px, bold=True)
        _fonts[px] = f
    return f


def _text_surface(s, px, color, blur):
    key = (s, px, color, blur)
    surf = _text_cache.get(key)
    if surf is None:
        base = font(px).render(s, True, color)
        if blur:
            pad = blur
            w, h = base.get_width() + pad * 2, base.get_height() + pad * 2
            g = pygame.Surface((w, h), pygame.SRCALPHA)
            g.blit(base, (pad, pad))
            small = pygame.transform.smoothscale(g, (max(1, w // 4), max(1, h // 4)))
            g = pygame.transform.smoothscale(small, (w, h))
            g.set_alpha(150)
            out = pygame.Surface((w, h), pygame.SRCALPHA)
            out.blit(g, (0, 0))
            out.blit(base, (pad, pad))
            surf = (out, pad)
        else:
            surf = (base, 0)
        if len(_text_cache) > 800:
            _text_cache.clear()
        _text_cache[key] = surf
    return surf


def text(dst, s, x, y, size, color, align='center', blur=0, alpha=255):
    surf, pad = _text_surface(str(s), max(6, round(size * S)), tuple(color[:3]), round(blur * S))
    w, h = surf.get_width() - pad * 2, surf.get_height() - pad * 2
    X, Y = x * S, y * S
    x0 = X - w / 2 if align == 'center' else X - w if align == 'right' else X
    if alpha < 255:
        surf = surf.copy()
        surf.set_alpha(alpha)
    dst.blit(surf, (round(x0 - pad), round(Y - h / 2 - pad)))


def glow(dst, x, y, color, r, strength=0.55):
    R = max(2, int(r * S))
    key = (tuple(color[:3]), R, strength)
    g = _glow_cache.get(key)
    if g is None:
        g = pygame.Surface((R * 2, R * 2), pygame.SRCALPHA)
        c = color[:3]
        for i in range(R, 0, -1):
            a = strength * (1 - i / R) ** 2
            pygame.draw.circle(g, (int(c[0] * a), int(c[1] * a), int(c[2] * a)), (R, R), i)
        _glow_cache[key] = g
    dst.blit(g, (x * S - R, y * S - R), special_flags=pygame.BLEND_RGB_ADD)


def rot(pts, a, cx, cy):
    ca, sa = math.cos(a), math.sin(a)
    return [(cx + px * ca - py * sa, cy + px * sa + py * ca) for px, py in pts]


def _alpha_draw(dst, alpha, pts, fn, pad=6):
    """pts are already in canvas pixels."""
    xs = [q[0] for q in pts]
    ys = [q[1] for q in pts]
    x0, y0 = int(min(xs)) - pad, int(min(ys)) - pad
    w, h = int(max(xs)) - x0 + pad * 2, int(max(ys)) - y0 + pad * 2
    if w <= 0 or h <= 0:
        return
    tmp = pygame.Surface((w, h), pygame.SRCALPHA)
    fn(tmp, [(px - x0, py - y0) for px, py in pts])
    tmp.set_alpha(alpha)
    dst.blit(tmp, (x0, y0))


def poly(dst, color, pts, width=0, alpha=255):
    P = _pts(pts)
    if alpha >= 255:
        pygame.draw.polygon(dst, color, P, _w(width))
    elif alpha > 0:
        _alpha_draw(dst, alpha, P, lambda s, q: pygame.draw.polygon(s, color[:3], q, _w(width)))


def circle(dst, color, x, y, r, width=0, alpha=255):
    R = max(1, round(r * S))
    if alpha >= 255:
        pygame.draw.circle(dst, color, (round(x * S), round(y * S)), R, _w(width))
    elif alpha > 0:
        size = R * 2 + 8
        tmp = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.circle(tmp, color[:3], (size // 2, size // 2), R, _w(width))
        tmp.set_alpha(alpha)
        dst.blit(tmp, (round(x * S) - size // 2, round(y * S) - size // 2))


def lines(dst, color, pts, width=1, closed=False, alpha=255):
    P = _pts(pts)
    if alpha >= 255:
        pygame.draw.lines(dst, color, closed, P, _w(width))
    elif alpha > 0:
        _alpha_draw(dst, alpha, P, lambda s, q: pygame.draw.lines(s, color[:3], closed, q, _w(width)))


def line(dst, color, p1, p2, width=1, alpha=255):
    if alpha >= 255:
        pygame.draw.line(dst, color, (p1[0] * S, p1[1] * S), (p2[0] * S, p2[1] * S), _w(width))
    else:
        lines(dst, color, [p1, p2], width, False, alpha)


def rect(dst, color, r, width=0, border_radius=0):
    x, y, w, h = r
    pygame.draw.rect(dst, color, (round(x * S), round(y * S), max(1, round(w * S)), max(1, round(h * S))),
                     _w(width), border_radius=round(border_radius * S))


def arc(dst, color, x, y, r, a0, a1, width=2):
    """Clockwise arc (screen coordinates) from angle a0 to a1, in radians."""
    steps = max(2, int(abs(a1 - a0) * r * S / 3))
    pts = [(x + math.cos(a0 + (a1 - a0) * i / steps) * r, y + math.sin(a0 + (a1 - a0) * i / steps) * r)
           for i in range(steps + 1)]
    lines(dst, color, pts, width)


def fill_add(dst, color, r):
    x, y, w, h = r
    dst.fill(color, (x * S, y * S, max(1, w * S), max(1, h * S)), special_flags=pygame.BLEND_RGB_ADD)


def ngon(n, r, a0=0.0):
    return [(math.cos(a0 + i * TAU / n) * r, math.sin(a0 + i * TAU / n) * r) for i in range(n)]


def build_board(pal):
    surf = opaque((W * S, H * S))
    surf.fill(pal['bg_c'])
    layer = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
    tr = pal['trace']
    cl = pal['chip_line']
    # pygame *replaces* pixels when drawing on a transparent layer instead of blending,
    # so the dot texture, the wide traces and the chips each go on their own layer.
    for y in range(0, H, 6):
        for x in range(0, W, 6):
            rect(layer, (*cl, 26), (x, y, 1, 1))
    surf.blit(layer, (0, 0))
    layer.fill((0, 0, 0, 0))
    top, bot, left, right = sy(0), sy(NY - 1), sx(0), sx(NX - 1)
    for i in range(NX):
        line(layer, (*tr, 13), (sx(i), top), (sx(i), bot), LW)
    for j in range(NY):
        line(layer, (*tr, 13), (left, sy(j)), (right, sy(j)), LW)
    surf.blit(layer, (0, 0))
    layer.fill((0, 0, 0, 0))
    for i in range(NX):
        line(layer, (*tr, 56), (sx(i), top), (sx(i), bot), 1)
    for j in range(NY):
        line(layer, (*tr, 56), (left, sy(j)), (right, sy(j)), 1)
    for i in range(NX):
        for j in range(NY):
            circle(layer, (*tr, 46), sx(i), sy(j), 3)
    labels = ['U1', 'U7', 'IC3', 'R12', 'Q4', 'C9', 'X2', 'U13', 'MCU', 'RAM', 'IO', 'D5', 'L3', 'K8']
    rng = random.Random(1337)
    pad = LW // 2 + 4
    ct, cb = hexc(pal['chip_top']), hexc(pal['chip_bot'])
    small = font(max(6, round(8 * S)))
    for i in range(NX - 1):
        for j in range(NY - 1):
            x0, y0 = sx(i) + pad, sy(j) + pad
            w = h = CELL - pad * 2
            for k in range(4):
                t = (k + 0.5) / 4
                rect(layer, (170, 190, 210, 64), (x0 + t * w - 1.5, y0 - 3, 3, 3))
                rect(layer, (170, 190, 210, 64), (x0 + t * w - 1.5, y0 + h, 3, 3))
            rows = round(h * S)
            for row in range(rows):
                f = row / max(1, rows - 1)
                c = tuple(int(ct[q] + (cb[q] - ct[q]) * f) for q in range(3))
                yy = y0 * S + row
                pygame.draw.line(layer, (*c, 255), (x0 * S + S, yy), ((x0 + w) * S - S, yy))
            rect(layer, (*cl, 115), (x0, y0, w, h), 1, border_radius=3)
            circle(layer, (*cl, 90), x0 + 5, y0 + 5, 1.6)
            if rng.random() < 0.55:
                lab = small.render(labels[int(rng.random() * len(labels))], True, pal['label'])
                lab.set_alpha(72)
                layer.blit(lab, ((x0 + w / 2) * S - lab.get_width() / 2, (y0 + h / 2) * S - lab.get_height() / 2))
            else:
                lines(layer, (*tr, 26), [(x0 + 6, y0 + h - 7), (x0 + w / 2, y0 + h - 7), (x0 + w / 2, y0 + 8), (x0 + w - 6, y0 + 8)])
    rect(layer, (*tr, 64), (left - LW, top - LW, right - left + LW * 2, bot - top + LW * 2), 2, border_radius=8)
    surf.blit(layer, (0, 0))
    return surf
