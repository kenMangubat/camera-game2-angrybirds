"""Fingerfling: a slingshot game you play with your index finger.

Run with:  python main.py
"""

from importlib.util import find_spec

# Import name -> what the game needs it for
REQUIRED = {
    "cv2": "webcam capture",
    "mediapipe": "hand tracking",
    "pygame": "graphics and sound",
    "pymunk": "physics",
}


def main() -> int:
    print("Fingerfling - project setup check\n")

    missing = []
    for module, purpose in REQUIRED.items():
        found = find_spec(module) is not None
        print(f"  [{'ok' if found else 'missing'}] {module} ({purpose})")
        if not found:
            missing.append(module)

    if missing:
        print("\nInstall the missing packages with:")
        print("  python -m pip install -r others/requirements.txt")
        return 1

    # The game loop will start here once it is built.
    print("\nSetup is ready. The game itself has not been built yet.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
