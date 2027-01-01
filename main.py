"""Play Fingerfling with a hand or mouse, or check the installation."""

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
        print("\nInstall the missing packages with:")
        print(f'  python -m pip install -r "{requirements}"')
    return ready


def main() -> int:
    parser = argparse.ArgumentParser(description="Play Fingerfling with your index finger.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--mouse", action="store_true", help="Play without opening the webcam.")
    mode.add_argument("--camera", type=int, choices=settings.CAMERA_INDICES,
                      help="Start with this camera index instead of searching.")
    mode.add_argument("--check", action="store_true", help="Check packages without opening a camera.")
    args = parser.parse_args()

    packages = ("pygame", "pymunk") if args.mouse else REQUIRED
    if not getattr(sys, "frozen", False) and not check_packages(*packages):
        return 1
    if args.check:
        print("\nSetup is ready. Run python main.py to play.")
        return 0

    from game import app
    if args.mouse:
        from game.vision.mouse_pointer import MousePointer
        return app.run(MousePointer())

    from game.vision.hand_tracker import HandTracker
    return app.run(HandTracker(args.camera))


if __name__ == "__main__":
    raise SystemExit(main())
