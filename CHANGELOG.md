# Changelog

All notable changes to Circuit Siege are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).
Version numbers cover both the browser version (`html/`) and the Python version
(`python/`).

## [Unreleased]

## [1.9.2] - 2026-12-27

### Added
- `AGENTS.md`: a handoff file for AI coding assistants, with the project's
  decisions, conventions, verification steps and release workflow.

### Changed
- Browser: pinch-zoom and double-tap zoom are disabled on phones and tablets,
  including iOS Safari, which ignores the viewport's `user-scalable=no`. Page
  overscroll is disabled too. Two-finger twin-stick play is unaffected. (The
  Python version has no touch input, so nothing changes there.)

## [1.9.1] - 2026-12-27

### Added
- **Options → Drone colour** (both versions): solo players pick their drone's
  colour (cyan by default), which also colours their shots and core. It is
  player 1's colour in co-op too, and player 2 switches colour if the two would
  match. The preview follows whichever drone row is selected.

## [1.9.0] - 2026-12-27

### Added
- **Two-player co-op** (both versions). Press **2** on the title screen
  (gamepad **B**, touch **2P**) to open the **TWO PLAYERS** setup screen.
  - **Controls:** each player chooses Keyboard, Gamepad 1-4 or Computer (the
    demo pilot). Only one player can use the keyboard, and each gamepad drives
    only its own player. In the browser on a touch screen, player 1 can choose
    Touch; player 2 then uses a gamepad or the computer.
  - **Looks:** each player chooses a drone icon (Hex, Dart, Diamond, Orb) and a
    colour. The two always differ. Player 1's choices also apply in solo games.
  - **Rules:** separate scores, drones, charge, mines and extra drones, with
    points going to whoever made the hit. There are two cores, one per player,
    for starting and respawning, and either player can recharge at either.
    A lost drone respawns after about 2 seconds without stopping the game, and
    the game ends when both players are out. Intruders target the nearest
    drone.
  - **Pickups:** personal effects (Shield, Rapid, Twin, Mines, Data, 1UP,
    Drain, Slug, Stun) go to whoever took them. Board effects (Freeze, EMP,
    Frenzy, Lockout on both cores, Swarm, Blackout, Barrier) affect everyone.
  - **HUD:** a split co-op layout, with P1/P2 labels on the drones and each
    player's colour on their shots, core and effect timers.
- **Options → Drone icon** (both versions): solo players pick their drone's
  shape, Hex by default, with a preview beside the choice. It is player 1's icon
  in co-op too.
- **Options → Gameplay → Friendly fire** (off by default) and **Friendly fire
  effect**: Kill (default) or Stun for 1 second. Shields block friendly hits.
- **Misfire** hazard (co-op only): friendly fire is on for 5 seconds whatever
  the setting.
- **Co-op high score table**, with the team score and both players' initials
  (CPU for a computer player). Each human enters initials in turn, and
  Left/Right switches between the solo and co-op tables. Co-op mode tags add
  **F** when friendly fire was on.
- A fourth How to play page covers two players.
- Python tests for co-op and the drone icon option (95 tests in total).

### Changed
- The browser version reads every connected gamepad, not just the first.
- The touch top bar has a **2P** button on the title screen.

### Fixed
- The game over screen's Continue description now shows the Starting drones
  setting instead of always saying 3.

## [1.8.0] - 2026-12-27

### Added
- **Options → GAMEPLAY** submenu (both versions), saved with your settings and
  with Reset to defaults:
  - **Difficulty** Easy / Normal / Hard: scales intruder speed, fire rate and
    bolt speed. Points don't change.
  - **Starting drones** 3 / 5.
  - **Mine Layer** on / off.
  - **Shot hazards** Trigger / Destroy +25.
  - **Foes take bonuses** on / off.
  - **Screen shake** on / off.
  - **Reduce flashing** on / off.
  - **Demo mode** on / off.
- The high score table gains a **MODE** column: the difficulty letter, with 5
  added for five starting drones.
- Python tests for the gameplay options and bonus destruction (76 tests in
  total).

### Changed
- Intruders and their bolts now destroy bonuses (both versions; on by default
  and switchable in Options → GAMEPLAY). An intruder touching a bonus, or an
  enemy bolt hitting one, removes it with a "LOST" note, and the bolt is used
  up. Hazards are left alone, and phased Spectres pass over bonuses. The help
  page's pickup notes mention this.
- Python: the Options menus are looked up by item name instead of position.

## [1.7.0] - 2026-12-27

### Added
- New hazards (both versions), bringing the set to 8 bonuses and 8 hazards:
  - **Stun:** freezes your drone for 1 second, with no moving or shooting.
  - **Barrier:** every intruder on the board gets a one-hit shield for 3
    seconds. The first hit, from a shot, mine, EMP or ram, only breaks it.
  - Stun reuses the Freeze snowflake and Barrier the Shield emblem, drawn in
    hazard colours.
