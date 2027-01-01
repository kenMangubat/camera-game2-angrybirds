# Fingerfling

A slingshot physics game you play with your index finger and a webcam. Pull back a comet critter, let it fly, and knock the grumpy scrap robots out of their towers. No mouse needed.

> **Milestone 1** — The mouse pointer demo is ready. Hand tracking and playable levels are planned.

## Planned features

- Index-finger control through webcam hand tracking
- Ten levels, each with a different structure
- Five critters with different abilities
- Wood, glass and metal blocks that break differently

See the [game instructions](INSTRUCTIONS.md) for the controls, characters and levels.

Contributing, or using an AI assistant? Start with the [architecture guide](ARCHITECTURE.md).

## Setup

The demo needs Python 3.12 and Pygame. Run these commands from the project folder on Windows.

```powershell
python -m venv .venv
.venv\Scripts\activate
python -m pip install pygame==2.6.1
python main.py --mouse
```

Move the mouse to steer the teal dot. Hold the left button to simulate curling your finger. The dot turns orange until you release it. Press Esc or close the window to quit.

To install all planned dependencies, run `python -m pip install -r others/requirements.txt`. Running `python main.py` without arguments checks the full installation.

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
