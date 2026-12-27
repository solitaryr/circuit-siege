# AGENTS.md: project handoff and working rules

This file is for any AI coding assistant (or human) picking up this project. It
records the decisions made so far, the conventions to follow, and the release
workflow. Read it before making changes. `README.md`, `python/README.md` and
`CHANGELOG.md` have the full player-facing details.

Last updated: 2026-12-27, at release **v1.9.1**.

---

## 1. What this project is

**Circuit Siege** is an **original** lane-grid arcade shooter. You fly a security
drone along the traces of a circuit board (an 11 × 9 grid of lanes), shoot
intruder programs that warp in from the edges, recharge at a core, collect
bonuses, avoid hazards and survive waves.

- Repository: `github.com/solitaryr/circuit-siege` (branch `main`).
- Live site: https://solitaryr.github.io/circuit-siege/ (GitHub Pages, from `html/`).
- Author/owner: Galen Johnson (GitHub `solitaryr`). Licence: MIT, `© 2026 Galen Johnson`.

### Origin decision (important, do not reverse)
The owner first asked to recreate the 1981 game *Crossfire*. That was declined:
we don't recreate specific existing games, including their names, characters,
art, music, levels or look. We agreed on an **original game with similar lane-grid
mechanics** instead. So:

- Never port, copy, trace or imitate assets, levels, names or code from
  *Crossfire* or the files in `archive/`.
- `archive/` holds the original game's disk images and zips as reference only.
  It is **git-ignored and must never be committed or published**.
- New features must stay original: our own names, sprites, sounds and music.

---

## 2. Two versions, kept in parity

| Version | Location | Tech |
|---|---|---|
| Browser (primary) | `html/index.html` | One self-contained file: HTML5 canvas + JS + CSS. Web Audio for synthesized SFX and procedural music, Gamepad API, touch controls (pointer events), localStorage. No dependencies, no build step, no asset files. |
| Desktop | `python/` | Python 3 + pygame + numpy. Package `python/circuitsiege/`, launcher `python/circuit_siege.py` (also `python -m circuitsiege`). |

**Every gameplay or UI change goes into both versions**, with the same rules,
numbers and text where practical. The known, intended differences are:

- Python has no touch controls, so its two-player setup has no TOUCH device.
- Python music is pre-rendered loops (numpy), and its glow is approximated.
- Python's Reduce Flashing draws the invulnerable drone solid (the browser draws it translucent).
- The menus are ordered slightly differently.
- Python has Options → QUIT GAME and quits with Esc/Q on the title.

### Python package layout (lowest level first; each module imports only those above it)
`util.py` → `grid.py` → `tables.py` → `settings.py` → `audio.py` → `gfx.py` →
`pads.py` → `sprites.py` (SpritesMixin) → `screens.py` (ScreensMixin) →
`controls.py` (InputMixin) → `demo.py` (DemoMixin) → `game.py` (Game) → `app.py`.

Python gotchas:
- Read the render scale as `gfx.S`, never a copied value, because it changes on resize.
- Create surfaces with `gfx.opaque()`. Opaque XRGB surfaces fix transparency problems on Wayland.
- `Game` has solo shorthands (`player`, `score`, `lives`, `mine_stock`, `core`,
  `ai`) that point at player 1. These keep the tests and rules readable.

---

## 3. Approved balance: do not change unless asked

The owner said the balance "feels pretty balanced" on 2026-12-26. Treat these as fixed:

- **Intruder ladder** (`ETYPES`): Glitch LV1 100, Spectre LV2 150, Sentinel LV3 250,
  Daemon LV4 400, Corruptor LV5 650 (splits into two Shards, 50 each). Points are
  multiplied by the cycle. A hit that doesn't destroy is worth 10.
- **Mine Layer**: outside the ladder. One per wave from wave 2, always one hit,
  always 50 points. It lays a mine every 1–4 s (`LAY_MIN=1`, `LAY_MAX=4`); a
  destroyed enemy mine is worth 10.
- **Waves**: waves 1–5 cap at levels 1–5. Wave 6 restarts at Glitch in **cycle 2**,
  where intruders take 2 hits and the board changes palette; wave 11 starts cycle 3, and so on.
  Destroying an intruder replaces it with ONE intruder of the next level.
- **Pickups** (`ITEMS`): 8 bonuses (data, shield, rapid, freeze, emp, twin, mines,
  1UP) and 9 hazards (drain, slug, frenzy, lockout, swarm, blackout, stun,
  barrier, misfire), with their weights and durations as in the tables.
- Charge is 40, the core recharges in 6 s, and an extra drone comes every 10,000 points.

The tables are `ETYPES`, `PALETTES`, `ITEMS`, `DIFFICULTY` and
`GAMEPLAY_DEFAULTS`: near the top of `html/index.html`, and in
`python/circuitsiege/tables.py`. They must match between versions.