- **High score table** (both versions): the top 10 scores with 3-letter
  initials and the wave reached.
  - A qualifying score asks for initials at game over: type them, or use
    Up/Down and Left/Right (also D-pad or touch stick), then confirm.
  - The table opens from Options → High scores, and shows after each demo in
    the attract loop.
  - The previous single high score is carried over as the first entry.
- Python tests for Stun, Barrier, shield ramming and the high score table (64
  tests in total).

### Changed
- **Shield bonus:** ramming an intruder now damages it as if it were shot (one
  hit per touch, 0.4 s per intruder), while the drone stays invulnerable.
- Title screen and help page respaced for 16 pickups. The Options menus gain
  High scores.

## [1.6.1] - 2026-12-27

### Added
- Quit from the pause screen (both versions): **Q** returns to the title, and
  so does gamepad **Back/Select**.
  - The browser version's Options menu gains **QUIT TO TITLE** for touch
    players.
  - Q is now a reserved key in the browser version, as it already was in
    Python. A saved binding to Q becomes unassigned.

### Changed
- **Shooting a hazard sets it off** from any distance, exactly as if it were
  touched, and no longer scores 25. The title screen, help page and README say
  so. The demo pilot still shoots hazards lined up with it, as a player might,
  and takes the consequences.
- Python tests updated for both changes (56 tests in total).

## [1.6.0] - 2026-12-27

### Added
- New bonus **Mines** (both versions): adds 3 mines to a stock of up to 9,
  shown in the HUD. The stock carries over when you lose a drone.
  - Drop a mine where the drone is with the new remappable **DROP MINE**
    action: **E** by default, gamepad RB/LB (omni) or X (facing), or a touch
    **MINE** button that appears while you have mines.
  - A mine arms after 0.5 s. When an intruder touches it, it hits every
    intruder within about one cell twice. Phased Spectres float over mines,
    and mines never hurt the drone.
  - The demo pilot drops mines when an intruder closes in.
- New intruder, the **Mine Layer** (both versions). One warps in each wave from
  wave 2, and it must be destroyed before the wave can end.
  - It is always destroyed in one shot, whatever the cycle, and is always worth
    50 points: no cycle multiplier and no replacement.
  - It drops an enemy mine every 1–4 seconds; a drop that's blocked retries
    after 0.5 s.
- **Enemy mines:** they arm after 0.6 s, and an armed one destroys the drone on
  contact (a Shield absorbs it). Shooting one scores 10, and your own mine
  blasts and an EMP clear them too. Intruders pass over them. At most 8 can be
  on the board, and they're cleared at the start of each wave. The demo pilot
  avoids and shoots them.
- Python tests for mines, the Mine Layer and enemy mines, gamepad mine
  dropping, saved key bindings that clash with a new default, and a
  regression test that shot hazards never take effect (55 tests in total).

### Changed
- Title screen: bonuses (left) and hazards (right) are split into two rows
  each, with their icons back up to 0.75 scale. The Mine Layer joins the
  intruder row.
- The demo pilot goes after bonuses much more: a stronger pull when it's close
  to one, plus a steady pull toward the nearest bonus. Over 20 test demos it
  collected 52% of the bonuses offered, up from 30%, with no extra drones
  lost.
- When loading settings, a key bound to more than one action is kept only by
  the first one, so a newly added default like DROP MINE = E never clashes
  with an existing custom binding.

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

[Unreleased]: https://github.com/solitaryr/circuit-siege/compare/v1.9.2...HEAD
[1.9.2]: https://github.com/solitaryr/circuit-siege/compare/v1.9.1...v1.9.2
[1.9.1]: https://github.com/solitaryr/circuit-siege/compare/v1.9.0...v1.9.1
[1.9.0]: https://github.com/solitaryr/circuit-siege/compare/v1.8.0...v1.9.0
[1.8.0]: https://github.com/solitaryr/circuit-siege/compare/v1.7.0...v1.8.0
[1.7.0]: https://github.com/solitaryr/circuit-siege/compare/v1.6.1...v1.7.0
[1.6.1]: https://github.com/solitaryr/circuit-siege/compare/v1.6.0...v1.6.1
[1.6.0]: https://github.com/solitaryr/circuit-siege/compare/v1.5.0...v1.6.0
[1.5.0]: https://github.com/solitaryr/circuit-siege/compare/v1.4.0...v1.5.0
[1.4.0]: https://github.com/solitaryr/circuit-siege/compare/v1.3.0...v1.4.0
[1.3.0]: https://github.com/solitaryr/circuit-siege/compare/v1.2.0...v1.3.0
[1.2.0]: https://github.com/solitaryr/circuit-siege/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/solitaryr/circuit-siege/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/solitaryr/circuit-siege/releases/tag/v1.0.0
