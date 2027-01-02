# Fingerfling: architecture

This is the technical guide for any developer or AI assistant working on the game. Read it before writing code. [INSTRUCTIONS.md](INSTRUCTIONS.md) defines what the game does; this file defines how it is built and where each file goes.

**Current state** — Milestone 7 is complete. The game opens on the main menu with webcam input, bundled sound effects (`M` to mute) and the custom Fingerfling app icon (`icon.png` and `icon.ico`). Level select offers ten campaign levels, each unlocked by winning the one before, and lists Meadow Tower and Ability Yard as practice. Ability Yard has all five critters, every block material and the boss. The webcam is the only input; there is no mouse mode. Use `--check` for the package check.

## 1. Rules

1. `main.py` and `LICENSE` are the only files allowed in the project root. Put everything else in a folder from section 3.
2. Keep `main.py` thin: parse arguments, check packages, call `game.app.run()`.
3. The menu, campaign and practice levels share the same bird and pig artwork adapted from the supplied screenshots. Review the artwork before distribution.
4. Only `game/vision/` may import `cv2` or `mediapipe`. Only `game/physics/` may import `pymunk`.
5. Gameplay code never reads the camera directly. It reads `PointerState` (section 5).
6. Put tunable numbers in `game/settings.py`, and level layouts in JSON.
7. Process camera frames in memory only. Never save or upload them.
8. Build one milestone at a time (section 11), and update this file when a design decision changes.
9. The game will be released as a Windows `.exe` and must play the same on other computers. Follow section 13 in every milestone, not only at the end.
10. Never delete, clear or overwrite anything in `D:\App` except `D:\App\Fingerfling`. Other apps are stored there.
11. **Do not change the bird and pig designs unless the programmer explicitly asks.** This covers `assets/images/characters.png` and how the characters are drawn in the game. Do not edit, redraw, recolour, replace, add or remove any of them, even as part of another task or to satisfy another rule here. If a task seems to need it, ask first.
12. **No AI model or assistant may change any UI design or visual artwork on its own.** Only the developer may authorize UI or visual changes, by explicitly prompting or instructing the AI to make that specific change. This covers everything visible in the game: the birds and pigs (`assets/images/characters.png`, `game/ui/cast.py`), the hut and level structures, all blocks and surfaces (wood, stone, ice, glass, metal, caps), the slingshot, the main menu poster (`game/ui/poster.py`), the meadow scenery (`game/ui/assets.py`), the HUD, buttons, panels, fonts, colors, and layouts (`game/ui/hud.py`, `game/ui/menus.py`, `game/ui/scenes.py`). Do not edit, redraw, recolour, restyle, reposition, or replace any visual element along the way while working on another task, Milestone 7, or to satisfy another rule in this file (including Rule 3). If a task seems to require any visual change, stop and ask the developer first.

## 2. Technology

Versions checked together on Python 3.12, Windows:

| Package | Version | Used for |
| --- | --- | --- |
| mediapipe | 1.5.0 | Finding hand landmarks |
| opencv-contrib-python | 5.1.0.95 | Reading the webcam |
| pygame | 2.6.1 | Window, drawing and sound |
| pymunk | 7.4.0 | 2D physics |

`others/requirements.txt` pins these exact versions. Change a version only on purpose, then repeat the checks in section 14.

Do not install `opencv-python` as well; it conflicts with the contrib build that MediaPipe requires.

**Outdated APIs to avoid.** Many tutorials use calls that no longer exist in these versions:

| Do not use | Use instead |
| --- | --- |
| `mp.solutions.hands` | `HandLandmarker` from `mediapipe.tasks.python.vision` |
| `space.add_collision_handler(a, b)` | `space.on_collision(a, b, post_solve=...)` |
| Returning `True`/`False` from a collision callback | Setting `arbiter.process_collision` |

## 3. Where files go

