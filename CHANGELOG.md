# Changelog

All notable changes to Circuit Siege are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).
Version numbers cover both the browser version (`html/`) and the Python version
(`python/`).

## [Unreleased]

## [1.5.0] - 2026-12-27

### Added
- New bonus **Twin** (both versions): for 8 seconds every shot also fires
  backwards along the same lane, like a Sentinel. Each trigger pull costs one
  charge, and the on-screen shot limit doubles for the pairs (12 with Rapid).
- New hazards (both versions), bringing the set to 7 bonuses and 6 hazards:
  - **Swarm:** two extra Glitches warp in at the edges, outside the wave
    count.
  - **Blackout:** for 6 seconds the board goes dark except for a pool of
    light around the drone.
- Python tests for the three new pickups (40 tests in total).

### Changed
- The title screen and the help page's bonuses and hazards list are respaced
  for 13 pickups, and the title screen's pickup icons are 25% smaller.

## [1.4.0] - 2026-12-27

### Added
- MIT license, copyright notices in every source file, a copyright line on the
  title screen of both versions, and this changelog.
- Python: a headless test suite (`python/tests/`, 37 tests) covering movement,
  waves and cycles, scoring, every bonus and hazard, tap memory, cross-lane
  shots, key remapping, the game over menu, quitting, gamepad stuck-input
  filtering, settings validation, demo mode, rendering and audio.

### Changed
- Python: the 2,685-line `circuit_siege.py` is now the `circuitsiege/` package
  of 13 modules (tables, grid, audio, graphics, gamepads, sprites, screens,
  controls, demo, game, app). `circuit_siege.py` remains as a launcher, and
  `python -m circuitsiege` also works. Behaviour is unchanged: a fixed-seed
  replay and rendered-frame fingerprints are identical to the single file.

## [1.3.0] - 2026-12-27

### Added
- Demo (attract) mode in both versions.
  - After 25 seconds on the title screen, a computer pilot plays a real game
    for up to 60 seconds. It starts on a random wave from 2 to 5, shoots
    lane-aligned intruders, bolts and hazards, dodges, collects bonuses and
    recharges at the core.
  - Any key, gamepad press, stick movement, tap or click returns to the title,
    and that input is swallowed.
  - Demo games never change the high score or settings, and sound effects are
    muted.

### Changed
- Deployment: Dependabot updated the pinned GitHub Actions (checkout 7.0.1,
  configure-pages 6.0.0, upload-pages-artifact 5.0.1, deploy-pages 5.0.1).
  Merged branches are now deleted automatically.

## [1.2.0] - 2026-12-26

### Security
- Browser: saved settings are loaded field by field with type and range
  checks, key codes must be well formed and not reserved, the binding map has
  no prototype, and the high score is sanitized.
- Browser: a strict Content-Security-Policy allows only the page's own inline
  script and stylesheet, identified by SHA-256 hashes. `tools/update_csp.py`
  refreshes the hashes, and the deploy workflow refuses to publish a stale
  policy.
- Deployment: GitHub Actions pinned to full commit SHAs, checkout without
  persisted credentials, and Dependabot for weekly action updates.
- Repository history rewritten so commits use a GitHub noreply address.

## [1.1.0] - 2026-12-26

### Added
- Python / pygame desktop version (`python/`), with:
  - the same rules, balance and screens
  - procedural graphics drawn at the window's native resolution
  - synthesized sound effects and music
  - keyboard remapping and gamepad support
  - a resizable window and fullscreen (F11)
  - quitting with Esc or Q, or Options > Quit game
  - a `--debug-input` diagnostic mode and a `--no-gamepad` option
- Python: gamepad calibration and stuck-input filtering. Non-gamepad devices
  are ignored, axes resting at an extreme are disregarded, and inputs held at
  connection time are ignored until released.

### Fixed
- Fire-key taps are remembered for 0.35 seconds, so a quick press still fires
  even if it is released before the next update (both versions).
- A cross-lane shot taken while moving now fires at the next junction.
  Previously the drone glided through junctions without firing (both
  versions).
- Python on Wayland: the canvas and boards are explicitly opaque, which fixes
  black boxes around sprites and translucent shapes drawing solid.

## [1.0.0] - 2026-12-26

First public release of the browser version, playable at
<https://solitaryr.github.io/circuit-siege/>.

### Added
- Single-file HTML5 game:
  - an 11 × 9 circuit-board grid
  - lane-only movement and firing
  - limited charge, recharged at the central core
- Five intruder levels: Glitch 100, Spectre 150, Sentinel 250, Daemon 400 and
  Corruptor 650 points, plus Shards (50).
  - Destroying an intruder brings in one replacement of the next level.
  - Waves follow the ladder: wave 1 tops out at Glitch, and wave 5 at
    Corruptor.
  - Wave 6 starts the next cycle, where every intruder takes as many hits as
    its cycle and is drawn in that cycle's colour palette (Neon, Inferno,
    Toxic, Ultraviolet).
- Six bonuses (Data, Shield, Rapid, Freeze, EMP, 1UP) and four hazards (Drain,
  Slug, Frenzy, Lockout). Hazards can be shot.
- Omni and facing fire modes, and remappable keys with primary and alternate
  slots.
- Gamepad support (standard layout) and on-screen touch controls for phones
  and tablets.
- A procedural synthwave soundtrack with a volume setting, and synthesized
  sound effects that can be switched off.
- A game over menu with Continue, Restart and Title screen.
- A three-page how-to-play screen and an options menu.
- Deployment to GitHub Pages via GitHub Actions.

[Unreleased]: https://github.com/solitaryr/circuit-siege/compare/v1.5.0...HEAD
[1.5.0]: https://github.com/solitaryr/circuit-siege/compare/v1.4.0...v1.5.0
[1.4.0]: https://github.com/solitaryr/circuit-siege/compare/v1.3.0...v1.4.0
[1.3.0]: https://github.com/solitaryr/circuit-siege/compare/v1.2.0...v1.3.0
[1.2.0]: https://github.com/solitaryr/circuit-siege/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/solitaryr/circuit-siege/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/solitaryr/circuit-siege/releases/tag/v1.0.0
