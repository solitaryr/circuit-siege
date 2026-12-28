# Circuit Siege

**▶ Play it in your browser: https://solitaryr.github.io/circuit-siege/** (desktop, gamepad or phone)

An original lane-grid arcade shooter for the browser. You are a security drone
patrolling the traces of a circuit board. Intruder programs warp in from the
edges. You can only move and shoot along the traces, your charge is limited,
and the only place to recharge is the core in the middle of the board.

![Gameplay](screenshots/gameplay.png)

## Running the game

The whole game is one self-contained file: `html/index.html`. It has no
dependencies, no build step and no asset files. Graphics are drawn on a canvas,
and both the sound effects and the background music are synthesized live with
Web Audio.

Open it directly in any modern browser:

```sh
xdg-open html/index.html        # Linux
open html/index.html            # macOS
```

Or serve it locally:

```sh
python3 -m http.server -d html 8000   # then visit http://localhost:8000
```

Press **Enter** (or **Start** on a gamepad) on the title screen to start a
one-player game. Press **2** (gamepad **B**, touch **2P**) to set up a
[two-player co-op game](#two-players-co-op).

![Title screen](screenshots/title.png)

### Demo mode

If the title screen is left alone for **25 seconds**, the game starts playing
itself.

- **How the pilot plays:** it starts on a random wave from 2 to 5 and plays by
  the normal rules. It shoots intruders lined up with it, shoots down incoming
  bolts and hazards, dodges, collects bonuses, and goes back to the core when
  its charge runs low.
- **On screen:** a pulsing **DEMO** label and **PRESS ANY KEY TO PLAY**.
  Sound effects are muted, but the music keeps playing.
- **Ending it:** any key, gamepad button, stick movement, tap or click returns
  you to the title screen. That input is swallowed, so it doesn't also start a
  game.
- **On its own:** the demo also ends after 60 seconds, or when the pilot runs
  out of drones, and the title-then-demo cycle repeats.
- **No effect on your records:** demo games never change your high score or
  settings.

![Demo mode](screenshots/demo.png)

### Python version (desktop)

There's also a desktop version written in Python with pygame, in
[`python/`](python/README.md). It plays the same, and supports keyboard
(remappable) and gamepad:

```sh
cd python
pip install -r requirements.txt
python circuit_siege.py
```

## Two players (co-op)

Two players can defend the board together, in both versions. Press **2** on the
title screen (gamepad **B**, or the **2P** button on a touch screen) to open the
**TWO PLAYERS** setup screen. For each player, choose:

- **Controls:** **KEYBOARD**, **GAMEPAD 1-4**, or **COMPUTER** (the demo pilot
  flies the drone). Only one player can use the keyboard, and the two players
  can't share a gamepad. In the browser on a touch screen, player 1 can also
  choose **TOUCH**. Player 2 then uses a gamepad or the computer, because two
  people can't share the on-screen controls.
- **Icon:** HEX, DART, DIAMOND or ORB.
- **Colour:** cyan, gold, lime, pink, orange or white.

The two players always differ in icon and colour, and in solo games player 1's
icon and colour are used too. Solo players can also change them from
**Options → Drone icon / Drone colour**. If either matches player 2's, player 2
switches to another one. **START GAME** begins. It checks that any chosen
gamepad is connected. Your choices are saved.

![Two-player setup](screenshots/two-players.png)

How co-op works:

- **Separate scores, drones, charge and mines.** Points go to whoever made the
  hit (shot, mine, EMP or shield ram). Each player earns their own extra drone
  every 10,000 points and gets their own wave bonus.
- **Two cores.** Each player starts and respawns at their own core, drawn in
  their colour, to the left and right of centre. Either player can recharge at
  either core.
- **Respawning.** Losing a drone doesn't stop the game. The drone comes back at
  its core after about 2 seconds while that player has drones left. The game
  ends when both players are out. **Continue** gives both players fresh drones.
- **Intruders** hunt and shoot at the nearest drone.
- **Pickups.** Shield, Rapid, Twin, Mines, Data, 1UP, Drain, Slug and Stun
  affect only the player who took them (or shot the hazard). Freeze, EMP,
  Frenzy, Lockout (both cores), Swarm, Blackout and Barrier affect the whole
  board. Blackout leaves a pool of light around each drone.
- **Friendly fire** is off by default: shots pass through your partner. Turn it
  on in **Options → Gameplay → Friendly fire**, and choose its **effect**:
  **Kill** (the default) destroys the partner's drone; **Stun** freezes it for
  1 second. A shield blocks friendly hits. The **Misfire** hazard, which only
  appears in co-op, turns friendly fire on for 5 seconds whatever the setting.
- **HUD.** Player 1's score, drones, mines and charge are on the left, player
  2's on the right, with the co-op high score and the wave in the middle. Each
  drone is labelled **P1** or **P2**, and in the footer each player's own timed
  effects show their seconds in that player's colour.
- **High scores.** Co-op games have their own top 10 table. It records the team
  score with both players' initials (**CPU** for a computer player). Each human
  enters initials in turn.

![Co-op game](screenshots/coop.png)

## Controls

These are the defaults. Movement and firing keys can be reassigned in
**Options → Controls** (see [Remapping keys](#remapping-keys)).

| Action | Keys |
|---|---|
| Move | Arrow keys or **W A S D** |
| Fire (Omni mode, default) | **I J K L** fire up / left / down / right |
| Fire (Facing mode) | **Space** fires the way you are facing |
| Strafe (Facing mode) | Hold **Shift** to keep your facing while moving |
| Drop a mine | **E** (when you have mines from the Mines bonus) |
| Pause / resume | **P** or **Esc** |
| Quit to the title (while paused) | **Q**, or Options → **Quit to title** |
| How to play | **H** |
| Options | **O** |
| Sound effects on / off | **M** |
| Music on / off | **N** |
| Start game | **Enter** or **Space** on the title screen |
| Game over menu | **Up / Down** to choose *Continue*, *Restart* or *Title screen*, **Enter** to confirm, **Esc** goes straight to the title screen |

### Gamepad

Plug in (or pair) a controller and press any button. A *Controller connected*
message appears, and the on-screen hints switch to gamepad buttons whenever you
use the pad. Any controller the browser reports with the standard layout works,
including Xbox, PlayStation, Switch Pro and most USB pads. Button names below
use the Xbox layout.

| Action | Gamepad |
|---|---|
| Move | **D-pad** or **left stick** |
| Fire (Omni mode) | **Right stick**, or the face buttons as a direction diamond: **Y** up, **X** left, **A** down, **B** right |
| Fire (Facing mode) | **A**, **RB** or **RT** |
| Strafe (Facing mode) | **LB** or **LT** |
| Drop a mine | **RB** or **LB** (Omni mode) · **X** (Facing mode) |
| Start game / pause / resume | **Start** |
| Options | **Back / Select / Share** on the title or in game, **X** on the title and pause screens |
| Quit to the title (while paused) | **Back / Select / Share** |
| How to play | **Y** on the title and pause screens |
| Menus | **D-pad / left stick** to navigate (holding repeats), **A** to confirm, **B** to go back |
| Game over menu | **D-pad** to choose, **A** to confirm, **B** goes to the title screen |

The gamepad layout is fixed, and key remapping applies to the keyboard only.
Unplugging the controller mid-game pauses the game. Some browsers don't count
a gamepad press as the interaction that unlocks audio, so if the game is
silent, press any keyboard key once.

### Touch screens (phones and tablets)

On phones and tablets, on-screen controls appear automatically. Desktops and
laptops never show them, unless you actually touch the screen.

Pinch-zoom and double-tap zoom are turned off, so stray gestures don't zoom or
scroll the page mid-game. You can still use both thumbs at once for movement
and firing.

| Control | What it does |
|---|---|
| **Left stick** | Move, and navigate menus |
| **Right stick** (Omni mode) | Fire in the direction you push |
| **FIRE / STRAFE** buttons (Facing mode) | Fire forward / hold to strafe |
| **MINE ×n** button | Drop a mine. It appears above the fire controls only while you have mines. |
| **OK / BACK** buttons (menus, title, game over) | Confirm / go back. OK also resumes from pause. |
| Top bar | **II** pause · **?** how to play · **⚙** options · **2P** two players (title screen only) · **⛶** fullscreen |

Tap the game screen to start from the title, or to resume from pause. In
portrait the game sits at the top with the controls underneath. In landscape
the controls sit on either side of the board, which is the better way to
play. The on-screen hints switch to touch wording when you use the touch
controls.

In a co-op game on a touch screen, player 1 plays by touch and player 2 uses a
gamepad or the computer. The screenshots below show such a game.

| Landscape | Portrait |
|---|---|
| ![Mobile landscape](screenshots/mobile-landscape.png) | ![Mobile portrait](screenshots/mobile-portrait.png) |

### Fire modes

Pick one in the **Options** menu (press **O**). The Options menu also sets the
music volume (Off / Low / Med / High), turns sound effects on or off, and picks
your **drone icon** (Hex by default, or Dart, Diamond or Orb) and **drone
colour** (cyan by default, or gold, lime, pink, orange or white), with a preview
beside the choice. These are also player 1's icon and colour in co-op.

- **Omni (I J K L):** fire in any of the four directions while moving
  however you like, twin-stick style. Your drone turns to face its shots.
- **Facing (Space):** classic one-button firing. Shots go the way the drone
  faces, which is the way it last moved. Hold **Shift** to strafe.

Shots only travel along traces. If you fire across a lane while between
junctions (for example, firing up while moving along a horizontal trace), the
shot goes off as soon as you reach the next junction.

![Options menu](screenshots/options.png)

### Remapping keys

Open **Options** (press **O**) and choose **Controls → Configure**. You can
assign these actions, each with a primary key and an alternate key:

| Action | Default primary | Default alternate | Used in |
|---|---|---|---|
| Move up / down / left / right | Arrow keys | W / S / A / D | both modes |
| Fire up / down / left / right | I / K / J / L | — | Omni mode |
| Fire forward | Space | — | Facing mode |
| Strafe | Left Shift | Right Shift | Facing mode |
| Drop mine | E | — | both modes |

- **Up / Down** picks an action, **Left / Right** picks the primary or
  alternate slot, and **Enter** then waits for you to press the new key.
- **Esc** cancels while waiting, and **Delete / Backspace** clears a slot.
- Each key can only do one thing. If you assign a key that is already in use,
  it is removed from its old action, and the screen tells you which one.
- **Esc, Enter, P, H, O, M** and **N** are reserved for the menus and toggles,
  so they can't be assigned. The arrow keys always navigate menus, even if
  you've moved them to other actions.
- **Reset to defaults** restores the table above.
- The on-screen hints (title, footer, help screen) always show your current
  keys.

![Controls screen](screenshots/controls.png)

Settings, key bindings and your high score are saved in the browser's local
storage.

### Gameplay options

**Options → Gameplay** holds the settings that change how the game plays. They're
saved with your other settings, and **Reset to defaults** restores all of them.

| Setting | Choices (default first) | Effect |
|---|---|---|
| **Difficulty** | Normal · Hard · Easy | Hard makes intruders 20% faster, with bolts 15% faster and fired more often. Easy is 20% slower, with slower, rarer bolts. Point values don't change. |
| **Starting drones** | 3 · 5 | Drones at the start of a game and after Continue. |
| **Mine Layer** | On · Off | Whether a Mine Layer warps in each wave from wave 2. |
| **Shot hazards** | Trigger · Destroy +25 | Trigger: shooting a hazard sets it off. Destroy: shooting one removes it safely for 25 points (the original rule). |
| **Foes take bonuses** | On · Off | Whether intruders and their bolts destroy bonuses they touch. |
| **Friendly fire** | Off · On | Two players: whether your shots hit your partner. |
| **Friendly fire effect** | Kill · Stun | What a friendly hit does: destroy the drone, or freeze it for 1 second. A shield blocks either. |
| **Screen shake** | On · Off | The board shaking on explosions and hits. |
| **Reduce flashing** | Off · On | Holds blinking, flicker and jitter steady, for light-sensitive players. The invulnerable drone stays visible instead of blinking (translucent in the browser, solid in Python), and warnings stay lit. |
| **Demo mode** | On · Off | Whether the game plays itself after 25 seconds on the title screen. |

High scores record the mode they were set in: **E**, **N** or **H** for the
difficulty, with **5** added for five starting drones (for example **H5**).
Co-op scores add **F** if friendly fire was on (for example **NF**).

![Gameplay options](screenshots/gameplay-options.png)

### Music

The game has an original synthwave soundtrack, generated note by note at
runtime (no audio files). It is an 8-bar loop in A minor with drums, bass,
arpeggio, pad and lead:

- The title screen plays a calm version without drums or bass.
- In game the full band plays, and the tempo rises with each wave. From wave 3
  the hi-hats double up, and the lead melody comes in on every other pass.
- The music quietens while paused or in a menu, drops briefly when you lose a
  drone, and stops at game over.

Browsers only allow audio after you interact with the page, so the music starts
on your first key press.

## How to play

Press **H** in-game for this reference at any time. It has four pages:
controls, intruders, bonuses and hazards, and two players. Use **Left / Right**
to turn the page.

![How to play: controls](screenshots/help.png)

### Goal

Each wave sends a fixed number of intruders onto the board. Destroy all of them
to secure the board and start the next, harder wave. Each wave has more
intruders, and they move faster, chase harder and shoot more often. You start
with 3 drones. Lose them all and the system is compromised.

### Game over

When your last drone is destroyed you get three choices:

| Choice | What happens |
|---|---|
| **Continue** (default) | Replay the wave you died on with 3 fresh drones. The system cycle (palette and hits per intruder) is kept, the score resets to 0, and your high score is safe. You can continue as many times as you like. |
| **Restart** | A brand-new game from wave 1, cycle 1. |
| **Title screen** | Back to the title. |

The line under the menu describes the highlighted choice. Input is ignored for
about a second first, so frantic firing at the moment you die doesn't skip
past your final score.

![Game over](screenshots/gameover.png)

### Intruders

There are five levels of intruder, plus the Shards that Corruptors break into and the Mine Layer.

| Level | Intruder | Points | Behaviour |
|---|---|---|---|
| 1 | **Glitch** (flickering diamond) | 100 | The basic intruder. Shoots along lanes when it lines up with you. |
| 2 | **Spectre** (spinning wireframe crystal) | 150 | **Phases out** for about a second every few seconds. While phased it is almost invisible, can't shoot or ram you, and your shots pass straight through it. It dims just before it phases. |
| 3 | **Sentinel** (hexagon turret) | 250 | Slow and heavy. Fires **forward and backward** along its lane at the same time. |
| 4 | **Daemon** (hexagram with a glowing eye) | 400 | The fastest hunter. Fires **high-velocity bolts** and often. |
| 5 | **Corruptor** (spiked star) | 650 | The top of the ladder. Aggressive, with rapid fire. **Splits into two Shards** when destroyed. |
| – | **Shard** (dart) | 50 | A fragment of a Corruptor. Fast and fragile, and doesn't shoot, but ramming you still costs a drone. Shards are never replaced. |
| – | **Mine Layer** (squat carrier) | 50 | Appears once per wave from wave 2, after the first couple of intruders, and must be destroyed before the wave can end. Always destroyed in **one shot** whatever the cycle, and always worth **50** (no cycle multiplier, and no replacement). It wanders without shooting, but drops an **enemy mine** every **1–4 seconds**. |

Points are multiplied by the intruder's **cycle** (see below), so a cycle-3
Corruptor is worth 1,950. Intruders show a warp-in ring for about a second
before they become active and dangerous.

![How to play: intruders](screenshots/help-intruders.png)

**Enemy mines** (red, spiked) arm after about half a second.
- Touching an armed one destroys your drone. A Shield absorbs it.
- **Shooting one destroys it for 10 points.** Your own mine blasts and an EMP
  also clear them, for 10 each.
- Intruders pass over them safely.
- At most 8 can be on the board at once, and they're cleared at the start of
  each wave.

### Waves, replacement and cycles

**Destroying an intruder replaces it with one intruder of the next level**,
which warps in at the edge of the board. The other intruders are not affected.

> Glitch → Spectre → Sentinel → Daemon → Corruptor

**Waves follow the same ladder.** Each wave sets the highest level a
replacement can reach, and replacements for intruders already at the cap stay
at the cap. After the Corruptor wave, the ladder starts over at Glitch in the
next **cycle**:

| Wave | Highest level | Cycle |
|---|---|---|
| 1 | Glitch | 1 |
| 2 | Spectre | 1 |
| 3 | Sentinel | 1 |
| 4 | Daemon | 1 |
| 5 | Corruptor | 1 |
| 6–10 | Glitch → Corruptor again | 2 |
| 11–15 | Glitch → Corruptor again | 3 |

- **Hits = cycle:** cycle 1 intruders die in one hit, cycle 2 in two, cycle 3
  in three, and so on. Hardened intruders show small pips above them for
  their remaining hits. Each hit that doesn't destroy one scores 10.
- **New palette each cycle:** when a cycle begins, the board fades to a new
  colour scheme and the intruders take on its colours.

| Cycle | Palette | Hits |
|---|---|---|
| 1 | Neon (cyan board) | 1 |
| 2 | Inferno (orange) | 2 |
| 3 | Toxic (green) | 3 |
| 4 | Ultraviolet (purple) | 4 |
| 5+ | palettes repeat | 5+ |

- The wave banner announces each new threat, and the footer shows the wave's
  highest level and the current cycle.
- On the Daemon and Corruptor waves, some new intruders arrive a level or two
  up the ladder instead of as Glitches, so the top level actually shows up.
- Waves in later cycles have more intruders.

![Cycle 2: Inferno palette](screenshots/gameplay.png)

*Wave 9 (cycle 2), with a shield around the drone, a Frenzy hazard active (red
auras), two Rapid bonuses and a Drain hazard on the board. Active effect timers
appear in the bottom-right corner.*

### Bonuses and hazards

Pickups appear at random junctions, at most two at a time, and vanish after 8
seconds, blinking first. **Bonuses** have round frames. **Hazards** are red
diamonds: **avoid them**. Shooting a hazard sets it off, from any distance,
exactly as if you had touched it. Your shots pass over bonuses.
**Intruders compete for bonuses too:** an intruder touching a bonus, or an
enemy bolt hitting one, destroys it ("LOST"), and the bolt is used up.
Hazards are left alone. To keep bonuses safe from intruders, turn off **Options → Gameplay →
Foes take bonuses**; enemy bolts then pass over them too.

| Bonus | Effect |
|---|---|
| **Data** ($) | Bonus points: 250 + 50 × wave. |
| **Shield** | A hexagonal shield surrounds your drone for **8 seconds**, absorbing every enemy bolt and ram. **Ramming an intruder damages it as if you'd shot it**: one hit per touch, and the same intruder can be rammed again after 0.4 s. You stay invulnerable throughout. The shield flickers just before it drops. |
| **Rapid** (lightning) | For 8 seconds: double fire rate, up to 6 shots on screen, and no charge used. |
| **Freeze** (snowflake) | Intruders and their bolts freeze solid for 4 seconds, and no new intruders warp in. Your shots still fly. |
| **EMP** | Wipes every enemy bolt off the board and hits every intruder once. In cycle 1 that destroys them all, and each one destroyed still brings in a replacement. |
| **Mines** (spiked mine) | Adds **3 mines** to your stock (up to 9), shown as **MINES n** in the HUD. The stock carries over when you lose a drone. Drop one with **E**, gamepad **RB/LB** (Omni) or **X** (Facing), or the touch **MINE** button. A mine arms after half a second. When an intruder touches it, it hits every intruder within about one cell **twice**, destroying cycle-1 and cycle-2 intruders and denting tougher ones. Phased Spectres float over mines, and mines never hurt your drone. |
| **Twin** (double arrow) | For 8 seconds every shot also fires **backwards** along the same lane, like a Sentinel. Each trigger pull costs one charge, and the shot limit doubles for the pairs. Works with Rapid. |
| **1UP** | An extra drone. Rare. |

| Hazard | Effect |
|---|---|
| **Drain** (battery) | Halves your charge. |
| **Slug** (hourglass) | Your drone moves at half speed for 6 seconds. |
| **Frenzy** (chevrons) | Intruders move 50% faster and fire faster for 6 seconds. |
| **Lockout** (padlock) | The recharge core shuts down for 12 seconds (shown with a red X). In co-op, both cores do. |
| **Swarm** (three dots) | Two extra Glitches warp in at the edges, at the current cycle. They aren't part of the wave's count, but must be destroyed before the wave can end. |
| **Blackout** (crossed-out eye) | For 6 seconds the board goes dark except for a pool of light around your drone. |
| **Stun** (snowflake) | Your drone **freezes for 1 second**: it can't move or shoot. |
| **Barrier** (shield emblem) | Every intruder on the board gets a **one-hit shield for 3 seconds**. The first hit only breaks it (mines and EMP too), so each one needs an extra shot. Intruders arriving afterwards aren't shielded. |
| **Misfire** (colliding arrows) | Co-op only: **friendly fire is on for 5 seconds**, whatever the Friendly fire setting. |

Timed effects end when you lose a drone. While any are active, the bottom-right
of the footer shows them with their remaining seconds, in place of the control
hints.

![How to play: bonuses and hazards](screenshots/help-pickups.png)

![How to play: two players](screenshots/help-coop.png)

### High scores

The game keeps a **top 10 table** of scores, with **3-letter initials** and the
wave reached.

- **Entering your initials:** if your score makes the table at game over, you
  enter your initials before the game over menu.
  - **Keyboard:** type the letters, or use **Up/Down** to change a letter and
    **Left/Right** to move. **Enter** confirms.
  - **Gamepad:** **D-pad**, then **A** to confirm and **B** to go back.
  - **Touch:** the **stick**, then **OK** (BACK erases).
  - Your last initials are remembered for next time.
- **Seeing the table:** it shows straight after you enter your initials, with
  your new entry highlighted. You can also open it any time from **Options →
  High scores**. In the attract loop, it shows for 8 seconds after each demo
  ends.
- **Records:** demo games never enter the table. A high score from before the
  table existed is kept as the first entry, with initials "---".
- **Co-op table:** two-player games have their own top 10, with the team score
  and both players' initials (**CPU** for a computer player). Each human enters
  initials in turn. On the high score screen, **Left/Right** switches between
  the **SOLO** and **CO-OP** tables.
- **Storage:** the browser version keeps the tables in local storage, and the
  Python version in its settings file. The two versions' tables are separate.

![Entering initials](screenshots/initials.png) ![High score table](screenshots/highscores.png)

![Co-op high score table](screenshots/highscores-coop.png)

### Charge and the core

- Your drone holds **40 charge**, and each shot uses 1. You can have up to 3
  shots on screen at once.
- Drive over the **core** (the pulsing square at the centre of the board) to
  refill to full. The core then needs **6 seconds** to recharge, shown as a
  ring filling around it.
- Running dry mid-wave is the main danger, so plan your trips back to the
  centre.
- In co-op there are **two cores**, left and right of centre. Each recharges
  separately, and either player can use either one.

### Scoring

| Event | Points |
|---|---|
| Glitch / Spectre / Sentinel / Daemon / Corruptor (levels 1–5) | 100 / 150 / 250 / 400 / 650, × cycle |
| A hit that doesn't destroy a hardened intruder | 10 |
| Shard | 50 |
| Shooting an enemy bolt out of the air | 25 |
| Data bonus | 250 + 50 × wave |
| Wave cleared | charge left × 10 + wave × 200 |
| Extra drone | every 10,000 points |

### Tips

- Destroying an intruder brings back something tougher. Thinning the board
  only lasts until the replacement warps in.
- On the Corruptor waves, destroying a Corruptor spawns two Shards *and* a
  replacement Corruptor, so keep some charge in reserve.
- Wait out a Spectre's phase rather than wasting charge on it.
- Sentinels shoot behind themselves too, so don't follow one down a lane.
- Being lined up with an enemy works both ways: they can shoot you too.
  Junctions are where you are most exposed.
- Enemy bolts can be shot down. A well-timed shot both saves you and scores.
- Omni mode lets you retreat down a lane while firing behind you. In Facing
  mode, use **Shift** to do the same.
- After you lose a drone, intruders near the core are cleared and you get a few
  seconds of invulnerability (your drone blinks).

## Project layout

```
html/index.html          the browser game (HTML + CSS + JavaScript, single file)
tools/update_csp.py      keeps the page's Content-Security-Policy hashes in sync
LICENSE                  MIT license
CHANGELOG.md             release history
AGENTS.md                handoff notes for AI assistants: decisions, conventions, release steps
python/circuit_siege.py  launcher for the desktop Python / pygame version
python/circuitsiege/     the Python version's package (see python/README.md)
python/tests/            its headless test suite (python3 -m unittest discover -s tests)
python/requirements.txt  its dependencies (pygame, numpy)
screenshots/             images used in the READMEs
.github/workflows/       GitHub Pages deployment of html/ (actions pinned to commit SHAs)
.github/dependabot.yml   weekly update checks for those pinned actions
archive/                 reference material (not used by the game, not published)
```

Gameplay tuning (grid size, charge, speeds, wave sizes) lives in constants at
the top of each version and in `startWave()` / `spawnEnemy()` (browser) or
`start_wave()` / `spawn_enemy()` (Python, in `circuitsiege/game.py`). The enemy,
palette and pickup tables (`ETYPES`, `PALETTES`, `ITEMS`, in
`circuitsiege/tables.py` for Python) match between the two versions. If you change
the balance in one, change it in the other too.

## Security

The browser version is a single static page with no network access, no third-party
code and no personal data. It stores only your settings and high score in the
browser's local storage, and it validates both strictly when loading them.

- **Content-Security-Policy:** the page allows nothing except its own inline
  script and stylesheet, identified by their SHA-256 hashes. That blocks all
  external scripts, network connections, frames, fonts and images.
- **After editing `html/index.html`, run `python3 tools/update_csp.py`.** It
  refreshes the hashes. If they're stale, browsers refuse to run the game, so the
  deploy workflow runs `tools/update_csp.py --check` and won't publish a page
  whose policy doesn't match.
- **Deployment:** the GitHub Actions workflow uses the minimum permissions and
  pins every action to an exact commit. Dependabot proposes updates weekly.

## Changelog

See [CHANGELOG.md](CHANGELOG.md) for the history of each release.

## License

Copyright (c) 2026 Galen Johnson.

Circuit Siege is released under the [MIT License](LICENSE). You may use, copy,
modify and share it, including commercially, as long as the copyright notice
and license text are kept. The `archive/` folder (reference material for the
original 1981 game) is not part of this project and is never published.