---

## 4. Feature decisions made with the owner (history of intent)

- **Fire modes**: Omni (IJKL fire in four directions, twin-stick style) or Facing
  (Space fires forward, Shift strafes). Keys can be remapped and are saved.
  The reserved keys can't be bound.
- **Gamepad** and **touch** support (touch on the web only). Touch controls
  appear only on coarse-pointer devices or after the first touch.
- **Continue** replays the wave you died on, keeping the cycle, with fresh
  drones and the score reset to zero.
- **Demo / attract mode**: starts after 25 s idle on the title and runs up to
  60 s. The pilot plays by the real rules: it shoots hazards, chases bonuses
  (`DEMO_BONUS_PULL=12`, `DEMO_BONUS_STEER=4`) and returns to the core when low.
  Any input ends it. The high score table shows for 8 s afterwards.
- **Hazards take effect when shot**, from any distance. There is an option to make
  shooting a hazard destroy it for +25 instead.
- **Stun** and **Barrier** hazards reuse the Freeze and Shield glyphs in hazard
  colours. The shield rams intruders: one hit per touch, with a 0.4 s cooldown.
- **Intruders and their bolts destroy bonuses** (on by default, switchable).
- **Options → Gameplay** toggles: Difficulty, Starting drones (3/5), Mine Layer,
  Shot hazards, Foes take bonuses, Friendly fire, Friendly fire effect, Screen
  shake, Reduce flashing, Demo mode, Reset to defaults.
- **High scores**: top 10 with 3-letter initials, wave, and a mode tag:
  difficulty E/N/H, plus `5` for five starting drones, plus `F` (co-op only)
  if friendly fire was on.

### Two-player co-op (v1.9.0), decided by the owner
- **Co-op with separate scores and drones.** The game continues while either
  player has drones.
- **Only one keyboard player.** The other player uses a gamepad or is the
  COMPUTER (the demo pilot). The two players never share a device, icon or colour.
- **Touch devices:** player 1 may use TOUCH, and player 2 must then use a gamepad
  or the computer. Two humans sharing a touch screen is disabled.
- **Friendly fire option** (default off), with effect **KILL (default) or STUN** (1 s).
  Shields block friendly hits. The **MISFIRE** hazard (co-op only) forces friendly fire on for 5 s.
- **Separate co-op high score table**: the team score, both players' initials
  (CPU for a computer player) and the mode tag. Left/Right switches between the
  SOLO and CO-OP tables.
- **Two cores** at grid (3,4) and (7,4) in co-op, one per player, coloured by
  owner. Either player may recharge at either. Solo has one core at (5,4).
- **Respawn** at your own core after 2.2 s, without stopping the game. Solo play
  still pauses on death.
- **Points** go to whoever made the hit (shot, mine, EMP, ram). Extra drones are earned per player.
- **Pickups**: personal effects are shield, rapid, twin, slug, stun, drain,
  mines, data and 1UP. Board-wide effects are freeze, EMP, frenzy, lockout (both
  cores), swarm, blackout (a light pool per drone) and barrier.
- Intruders target the nearest living drone.
- The title screen opens the setup with **2** (gamepad B, touch 2P button).

### Drone looks (v1.9.0 and v1.9.1)
- Icons: HEX (default), DART, DIAMOND, ORB. Colours: CYAN (default), GOLD, LIME,
  PINK, ORANGE, WHITE.
- Solo players pick them in **Options → Drone icon / Drone colour**. These are the
  same settings as player 1 on the TWO PLAYERS screen. If player 1 picks player
  2's icon or colour, player 2 switches to another.

---

## 5. Owner's working preferences (always follow)

1. **Keep both versions in parity** (see section 2).
2. **Update the docs with every change**: `README.md`, `python/README.md` if
   relevant, `CHANGELOG.md` under `## [Unreleased]`, and the affected
   **screenshots** in `screenshots/`.
3. **Commit and push only when asked.** The owner usually says
   "commit and push as X.Y.Z". Never commit unprompted.
4. Don't change the approved balance (section 3) unless asked.
5. Plain, precise writing in docs and the changelog.

---

## 6. Verification checklist (run before reporting work as done)

```sh
# Python tests (headless; dummy SDL drivers; temporary config directory)
cd python && python3 -m unittest discover -s tests      # 95 tests at v1.9.1, all must pass

# Browser: after ANY edit to html/index.html, refresh the CSP hashes
python3 -I tools/update_csp.py          # rewrites the hashes in the <meta> CSP
python3 -I tools/update_csp.py --check  # the deploy workflow runs this; it must pass
```

- `html/index.html` has a strict Content-Security-Policy meta tag with SHA-256
  hashes of the inline `<script>` and `<style>`. **If you forget to update the
  hashes, the live page won't run its script.**
