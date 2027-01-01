# Fingerfling

A slingshot physics game with webcam and mouse controls. The game opens **Meadow Tower**. Knock out all three pigs with up to three birds. Switch to **Practice hut** in the pause menu to play level 1, First Fling.

![Meadow Tower gameplay](meadow.png)

The bird and pig appearances come from the supplied screenshots. The three birds share Ember's launch physics. The stone and ice finishes use the same damage rules as wood.

## Planned features

- Ten levels, each with a different structure
- Five critters with different abilities
- Wood, glass and metal blocks that break differently

See the [game instructions](INSTRUCTIONS.md) for the controls, characters and levels.

Contributing, or using an AI assistant? Start with the [architecture guide](ARCHITECTURE.md).

## Setup

Use Python 3.12. Run these commands from the project folder on Windows.

```powershell
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r others/requirements.txt
python main.py
```

### Webcam controls

The mirrored webcam fills the playfield behind the slingshot and targets. White lines trace the tracked hand. Press **B** to switch between the live picture and the illustrated meadow while keeping hand control. Press **M** to stop the camera and use the mouse.

1. Show your whole hand to the camera. Point your index finger to move the dot.
2. Hold the dot over the loaded bird for half a second with your finger straight.
3. Move down and left, steady the dotted path on the structure, then curl your index finger to launch. Straighten it before grabbing the next bird.

Hold the dot over a button for one second to press it. Losing your hand for 200 ms cancels a pull without spending a bird. The game processes frames locally in memory. It never records or uploads video.

Press **C** to try the next camera. To start with a particular camera, use `python main.py --camera 1` with an index from 0 to 3. If a camera is busy, close other camera apps, check Windows camera permissions and press **C** to retry.

### Mouse controls

Run `python main.py --mouse` to play without opening a camera. This mode needs only Pygame and Pymunk. Hover over the bird for half a second without clicking, move down and left, then left-click to launch.

Click a control or hover over it for one second. The eye turns the aiming guide on or off. Pause to resume, restart, or change levels. After a win or loss, choose **Play again** to retry. Press **R** to restart at any time or **Esc** to quit.

### Window

The game opens in full screen. To minimize it, use the button with a line on it, next to the eye, or press **F10**. The game pauses while minimized; open it again from the taskbar. Press **F11** to switch between full screen and a resizable window.

The game keeps its 1280 × 720 layout, with bars where needed. On Windows, startup details and errors go to `%LOCALAPPDATA%\Fingerfling\game.log`.

Run `python main.py --check` to check packages without starting the camera. Run the headless tests with `python -m unittest discover -s others/tests`.

If you plan to commit changes, run this once after cloning so Git uses the ignore file in `others/`:

```powershell
git config core.excludesFile others/.gitignore
```

## Project structure

```text
main.py          Starts the game
game/
  vision/        Webcam, hand tracking and gestures
  physics/       Gravity, collisions and damage
  entities/      Critters, robots, blocks and slingshot
  levels/        The ten levels
  ui/            Menus, score and screens
assets/          Images, sounds and fonts
docs/            README, game instructions and architecture
others/          requirements.txt and .gitignore
```

## Built with

Python, OpenCV, MediaPipe, Pygame and Pymunk.
