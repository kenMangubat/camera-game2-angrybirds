# Fingerfling

A slingshot physics game you play with your index finger and a webcam. Pull back a comet critter, let it fly, and knock the grumpy scrap robots out of their towers. No mouse needed.

> **Status:** early setup. The project structure and game design are in place; the game is not playable yet.

## Planned features

- Index-finger control through webcam hand tracking
- Ten levels, each with a different structure
- Five critters with different abilities
- Wood, glass and metal blocks that break differently

See the [game instructions](INSTRUCTIONS.md) for the controls, characters and levels.

Contributing, or using an AI assistant? Start with the [architecture guide](ARCHITECTURE.md).

## Setup

You need Python 3.12 and a webcam. From the project folder, on Windows:

```powershell
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r others/requirements.txt
python main.py
```

For now, `main.py` checks that the required packages are installed.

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