```text
main.py                      Entry point, arguments and package checks
game/
  app.py                     Windows setup, diagnostics, window, loop and pointer drawing
  audio.py                   Bundled WAV sound effects, cooldown throttling and mute toggle
  settings.py                All tunable constants
  vision/
    pointer.py               PointerState
    hand_tracker.py          Webcam thread, camera selection and HandLandmarker
    gestures.py              Landmark mapping, One Euro smoothing, curl and palm timing
  physics/
    world.py                 Pymunk space, fixed steps, body creation, trajectory
    damage.py                Impact damage and removal queue
  entities/
    critters.py              Five critters and their properties
    clunkers.py              Normal Clunker and boss
    blocks.py                Wood, glass and metal
    slingshot.py             Grab, pull and launch state machine
  levels/
    loader.py                Reads and validates the playable layouts
    session.py               One attempt, critter queue, score, stars, win and loss
    progress.py              Best stars and scores, unlocking and save.json
    data/level_01.json ...   Ten campaign levels, level_01 to level_10
    data/tower.json          Meadow Tower prototype layout
    data/ability_yard.json   Practice level for abilities and materials
  ui/
    flow.py                  Moves between menu, help, level select and play
    menus.py                 Main menu, how to play and level select
    poster.py                Main menu artwork with the six classic sprites
    scenes.py                Play view, sprites, trajectory and score pop-ups
    hud.py                   Controls, counters, pause and results, shared button art
    widgets.py               Buttons pressed by holding the pointer
    assets.py                Temporary scenery, sprites and font loading
    cast.py                  Unused alternative artwork, kept for reference only
assets/
  images/  sounds/  fonts/   Bundled game images, WAV effects and fonts
  images/characters.png      Prototype sprite sheet adapted from supplied screenshots
  images/icon_source.png     1024 x 1024 master icon artwork for make_icon.py
  images/icon.png            Window and taskbar icon, 256 x 256
  images/icon.ico            Icon for the .exe (section 14)
  sounds/*.wav               Synthesized 16-bit PCM WAV effects (make_sounds.py)
  sounds/Angry Birds Theme main menu.mp3  Looping main menu background music
  fonts/DejaVuSans-Bold.ttf  Bundled with LICENSE_DEJAVU
  fonts/LilitaOne-Regular.ttf  Bundled with OFL-LilitaOne.txt
  models/hand_landmarker.task  Bundled hand model (section 6)
docs/                        README, INSTRUCTIONS, ARCHITECTURE
others/
  requirements.txt  .gitignore
  make_icon.py               Builds icon.png and icon.ico from icon_source.png
  make_sounds.py             Synthesizes all bundled WAV files in assets/sounds/
  tests/test_*.py            Automated tests
```

Build file paths from `Path(__file__)`, not the current directory, so the game runs from anywhere, including inside the `.exe`. Player progress and logs do not belong in the project; see section 13.

## 4. How it fits together

```text
webcam -> hand_tracker (thread) -> gestures -> PointerState
                                                    |
                                                    v
                         app -> current scene -> slingshot -> physics world
                                    |                              |
                                    |            impacts -> damage queue
                                    v                              v
                               ui drawing <---- entities <---- session
```

`app.py` runs this loop at 60 frames per second:

1. Handle window events.
2. Read the latest `PointerState`. Never wait for the camera.
3. Update the current scene. The play scene advances physics in fixed steps.
4. Draw the scene, then the pointer.

## 5. Pointer interface

Hand tracking produces this object. Tests create it directly, so they need no camera.

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class PointerState:
    x: float           # Game coordinates, 0 to 1280
    y: float           # Game coordinates, 0 to 720
    visible: bool      # False when no hand is found
    curled: bool       # True while the index finger is curled
    timestamp_ms: int
    palm_open: bool = False  # All five fingers extended for PALM_HOLD_MS
```

`HandTracker.snapshot()` returns the latest state at once, with the camera status and picture. The Windows cursor stays hidden over the game.

Hold the pointer over the loaded bird to grab it, pull down and left, then curl the index finger to launch. The dotted path uses the same aim correction as the launch and stops at the first predicted contact. The pull is capped above the ground so Ember starts clear of the terrain.

The meadow theme uses the shared character sheet. The optional block field `finish` selects wood, stone, ice or a triangular cap. Caps have triangular colliders. All these pieces use wood density, friction and health.

## 6. Hand tracking

**Model file.** The repository includes the 8 MB model in `assets/models/hand_landmarker.task`. Restore it from Git or the following source if it is missing.

<https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task>

```python
import mediapipe as mp
from mediapipe.tasks.python import BaseOptions, vision

