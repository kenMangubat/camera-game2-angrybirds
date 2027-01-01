"""Play Fingerfling with your hand, or check the installation."""

import argparse
import sys
from importlib.util import find_spec
from pathlib import Path

sys.dont_write_bytecode = True
from game import settings

# Import name -> what the game needs it for
REQUIRED = {
    "cv2": "webcam capture",
    "mediapipe": "hand tracking",
    "pygame": "graphics and sound",
    "pymunk": "physics",
}


def check_packages(*modules: str) -> bool:
    ready = True
    for module in modules:
        found = find_spec(module) is not None
        print(f"  [{'ok' if found else 'missing'}] {module} ({REQUIRED[module]})")
        if not found:
            ready = False

    if not ready:
        requirements = Path(__file__).resolve().parent / "others" / "requirements.txt"
        print(f"\nRunning Python {sys.version.split()[0]} from {sys.executable}")
        print("Install the missing packages in this environment with")
        prefix = "& " if sys.platform == "win32" else ""
        print(f'  {prefix}"{sys.executable}" -m pip install -r "{requirements}"')
    return ready


def main() -> int:
    parser = argparse.ArgumentParser(description="Play Fingerfling with your index finger.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--camera", type=int, choices=settings.CAMERA_INDICES,
                      help="Start with this camera index instead of searching.")
    mode.add_argument("--check", action="store_true", help="Check packages without opening a camera.")
    args = parser.parse_args()

    if not getattr(sys, "frozen", False) and not check_packages(*REQUIRED):
        return 1
    if args.check:
        print("\nSetup is ready. Run python main.py to play.")
        return 0

    from game import app
    from game.vision.hand_tracker import HandTracker
    return app.run(HandTracker(args.camera))


if __name__ == "__main__":
    raise SystemExit(main())
