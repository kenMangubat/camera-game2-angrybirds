"""Build Fingerfling's window/taskbar PNG icon and multi-size .exe ICO icon.

Run from anywhere:
  python others/make_icon.py

Reads assets/images/icon_source.png and writes:
  - assets/images/icon.png (256x256, window title bar and taskbar)
  - assets/images/icon.ico (16..256 px sizes, Fingerfling.exe and shortcuts)
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

IMAGES = Path(__file__).resolve().parents[1] / "assets" / "images"
SOURCE = IMAGES / "icon_source.png"
SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)
CORNER_RADIUS = 140  # Rounded app-tile corners on a 1024x1024 canvas.


def _rounded_tile(source: Image.Image) -> Image.Image:
    """Apply a supersampled anti-aliased rounded-square alpha mask."""
    icon = source.convert("RGBA")
    w, h = icon.size
    scale = 4
    mask_hi = Image.new("L", (w * scale, h * scale), 0)
    radius = round(min(w, h) * (CORNER_RADIUS / 1024) * scale)
    ImageDraw.Draw(mask_hi).rounded_rectangle(
        (0, 0, w * scale - 1, h * scale - 1), radius=radius, fill=255
    )
    mask = mask_hi.resize((w, h), Image.Resampling.LANCZOS)
    icon.putalpha(mask)
    return icon


def _frame(tile: Image.Image, size: int) -> Image.Image:
    resized = tile.resize((size, size), Image.Resampling.LANCZOS)
    if size <= 64:
        # Keep edges crisp at small taskbar and File Explorer detail sizes.
        rgb = resized.convert("RGB").filter(
            ImageFilter.UnsharpMask(radius=0.7, percent=50, threshold=2)
        )
        r, g, b = rgb.split()
        resized = Image.merge("RGBA", (r, g, b, resized.getchannel("A")))
    return resized


def main() -> None:
    tile = _rounded_tile(Image.open(SOURCE))
    frames = [_frame(tile, size) for size in SIZES]
    frames[-1].save(IMAGES / "icon.png", optimize=True)
    frames[-1].save(
        IMAGES / "icon.ico",
        format="ICO",
        sizes=[(size, size) for size in SIZES],
        append_images=frames[:-1],
    )


if __name__ == "__main__":
    main()