- A syntax check for the web script:
  `node -e "const s=require('fs').readFileSync('html/index.html','utf8');new Function(s.match(/<script>([\s\S]*)<\/script>/)[1])"`
- **Headless browser testing technique** (used throughout):
  1. Make a copy of `index.html` with the CSP meta tag stripped.
  2. Replace `"use strict";` with
     `"use strict";window.requestAnimationFrame=f=>setTimeout(()=>f(performance.now()),16);`.
  3. Inject a driver `<script>` before `</body>` that calls game functions and `console.log('LOG', …)`.
  4. Run `google-chrome --headless=new --virtual-time-budget=N --enable-logging=stderr --v=0 file://…` and grep the output for `"LOG`.
  5. For screenshots, add `--window-size=716,624 --screenshot=out.png` (mobile: 844×390 and 390×844).

  Avoid driver variable names that clash with game globals (for example `last`).
- Python screenshots: render with the test support module (`tests/_support.py`
  `new_game()`), then `pygame.image.save(g.cv, ...)`. They are 696×604.
- Never open a real game window or touch the user's real settings file during
  tests. The tests set `XDG_CONFIG_HOME` to a temporary directory.

---

## 7. Release workflow ("commit and push as X.Y.Z")

1. In `CHANGELOG.md`, rename `## [Unreleased]` content into `## [X.Y.Z] - YYYY-MM-DD`
   and leave a fresh empty `## [Unreleased]` above it. Add the compare link at the
   bottom: `[X.Y.Z]: https://github.com/solitaryr/circuit-siege/compare/vPREV...vX.Y.Z`,
   and point `[Unreleased]` at `vX.Y.Z...HEAD`.
2. Bump `__version__` in `python/circuitsiege/__init__.py`.
3. Run the Python tests and `tools/update_csp.py --check`.
4. `git pull --ff-only`, `git add -A`, then commit with the message
   `Release X.Y.Z: <summary>`, a bullet body, and the attribution trailer the
   owner's tooling requires (previous commits end with a `Co-Authored-By:` line).
5. `git tag -a vX.Y.Z -m "Circuit Siege X.Y.Z"`, then
   `git push origin main` and `git push origin vX.Y.Z`.
6. Watch the Pages deploy (`gh run list --workflow pages.yml`) until it succeeds,
   then `curl` the live site and grep for a string from the change.

Environment notes:
- In the owner's shell, run `gh` as `env -u GITHUB_TOKEN -u GH_TOKEN gh …`,
  because a stale token in the environment overrides the logged-in account.
- The repo-local `git user.email` is the owner's **GitHub noreply address**.
  GitHub blocks pushes that expose a private email, and history was rewritten to
  the noreply address. Don't change this, and don't put a personal email in
  commits or files.
- Deploy: `.github/workflows/pages.yml` publishes `html/`. Its actions are pinned
  to commit SHAs, and it checks the CSP before publishing. Dependabot
  (`.github/dependabot.yml`) proposes weekly action updates. Auto-delete of
  head branches is on.

---

## 8. Code conventions

- Every source file starts with the SPDX header:
  `Copyright (c) 2026 Galen Johnson` / `SPDX-License-Identifier: MIT`
  (as `#` comments in Python, an HTML comment plus a JS comment in index.html).
  Both title screens show `© 2026 GALEN JOHNSON · MIT LICENSE`.
- Saved settings are **validated field by field** and are never blindly merged:
  browser `loadSettings()` and the score loaders; Python `settings.load_config()`,
  `clean_scores()` and `clean_coop_scores()`. Follow that pattern for any new saved field.
- Storage keys:
  - Browser localStorage: `circuitSiegeSettings`, `circuitSiegeScores`,
    `circuitSiegeCoopScores`, `circuitSiegeInitials`, `circuitSiegeInitialsP2`
    and `circuitSiegeHi` (legacy).
  - Python: one JSON file at `~/.config/circuit-siege/settings.json` (or
    `$XDG_CONFIG_HOME`), with keys including `scores`, `coopScores`, `setup`,
    `initials` and `initials2`.
- Blinking uses the `fl(rate, phase)` helper so Reduce Flashing can hold it steady.
- Options menus are looked up **by label**, not index. Python tests find items with
  `g.OPTIONS.index('…')`.
- Per-player state lives on player objects (`players[i]`: score, lives, ammo,
  mines, `fx`, dev, look). The board-wide timed effects are in the global `fx`.
  Bullets carry `by` (the shooter's player index) and mines carry `by` (the owner).
- `PLAYER_FX = shield, rapid, twin, slug, stun`. These are personal timed effects.

---

## 9. Ideas not done (only if the owner asks)

- A competitive (versus) two-player mode was offered; the owner chose co-op.
- Two humans sharing one touch screen was deliberately left out.
