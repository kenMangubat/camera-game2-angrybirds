"""Check the Fingerfling installation or run with mouse input."""

import argparse
from importlib.util import find_spec
from pathlib import Path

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
    parser = argparse.ArgumentParser(description="Check the Fingerfling installation.")
    parser.add_argument("--mouse", action="store_true", help="Run the mouse pointer demo.")
    args = parser.parse_args()

    if not args.mouse:
        print("Fingerfling - project setup check\n")
        if not check_packages(*REQUIRED):
            return 1
        print("\nSetup is ready. Run python main.py --mouse to try the pointer.")
        return 0

    if not check_packages("pygame"):
        return 1

    from game import app
    from game.vision.mouse_pointer import MousePointer

    app.run(MousePointer())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