options = vision.HandLandmarkerOptions(
    # Passing bytes avoids path problems on Windows
    base_options=BaseOptions(model_asset_buffer=MODEL_PATH.read_bytes()),
    running_mode=vision.RunningMode.VIDEO,
    num_hands=1,
)
landmarker = vision.HandLandmarker.create_from_options(options)

# For each frame, after flipping it and converting BGR to RGB:
image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
result = landmarker.detect_for_video(image, timestamp_ms)  # Must always increase
hands = result.hand_landmarks  # Empty list when no hand is visible
```

**Thread.** The worker resizes the mirrored RGB crop directly to 1920 × 1080, then publishes it with the latest pointer, camera status and projected joints under one lock. The renderer reuses the composed background until a new frame arrives. It drops the picture on camera switch or a 200 ms stall. Gameplay still reads only `PointerState`. Frames stay in memory and never enter the logs.

**Position.**

- Flip the frame horizontally so the pointer moves like a mirror.
- Use landmark 8 (index fingertip).
- Use the central 70% of the largest 16:9 region for both the live image and the pointer. A 1920 × 1080 feed supplies a 1344 × 756 crop. MediaPipe sees the whole frame scaled proportionally to at most 640 pixels wide. Use the camera's actual frame dimensions to project the normalized landmarks. Clamp the pointer to the window, leaving off-screen joints unclamped for line clipping.
- Smooth with a One Euro filter: steady when still, responsive when moving.

**Curl.** Measure the angle at landmark 6, between landmarks 5 and 8.

- Curled below 110 degrees; straight above 150 degrees. Between them, keep the previous state.
- Require the new state to last 100 ms before changing. Do not count frames, because camera speed differs between devices.
- Convert landmarks from 0-1 values to pixels before measuring the angle. Otherwise the camera's shape (4:3 or 16:9) changes the result.

**Aim correction.** Curling moves the fingertip, which would spoil the aim. The slingshot keeps a short pointer history and launches with the position from 150 ms before `curled` became true.

Hold the last straight fingertip position while confirming a curl. This keeps the lookback interpolation from including finger motion at lower capture rates. Repeated reads of the same sample share its timestamp.

**Hand lost.** Keep the last position for 200 ms, then set `visible=False`.

### Reference video observations

The original 10-second reference recording is no longer in the project. It showed a landscape game inside a portrait video. The browser, captions and black margins surrounded the game. The playable view used a mirrored room image with a thin ground line, foreground physics objects and white joints over the hand.

| Time | Visible action | Relevance to Fingerfling |
| --- | --- | --- |
| 0.0–1.8 s | The first shot is already pulled back. The hand opens, the bird flies and points appear near the impact. | Leave the aiming path and impact area unobstructed. |
| 4.5–6.5 s | The hand reaches the band, pinches and moves down and left. The dotted path changes with the pull. | Use the same camera crop for the picture, hand outline and pointer. |
| 7.0–7.5 s | A second pinch splits the airborne bird into three. | The clip uses a different gesture scheme. Fingerfling retains hover to grab and curl to launch. The split ability remains a separate milestone. |
| 8.0–9.6 s | The tower collapses. The target count falls from five to three and the score reaches 16,400. | The reference shows floating points and a remaining-target counter. The background change leaves the current scoring and HUD intact. |

The game reads the player's live camera. It never plays the reference video as a backdrop. B switches to the meadow without stopping hand tracking.

## 7. Slingshot states

```text
IDLE -> HOVERING -> PULLING -> FLYING -> SETTLING -> IDLE
```

| From | To | When |
| --- | --- | --- |
| IDLE | HOVERING | Straight finger moves onto the critter |
| HOVERING | PULLING | It stays there for 0.5 s |
| HOVERING | IDLE | It leaves the critter |
| PULLING | FLYING | Finger curls and the pull is at least 20 px |
| PULLING | IDLE | Hand is lost, or the finger curls with a shorter pull |
| FLYING | SETTLING | First impact, or the critter leaves the world |
| SETTLING | IDLE | After the landing and any bomb effects finish, everything is nearly still or the 6 s timeout has elapsed |

The index curl only launches. `Gestures` checks all five fingers in camera pixels and requires a continuous open palm for 70 ms. Missing landmarks cancel the gesture immediately. `Slingshot.read_ability()` reads the palm, `Session` queues it, and `World.use_ability()` applies it once before a physics step. The mint ring follows `World.ability_ready`. A ricochet can return to the air during `SETTLING`, but contact with the ground permanently disables manual activation for that shot.

`Bird.for_shot()` selects the same color for powers, artwork and launch audio. Red has no active power. Yellow multiplies its current velocity by 1.8 on an open palm. Black detonates on an open palm or starts a three-second fuse on first ground contact. The fuse drives the scowl and red glow in simulation steps. After 360 steps the world removes the bird, applies the Nova shockwave and emits a single blast and sound event. Settlement and the results screen wait for the explosion to finish.

On floor contact, the bird loses horizontal speed and spin. Red and Yellow get one small vertical rebound based on impact strength. Black stays planted for its fuse. The landing pose compresses and recovers over 0.35 seconds of simulation time, with the sprite anchored at the bottom of the collider. A hit on a tower alone does not start the ground animation.

Launch velocity points from the pulled position to the slingshot origin:

```text
pull     = origin - pulled_position, limited to MAX_PULL
velocity = pull / MAX_PULL * MAX_LAUNCH_SPEED
```

## 8. Physics

- The game world is 1280 x 720. Positive y points **down**, as in Pygame, so gravity is `(0, 900)`.
- Step with a fixed `1/120` s using an accumulator. Limit each frame to 0.1 s of catch-up.
- Let sleeping bodies rest: `space.sleep_time_threshold = 0.5`.
- Never add or remove bodies inside a collision callback. Queue the change and apply it after `space.step()`.

Starting values for `settings.py`. Adjust them by playtesting:

| Setting | Value |
| --- | --- |
| Ground height (y) | 640 |
| Slingshot origin | (220, 520) |
| `MAX_PULL` | 140 px |
| `MAX_LAUNCH_SPEED` | 1100 px/s |
| `DAMAGE_THRESHOLD` | 250 impulse |
| `DAMAGE_SCALE` | 0.1 |

Damage comes from impact strength, in `post_solve`:

```python
impulse = arbiter.total_impulse.length
damage = max(0.0, impulse - DAMAGE_THRESHOLD) * DAMAGE_SCALE
```

Ignore damage for the first second of a level while the structure settles.

| Object | Density (mass per px²) | Health | Friction |
| --- | --- | --- | --- |
| Glass | 0.0006 | 20 | 0.5 |
| Wood | 0.0008 | 50 | 0.7 |
| Metal | 0.0020 | 140 | 0.6 |
| Clunker | 0.0010 | 30 | 0.6 |
| Boss Clunker | 0.0015 | 120 | 0.6 |

| Physical profile | Radius | Mass |
| --- | --- | --- |
| Ember | 18 | 1.0 |
| Dash | 15 | 0.8 |
| Trio | 16 | 0.9 |
| Boulder | 26 | 3.0 |
| Nova | 20 | 1.2 |

## 9. Level files

Positions are object centres, in game coordinates. Angles are in degrees.

```json
{
  "id": 1,
  "name": "First Fling",
  "critters": ["ember", "ember", "ember"],
  "blocks": [
    {"material": "wood", "x": 850, "y": 590, "w": 20, "h": 100, "angle": 0},
    {"material": "wood", "x": 970, "y": 590, "w": 20, "h": 100, "angle": 0},
    {"material": "wood", "x": 910, "y": 530, "w": 160, "h": 20, "angle": 0}
  ],
  "clunkers": [
    {"type": "normal", "x": 910, "y": 620, "radius": 20}
  ],
  "joints": []
}
```

A block's `material` is `wood`, `glass` or `metal`. A Clunker's `type` is `normal` or `boss`.

Every level uses the same `assets/images/characters.png` as First Fling. Level files specify the physical profiles and target properties. Birds cycle through red, yellow and black in shot order. Each bird keeps its sprite and power in the queue, on the sling and in flight. Pigs cycle through the plain, helmet and aviator green pigs in level order. Scale each sprite to the corresponding collision radius. Keep this rule for new levels.

`joints` is used by levels 4 and 7. Joints hold blocks together until one of their blocks breaks. Pivots turn freely; ropes can go slack but never stretch. `others/tests/test_campaign.py` checks that every level stands and replays a winning set of shots. After changing a layout, a bird or a physics setting, update those shots if they no longer win. Each entry has `type` (`"pivot"` or `"rope"`), `a` and `b` (a block index, or `null` for the fixed world), and an `anchor_a` and `anchor_b` measured from each block's centre, or in world coordinates for `null`.

The loader rejects unknown materials, critters and joint types, and names the file and field in the error. Every level must stay standing for five seconds untouched, and be winnable with the critters provided.

## 10. Session, score and saving

- **Win:** no Clunkers remain. Check this before checking for a loss.
- **Lose:** no critters remain, the last one has settled, and a Clunker is still standing.
- **Stars:** three with two or more critters left, two with one left, one with none left.
- **Score:** 500 per Clunker, 50 per broken block, 1000 per unused critter.
- **Save:** best stars and score per level in `%LOCALAPPDATA%\Fingerfling\save.json`. If it is missing or damaged, start fresh without crashing.
- **Unlocking:** winning a level unlocks the next.

The session records the win immediately and runs one more simulated second to show the collapse. `PlayScene` saves the win once, when the results appear or when the player leaves early. The score is live for each attempt. Hold the pointer over a control for one second. Press R at any time to retry.

`Progress` keeps the best stars and best score separately, keyed by file name such as `level_01`. It replaces the save in one step, renames an unreadable save to `save.damaged.json`, and logs write failures without stopping the game. Tests must pass a temporary path and never touch the player's save.

`Game` in `flow.py` owns the scenes. After every change of scene it calls `wait_for_exit()`, so a resting finger cannot press a button that appears under it. Adding `level_02.json` and later files is enough to make them appear in level select and behind the Next level button.

Scenes change in this order: Menu -> Level select -> Play -> Result -> Play or Level select.

The main menu composes its poster and flying birds from the full-size cells of the same character sheet.

## 11. Build order

| # | Milestone | Done when |
| --- | --- | --- |
| 1 | Window, loop, settings, pointer | The window shows a moving pointer |
| 2 | Physics, blocks, slingshot, Ember, level 1 | Level 1 can be won and lost |
| 3 | Hand tracking and gestures | Level 1 can be won with a finger |
| 4 | All critters and blocks | Each ability works once per launch |
| 5 | Scenes, HUD, score, saving | A full game can be played without the keyboard |
| 6 | Levels 2 to 10 | Every level passes the checks in section 9 |
| 7 | Art, sound, icon, tuning | No placeholder art remains |
| 8 | Windows `.exe` in `D:\App\Fingerfling` | Every check in section 14 passes on a second computer |

## 12. Testing and errors

Run tests from the project root:

```powershell
python -m unittest discover -s others/tests
```

Test without a camera or window: curl detection from made-up landmarks, every slingshot transition, launch velocity, damage, level loading and stability, and win/lose/star rules. Check real hand tracking by playing.

| Problem | What the game does |
| --- | --- |
| Package missing | Prints the install command and exits |
| Model file missing | Shows the expected path and download link |
| Camera missing or busy | Explains the problem; C tries another camera |
| Hand not visible | Shows "Show your hand to the camera" and cancels the pull |

## 13. Same behaviour on every device

Differences between computers usually come from screen scaling, frame rate, cameras, missing files or different package versions. These rules remove those causes.

**Graphics**

- Keep the world, hand input and hit tests in fixed 1280 × 720 coordinates. Use `assets.hd()` to map logical points onto the 1920 × 1080 scenery and interface layers.
- Present three streaming textures through the same Pygame SDL viewport. Draw the camera or meadow, tower, fork and trajectory at 1080p, then the original transparent character layer at 720p, then the interface and pointer at 1080p. Pygame keeps the proportions and adds bars where needed. Create the display once with

  ```python
  pygame.display.set_mode(
      settings.WINDOW_SIZE, pygame.SCALED | pygame.RESIZABLE | pygame.FULLSCREEN
  )
  ```

- Start in full screen. F11 switches to a window with `pygame.display.toggle_fullscreen()`. Do not call `set_mode` again, because it can fail to recreate the renderer.
- The on-screen minus button and F10 call `pygame.display.iconify()`. While minimized, pause gameplay and menu music and skip gesture updates. After restore, a finger resting on a control must leave it before it can activate it again.
- Set `SDL_HINT_RENDER_SCALE_QUALITY=1` before Pygame starts. Pygame 2.6.1 checks this literal boolean on window restore to allow fractional scaling. The separate `SDL_RENDER_SCALE_QUALITY=linear` setting controls texture filtering.

- Turn on DPI awareness before creating the window (see the start-up code below), so Windows scaling of 125% or 150% does not blur or crop the game.
- Load fonts from `assets/fonts/`. Never use `pygame.font.SysFont`, because installed fonts differ.

**Logic**

- Advance physics only in fixed `1/120` s steps. Never multiply physics by the frame time, and never run one step per drawn frame.
- On a slow computer, drop the time beyond the 0.1 s catch-up limit. The game then slows down instead of becoming unstable.
- Measure gameplay time, such as the 6 s settling limit, in physics steps. Measure finger gestures in milliseconds. Never count frames.
- Apply launches and abilities at the start of a physics step.
- Create blocks in the order listed in the level file. Use a seeded `random.Random` if gameplay ever needs randomness.

**Camera**

- Request 1920 × 1080 at 30 FPS. If the first read fails, try 1280 × 720 and 640 × 480. Accept the size the camera provides and read it from each frame.
- Try `cv2.CAP_DSHOW` first, then the default backend. Try camera numbers 0 to 3, and let the player choose when there are several.
- `--camera N` selects one index at startup. C cycles through available cameras.
- Camera and hand-tracking speed must never affect physics speed.

**Audio**

- Ship all sound effects as 16-bit 44.1 kHz PCM WAV files in `assets/sounds/` (generated offline with `python others/make_sounds.py`), plus the looping main menu music in `assets/sounds/Angry Birds Theme main menu.mp3`.
- Load and play sounds through `game/audio.py` only when `pygame.mixer.get_init()` is active. On machines without audio hardware or in headless tests, degrade silently and log errors instead of crashing.
- Throttle rapid repeats of the same effect with `SOUND_COOLDOWN_MS` so collapsing towers stay clean. Press **M** to mute or unmute.

**Files**

- Ship every file the game needs, including the hand model. Never download anything while playing.
- Write only to `%LOCALAPPDATA%\Fingerfling\`: `save.json` and `game.log`. The app's own folder may be read-only.
- The `.exe` has no console, so write errors to `game.log` and show them in a window. Record the app version, screen size, camera size and average frame rate at start-up to help diagnose problems on other devices.

**Start-up code.** `app.py` runs this on Windows before creating the window:

```python
import ctypes

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except OSError:
    pass  # Already set
