# Copyright (c) 2026 Galen Johnson
# SPDX-License-Identifier: MIT
"""Sound: effects and the procedural music, all synthesized with numpy."""

import math
import threading

import numpy as np
import pygame

from .util import TAU
from .gfx import S


# ============================================================
#  Audio: everything is synthesized with numpy at start-up
# ============================================================
SR = 22050


GAIN = 2.4                 # overall loudness


MUSIC_TRIM = 0.5           # keeps music under the sound effects, as in the web version


def _phase(f0, dur, f1=None, n=None):
    n = n if n is not None else int(SR * dur)
    t = np.arange(n) / SR
    if f1 and f1 != f0:
        k = math.log(f1 / f0)
        return TAU * f0 * dur / k * (np.exp(k * t / dur) - 1.0)
    return TAU * f0 * t


def _wave(kind, ph):
    if kind == 'sine':
        return np.sin(ph)
    if kind == 'square':
        return np.sign(np.sin(ph))
    frac = (ph / TAU) % 1.0
    if kind == 'sawtooth':
        return 2.0 * frac - 1.0
    return 2.0 * np.abs(2.0 * frac - 1.0) - 1.0       # triangle


def _soft_saw(ph, harmonics=8):
    out = np.zeros_like(ph)
    for k in range(1, harmonics + 1):
        out += np.sin(k * ph) / k
    return out * 0.6


def _exp_env(n, v, attack=0.005):
    a = max(1, int(SR * attack))
    env = v * np.exp(np.log(0.0001 / max(v, 1e-6)) * np.arange(n) / max(n, 1))
    env[:a] *= np.linspace(0, 1, a)
    return env


def _sustain_env(n, v, attack, release):
    env = np.full(n, v)
    a = min(n, max(1, int(SR * attack)))
    r = min(n - a, max(1, int(SR * release)))
    env[:a] = np.linspace(0, v, a)
    if r > 0:
        env[n - r:] = np.linspace(v, 0, r)
    return env


def tone(f, d, kind='square', v=0.06, f2=None):
    n = int(SR * d)
    return _wave(kind, _phase(f, d, f2, n)) * _exp_env(n, v)


def noise(d, v=0.15, smooth=0.3):
    n = int(SR * d)
    x = np.random.uniform(-1, 1, n) * np.linspace(1, 0, n)
    if smooth > 0:      # cheap one-pole low-pass whose cutoff falls over time (like the web version)
        y = np.empty(n)
        acc = 0.0
        coef = np.linspace(1 - smooth, 0.05, n)
        for i in range(n):
            acc += coef[i] * (x[i] - acc)
            y[i] = acc
        x = y * 1.6
    return x * v


def noise_fast(d, v=0.15, kernel=12):
    """Vectorised filtered noise for the music renderer (no per-sample Python loop)."""
    n = int(SR * d)
    k = np.exp(-np.arange(kernel) / (kernel / 3.0))
    x = np.convolve(np.random.uniform(-1, 1, n + kernel), k / k.sum() * 3.0, mode='valid')[:n]
    return x * np.linspace(1, 0, n) * v


def mix(parts):
    """parts: list of (array, delay_seconds)"""
    n = max(int(SR * dly) + len(a) for a, dly in parts)
    out = np.zeros(n)
    for a, dly in parts:
        s = int(SR * dly)
        out[s:s + len(a)] += a
    return out


def make_sound(arr, gain=GAIN):
    data = np.clip(arr * gain, -1, 1)
    data = (data * 32767).astype(np.int16)
    channels = pygame.mixer.get_init()[2]
    if channels == 2:
        data = np.ascontiguousarray(np.column_stack([data, data]))
    return pygame.sndarray.make_sound(data)


