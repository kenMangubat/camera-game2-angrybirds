"""Draw the original Fingerfling icon. Run from anywhere: python others/make_icon.py

Writes icon.png (window and taskbar) and icon.ico (the .exe and shortcuts).
Pillow is installed together with MediaPipe.
"""

from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

IMAGES = Path(__file__).resolve().parents[1] / "assets" / "images"
SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)
SIDE = 1024
NAVY = "#102039"


def draw(small=False) -> Image.Image:
    """Use fewer, thicker shapes for sizes where fine details would blur."""
    icon = Image.new("RGBA", (SIDE, SIDE))
    pen = ImageDraw.Draw(icon)

    def oval(color, x, y, rx, ry=None):
        ry = ry or rx
        pen.ellipse((x-rx, y-ry, x+rx, y+ry), fill=color)

    # A gold tile with a coral hill, the opposite of the bird's cool teal.
    pen.rectangle((0, 0, SIDE, SIDE), fill="#ffcd44")
    oval("#ffdf7d", 300, 250, 420)
    oval("#f4795b", 420, 1240, 820, 520)

    # Swept wing feathers behind the head.
    for color, tip, base in (("#0d6f77", (30, 300), (470, 820)), ("#5cd6cf", (60, 520), (430, 900))):
        pen.polygon([tip, (430, 400), base, (190, 800)], fill=color)
    edge = 52 if small else 34
    oval(NAVY, 470, 580, 330 + edge)
    # Long needle beak, pointing up like a launch.
    pen.polygon([(690, 470), (985, 300), (1000, 325), (740, 690)], fill=NAVY)
    if not small:
        pen.polygon([(760, 505), (935, 368), (770, 590)], fill="#4d6178")
    oval("#22b9b4", 470, 580, 330)
    if not small:
        oval("#5fdcd3", 400, 440, 190, 130)
    # The bright throat follows the curve of the body, so clip it to the head.
    head = Image.new("L", icon.size)
    ImageDraw.Draw(head).ellipse((140, 250, 800, 910), fill=255)
    throat = Image.new("L", icon.size)
    ImageDraw.Draw(throat).ellipse((330, 700, 1010, 1180), fill=255)
    icon.paste("#e0468c", mask=ImageChops.multiply(head, throat))

    # One large, friendly eye.
    eye = 150 if small else 132
    oval(NAVY, 560, 510, eye + 22)
    oval("white", 560, 510, eye)
    oval(NAVY, 592, 500, eye * .6)
    oval("white", 625, 462, eye * .24)

    mask = Image.new("L", icon.size)
    ImageDraw.Draw(mask).rounded_rectangle((24, 24, SIDE-24, SIDE-24), 220, fill=255)
    icon.putalpha(ImageChops.multiply(icon.getchannel("A"), mask))
    return icon


def main() -> None:
    large, small = draw(), draw(small=True)
    frames = [(small if size <= 40 else large).resize((size, size), Image.Resampling.LANCZOS)
              for size in SIZES]
    frames[-1].save(IMAGES / "icon.png")
    frames[-1].save(IMAGES / "icon.ico", sizes=[(size, size) for size in SIZES],
                    append_images=frames[:-1])


if __name__ == "__main__":
    main()
