# Fingerfling

A slingshot physics game controlled by your hand through a webcam. Choose **Play** on the main menu, then pick a level. There are ten levels, and winning one unlocks the next. **Meadow Tower** and **Ability Yard** are always open for practice. Try the birds against glass, wood, metal and the boss pig in Ability Yard.

![Meadow Tower gameplay](meadow.png)

Every level uses the red, yellow and black birds and green pigs from First Fling. Bird colors repeat in launch order, and each color always has the same power: red has none, yellow speeds up and black explodes. The stone and ice finishes in Meadow Tower use the same damage rules as wood.

See the [game instructions](INSTRUCTIONS.md) for the controls, characters and levels.

Contributing, or using an AI assistant? Start with the [architecture guide](ARCHITECTURE.md).

## Windows app

The app needs 64-bit Windows 10 or 11 and a webcam, but not Python. Open `Fingerfling.exe` and keep the `_internal` folder beside it. To move the app, move the whole `Fingerfling` folder.

To build it yourself, follow section 14 of the [architecture guide](ARCHITECTURE.md).

- Screens that are not 16:9 show bars at the edges, so the layout stays the same.
- Hand tracking works best with light in front of you.
- Windows may show an unknown publisher warning because the app is not signed.
- "N" editions of Windows may need Microsoft's Media Feature Pack for the camera.

## Setup from source

Use 64-bit Windows Python 3.12. In PowerShell, run `python -c "import sys, sysconfig; print(sys.version, sysconfig.get_platform())"` and check for `3.12` and `win-amd64`. For a fresh checkout, run these commands from the project folder.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r others/requirements.txt
.\.venv\Scripts\python.exe main.py --check
.\.venv\Scripts\python.exe main.py
```

The main menu needs `assets/images/angry_birds_title.png`, which is not included in this repository. Add your own transparent PNG with that name before starting the game.

In VS Code, run **Python: Select Interpreter** and select `.venv\Scripts\python.exe`. This keeps the Run button and the package installation in the same environment.

### Webcam controls

The mirrored webcam fills the playfield behind the slingshot and targets. White lines trace the tracked hand. Press **B** to switch between the live picture and the illustrated meadow while keeping hand control.

1. Show your whole hand to the camera. Point your index finger to move the dot.
2. Hold the dot over the loaded bird for half a second with your finger straight.
3. Move down and left, steady the dotted path on the structure, then curl your index finger to launch. Straighten it before grabbing the next bird.
4. When a flying bird has a green ring around it, its ability is ready. Show the camera an open hand with all five fingers extended before the bird touches the ground.

Hold the dot over a button for one second to press it. Losing your hand for 200 ms cancels a pull without spending a bird. The game processes frames locally in memory. It never records or uploads video.

Press **C** to try the next camera. To start with a particular camera, use `python main.py --camera 1` with an index from 0 to 3. If a camera is busy, close other camera apps, check Windows camera permissions and press **C** to retry.

### Buttons and keys

The eye turns the aiming guide on or off. Pause to resume, restart or return to the level list. After a win or loss, choose **Play again** or **Levels**. The top right shows your score, the targets left and the shots left.

A win earns three stars with two or more critters left, two stars with one left and one star with none left. Your best stars and scores are saved in `%LOCALAPPDATA%\Fingerfling\save.json`. Delete that file to start over. Press **M** to mute or unmute sound, **R** to restart at any time, or **Esc** to quit.

### Window

The game opens in full screen. To minimize it, use the button with a line on it, next to the eye, or press **F10**. The game pauses while minimized; open it again from the taskbar. Press **F11** to switch between full screen and a resizable window.

The game renders scenery, structures, camera guides and controls at 1920 × 1080. The original character layer and gameplay coordinates stay at 1280 × 720. All layers fit the window together, with bars where needed. The camera requests 1080p and accepts lower resolutions. On Windows, check `%LOCALAPPDATA%\Fingerfling\game.log` for the actual camera resolution, startup details and errors.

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
  entities/      Birds, pigs, blocks and slingshot
  levels/        The ten levels
  ui/            Menus, score and screens
assets/          Images, sounds and fonts
docs/            README, game instructions and architecture
others/          requirements.txt and .gitignore
```

## Built with

Python, OpenCV, MediaPipe, Pygame and Pymunk.

## License

The original source code in this repository is licensed under the [MIT License](../LICENSE).

Third-party assets are excluded from the MIT License and remain under their respective owners and licenses:
- **Fonts & ML model:** `DejaVuSans-Bold.ttf` (`assets/fonts/LICENSE_DEJAVU`), `LilitaOne-Regular.ttf` (`assets/fonts/OFL-LilitaOne.txt`), and Google MediaPipe's `hand_landmarker.task` (Apache 2.0).
- **Fan project assets:** Angry Birds characters, logos, music, and sound effects are the property of Rovio Entertainment and are included strictly for non-commercial / educational use.