def build_sfx():
    S = {
        'shoot':    tone(1400, 0.09, 'square', 0.04, 500),
        'eshoot':   tone(300, 0.14, 'sawtooth', 0.035, 120),
        'empty':    tone(120, 0.06, 'square', 0.04),
        'hit':      mix([(noise(0.25, 0.18, 0.5), 0), (tone(600, 0.2, 'triangle', 0.05, 80), 0)]),
        'cancel':   tone(2200, 0.05, 'triangle', 0.04, 1200),
        'split':    mix([(noise(0.2, 0.12, 0.6), 0), (tone(900, 0.15, 'square', 0.04, 1800), 0)]),
        'clank':    mix([(tone(1900, 0.07, 'square', 0.05, 900), 0), (noise(0.08, 0.1, 0.8), 0)]),
        'mutate':   mix([(tone(200, 0.25, 'sawtooth', 0.05, 700), 0), (tone(210, 0.25, 'sawtooth', 0.04, 720), 0.05)]),
        'warp':     tone(80, 0.5, 'sine', 0.05, 600),
        'die':      mix([(noise(0.9, 0.3, 0.4), 0), (tone(400, 0.9, 'sawtooth', 0.06, 40), 0)]),
        'recharge': mix([(tone(f, 0.12, 'triangle', 0.06), i * 0.06) for i, f in enumerate([523, 659, 784, 1046])]),
        'packet':   mix([(tone(f, 0.08, 'square', 0.04), i * 0.05) for i, f in enumerate([880, 1320, 1760])]),
        'drop':     tone(520, 0.09, 'square', 0.04, 260),
        'lost':     tone(500, 0.2, 'triangle', 0.05, 140),
        'boom':     mix([(noise(0.55, 0.3, 0.45), 0), (tone(130, 0.5, 'sawtooth', 0.07, 40), 0)]),
        'power':    mix([(tone(f, 0.1, 'triangle', 0.06), i * 0.05) for i, f in enumerate([523, 784, 1046, 1568])]),
        'malus':    mix([(tone(400, 0.35, 'sawtooth', 0.06, 90), 0), (tone(415, 0.35, 'square', 0.03, 95), 0.04)]),
        'emp':      mix([(noise(0.6, 0.25, 0.7), 0), (tone(1600, 0.5, 'sine', 0.07, 60), 0)]),
        'absorb':   tone(2600, 0.06, 'sine', 0.05, 1800),
        'clear':    mix([(tone(f, 0.16, 'triangle', 0.06), i * 0.08) for i, f in enumerate([392, 523, 659, 784, 1046, 1318])]),
        'life':     mix([(tone(f, 0.1, 'square', 0.05), i * 0.09) for i, f in enumerate([660, 880, 660, 1320])]),
        'over':     mix([(tone(f, 0.35, 'triangle', 0.07), i * 0.3) for i, f in enumerate([440, 370, 311, 220])]),
    }
    return {k: make_sound(v) for k, v in S.items()}


# ---- music: an original 8-bar synthwave loop in A minor ----
def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12)


PROG = [
    (45, (69, 72, 76)), (41, (69, 72, 77)), (48, (67, 72, 76)), (43, (67, 71, 74)),
    (38, (69, 74, 77)), (45, (69, 72, 76)), (41, (69, 72, 77)), (40, (68, 71, 76)),
]


LEAD = [
    [(0, 76, 3), (3, 74, 1), (4, 72, 2), (6, 69, 2), (8, 72, 4), (12, 76, 4)],
    [(0, 77, 4), (4, 76, 2), (6, 72, 2), (8, 69, 6), (14, 72, 2)],
    [(0, 79, 3), (3, 77, 1), (4, 76, 4), (8, 72, 2), (10, 74, 2), (12, 76, 4)],
    [(0, 74, 6), (6, 71, 2), (8, 67, 4), (12, 71, 2), (14, 74, 2)],
    [(0, 77, 2), (2, 76, 2), (4, 74, 4), (8, 69, 2), (10, 72, 2), (12, 74, 4)],
    [(0, 76, 4), (4, 72, 2), (6, 76, 2), (8, 81, 6), (14, 79, 2)],
    [(0, 77, 3), (3, 76, 1), (4, 74, 2), (6, 72, 2), (8, 69, 4), (12, 72, 4)],
    [(0, 71, 4), (4, 68, 2), (6, 71, 2), (8, 76, 8)],
]