# Gives the game its own taskbar entry and icon instead of Python's
ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Fingerfling.Game")

pygame.init()
pygame.display.set_icon(pygame.image.load(ICON_PATH))  # Before set_mode
```

`assets/images/icon.png` is loaded at startup (with the pointer icon as fallback if missing). The app measures average FPS over the first second of rendering and logs the actual camera resolution and audio state once capture starts.

## 14. Windows app

The finished app goes in `D:\App\Fingerfling\`, with `Fingerfling.exe` inside. Build it only when the user asks.

<details>
<summary>Prototype asset provenance for assets/images/characters.png</summary>

The built-in image generation tool used the five supplied screenshots as input with transparency enabled. The generation prompt follows.

Use case: background-extraction. The five user-uploaded screenshots are the source artwork. From just these supplied images, isolate and restore SIX game sprites, as a single clean 3-column by 2-row transparent sprite atlas. Landscape 3:2 canvas, exactly 6 equal square cells, evenly spaced with transparent margins on all sides, no lines separating cells, each sprite centered in its own cell. Preserve the original classic flat 2D in-game sprites, round bodies with no arms or legs, ink outlines, simple flat colors and tiny highlights, faithful faces. No 3D, no cast shadows, no glow, no text or scenery. TOP ROW, all facing right: first the red round bird with red crest, black tail, cream tummy, black eyebrows and yellow beak from screenshot 2. Second the yellow triangular bird with black crest from screenshot 1. Third the round black bird with short fuse from screenshot 3. BOTTOM ROW, all facing viewer, left to right: round lime green pig with ears and green oval snout from screenshot 2, gray helmet pig from screenshot 2, mustached orange-bearded aviator goggles pig from screenshot 1. Use only the subjects provided in these images. Each entire character including tufts and ears fits within the central 80 percent of its cell. No extra elements. Transparent background.

</details>

**Icon.** `python others/make_icon.py` builds both icon files from `assets/images/icon_source.png`:

| File | Where it appears |
| --- | --- |
| `assets/images/icon.ico` | On `Fingerfling.exe` in File Explorer, on shortcuts and when pinned |
| `assets/images/icon.png` | In the window's title bar and on the taskbar while playing |

The `.ico` must contain 16, 24, 32, 48, 64, 128 and 256 px sizes. Use a simple, bold shape with a transparent background that is still clear at 16 px on light and dark taskbars.

**Before building**

- Make starting without arguments run the full game with hand tracking, because players will double-click the `.exe`.
- Skip the package check when `getattr(sys, "frozen", False)` is true.

**Build.** Use a virtual environment containing only this project's packages. Run from the project root in PowerShell:

```powershell
python -m pip install -r others/requirements.txt pyinstaller==6.22.3
$root = (Get-Location).Path
$work = "$env:TEMP\fingerfling-build"
python -m PyInstaller --noconfirm --onedir --windowed --name Fingerfling `
  --icon "$root\assets\images\icon.ico" `
  --add-data "$root\assets;assets" `
  --add-data "$root\game\levels\data;game\levels\data" `
  --collect-all mediapipe `
  --distpath "D:\App" --workpath $work --specpath $work main.py
```