def render_music(mode, bpm, hot):
    """Render one seamless loop. Title: 8 bars, calm. Play: 16 bars (lead on the second pass)."""
    spb = 60.0 / bpm / 4
    steps = 128 if mode == 'title' else 256
    n = int(steps * spb * SR)
    tail = int(SR * 2.5)
    out = np.zeros(n + tail)
    send = np.zeros(n + tail)

    def put(arr, t, buf=out):
        s = int(t * SR)
        buf[s:s + len(arr)] += arr[:len(buf) - s]

    play = mode == 'play'
    for step in range(steps):
        t = step * spb
        bar, s = (step // 16) % 8, step % 16
        bass, tri = PROG[bar]
        if play:
            if s % 4 == 0 or (bar % 2 == 1 and s == 10):
                put(tone(150, 0.32, 'sine', 0.45, 42), t)
            if s in (4, 12):
                put(noise_fast(0.16, 0.2), t)
                put(tone(200, 0.08, 'triangle', 0.1, 120), t)
            if s % 4 == 2:
                h = np.diff(np.random.uniform(-1, 1, int(SR * 0.05) + 1)) * np.linspace(0.09, 0, int(SR * 0.05))
                put(h, t)
            elif hot and s % 2 == 1:
                h = np.diff(np.random.uniform(-1, 1, int(SR * 0.03) + 1)) * np.linspace(0.035, 0, int(SR * 0.03))
                put(h, t)
            if s % 2 == 0:
                d = spb * 1.8
                nn = int(SR * d)
                put(_soft_saw(_phase(mtof(bass + (12 if s % 4 == 2 else 0)), d, n=nn), 6) * _exp_env(nn, 0.14), t)
        # arpeggio
        note = tri[[0, 1, 2, 1][s % 4]] + 12 * ((s // 4) % 2)
        d = spb * 0.9
        nn = int(SR * d)
        a = _soft_saw(_phase(mtof(note), d, n=nn), 5 if play else 3) * _exp_env(nn, 0.03 if play else 0.025)
        put(a, t)
        put(a * 0.5, t, send)
        # pad
        if s == 0:
            d = spb * 16
            nn = int(SR * d)
            env = _sustain_env(nn, 0.02, 0.35, 0.3)
            for m in tri:
                for det in (-9, 9):
                    put(_soft_saw(_phase(mtof(m - 12) * 2 ** (det / 1200), d, n=nn), 5) * env, t)
        # lead: always on the title loop, second pass in game
        if not play or step >= 128:
            for st, m, ln in LEAD[bar]:
                if st == s:
                    d = spb * ln
                    nn = int(SR * d)
                    env = _sustain_env(nn, 1.0, 0.01, 0.08)
                    ld = (np.sign(np.sin(_phase(mtof(m), d, n=nn))) * 0.045 * 0.7
                          + _soft_saw(_phase(mtof(m) * 2 ** (12 / 1200), d, n=nn), 6) * 0.018) * env
                    put(ld, t)
                    put(ld * 0.6, t, send)
    # feedback echo (3 sixteenths), then fold the tail back so the loop is seamless
    D = int(spb * 3 * SR)
    echo = np.zeros_like(send)
    g = 0.28
    for k in range(1, 9):
        echo[k * D:] += send[:len(send) - k * D] * g
        g *= 0.32
    out += echo
    loop = out[:n].copy()
    loop[:tail] += out[n:n + tail]
    return np.tanh(loop * 1.4) / 1.4


class Audio:
    def __init__(self):
        self.ok = pygame.mixer.get_init() is not None
        self.sfx = build_sfx() if self.ok else {}
        self.muted = False
        self.demo = False                 # sound effects are silent during the demo
        self.music_cache = {}
        self.music_key = None
        self.music_chan = pygame.mixer.Channel(0) if self.ok else None
        self.rendered = {}          # key -> numpy loop, filled by a background thread
        if self.ok:
            pygame.mixer.set_reserved(1)
            keys = [('title', 104, False)] + [('play', 118 + i * 2, i >= 2) for i in range(11)]
            threading.Thread(target=self._prerender, args=(keys,), daemon=True).start()

    def _prerender(self, keys):
        import time as _t
        for k in keys:
            if k not in self.rendered:
                self.rendered[k] = render_music(*k)
                _t.sleep(0.05)            # leave the game loop plenty of room

    def play(self, name):
        if self.ok and not self.muted and not self.demo:
            self.sfx[name].play()

    def music(self, key, volume):
        """key: None (off) or (mode, bpm, hot)."""
        if not self.ok:
            return
        if key != self.music_key:
            self.music_key = key
            if key is None:
                self.music_chan.fadeout(400)
            else:
                if key not in self.music_cache:
                    arr = self.rendered.get(key)
                    self.music_cache[key] = make_sound(arr if arr is not None else render_music(*key))
                self.music_chan.play(self.music_cache[key], loops=-1, fade_ms=300)
        if key is not None:
            self.music_chan.set_volume(min(1.0, volume * GAIN * MUSIC_TRIM))