- This replaces `D:\App\Fingerfling` and leaves other apps alone. Close the game first.
- Use `--onedir`, not `--onefile`. A single file must unpack itself at every start, which is slow and more likely to trigger antivirus warnings.
- Expect about 350 MB, mostly from hand tracking and its dependencies.

**Sharing.** Zip and send the whole `Fingerfling` folder. The `.exe` does not work without the `_internal` folder beside it. Players need 64-bit Windows 10 or 11 and a webcam, but not Python. Windows may show a SmartScreen warning because the app is not signed.

**Release checks.** Passing on the development laptop is not enough. Test on at least one other computer without Python:

| Check | Expected result |
| --- | --- |
| Screens at 1366 x 768, 1920 x 1080 and a larger size | Same layout; nothing cropped or stretched |
| Windows scaling at 100%, 125% and 150% | Sharp, correctly sized window |
| The same scripted launch at 30 and 60 FPS | Same physics result |
| A different webcam, in bright and dim light | Grab, pull and launch all work |
| No webcam, or camera permission turned off | Clear message; C retries |
| App folder moved, including to a path with spaces | Game starts and progress is kept |
| Icon in File Explorer, title bar, taskbar and when pinned | Fingerfling icon everywhere |

If File Explorer shows an old icon after a rebuild, Windows has probably cached it. Rename the folder or restart Windows before changing the build.
