"""Original main menu artwork: a hand of light launches birds at a scrapyard tower."""

from math import cos, pi, sin
from random import Random

import pygame as pg

from game import settings
from game.ui import cast

INK = "#2b1740"
MINT = "#68f1d3"
S = 2  # Paint large, then shrink for smooth edges.


class _Paint:
    def __init__(self):
        width, height = settings.RENDER_SIZE
        self.image = pg.Surface((width*S, height*S))

    def poly(self, color, points, edge=0):
        points = [(x*S, y*S) for x, y in points]
        pg.draw.polygon(self.image, color, points)
        if edge:
            pg.draw.polygon(self.image, INK, points, edge*S)
            for point in points:
                pg.draw.circle(self.image, INK, point, edge*S//2)

    def oval(self, color, x, y, rx, ry=None):
        ry = ry or rx
        pg.draw.ellipse(self.image, color, ((x-rx)*S, (y-ry)*S, 2*rx*S, 2*ry*S))

    def line(self, color, width, *points):
        points = [(x*S, y*S) for x, y in points]
        pg.draw.lines(self.image, color, False, points, width*S)
        for point in points:
            pg.draw.circle(self.image, color, point, width*S//2)

    def plank(self, x, y, w, h, angle, color="#d98b3f", shine="#f5b465"):
        """A tilted beam with a light upper edge and two nails."""
        c, s = cos(angle*pi/180), sin(angle*pi/180)

        def at(px, py):
            return x + px*c - py*s, y + px*s + py*c
        a, b = w/2, h/2
        self.poly(color, [at(-a, -b), at(a, -b), at(a, b), at(-a, b)], 6)
        self.line(shine, 5, at(-a+12, -b+10), at(a-12, -b+10))
        for px in (-a+20, a-20):
            self.oval(INK, *at(px, 3), 5)

    def gear(self, color, x, y, radius, hole):
        points = []
        for i in range(40):
            reach = radius if i % 4 < 2 else radius*.8
            points.append((x + cos(i*pi/20)*reach, y + sin(i*pi/20)*reach))
        self.poly(color, points)
        self.oval(hole, x, y, radius*.34)


def _backdrop(p):
    palette = [(0, "#3a2a72"), (330, "#a4488c"), (600, "#f4785f"), (820, "#ffc56b"), (1080, "#ffe2a0")]
    for (top, a), (bottom, b) in zip(palette, palette[1:]):
        for y in range(top*S, bottom*S):
            pg.draw.line(p.image, pg.Color(a).lerp(b, (y/S-top)/(bottom-top)), (0, y), (1920*S, y))
    rng = Random(4)
    for _ in range(60):
        p.oval("#d9c8ff", rng.uniform(0, 1920), rng.uniform(0, 260), rng.uniform(1, 3))
    p.oval("#ffdf94", 960, 800, 330)
    p.oval("#fff0c2", 960, 800, 270)
    # Scrap hills with half-buried gears and crooked chimneys.
    far, near = "#8a3f7c", "#5b2c66"
    for x, y, r in ((180, 800, 120), (1660, 770, 150), (1250, 850, 80)):
        p.gear(far, x, y, r, "#c75f7c")
    p.poly(far, [(0, 830), (220, 780), (470, 850), (760, 815), (1080, 865), (1400, 800),
                 (1700, 790), (1920, 840), (1920, 1080), (0, 1080)])
    for x, y, lean in ((60, 690, -12), (1820, 650, 14), (1745, 720, 6)):
        p.poly(near, [(x, 930), (x+lean, y), (x+lean+46, y), (x+50, 930)])
        p.poly(near, [(x+lean-8, y), (x+lean+54, y), (x+lean+54, y+18), (x+lean-8, y+18)])
    p.poly(near, [(0, 905), (300, 870), (640, 925), (980, 900), (1340, 935), (1650, 890),
                  (1920, 920), (1920, 1080), (0, 1080)])
    p.poly("#33204a", [(0, 985), (420, 965), (960, 990), (1500, 965), (1920, 985), (1920, 1080), (0, 1080)])


def _tower(p):
    """The tower breaks up outward, leaving the middle clear for the buttons."""
    p.plank(1450, 870, 34, 210, -7)
    p.plank(1745, 870, 34, 210, 6)
    p.plank(1600, 752, 420, 34, 4)
    p.plank(1500, 640, 32, 190, -16, "#5d7388", "#a9bfd1")
    p.plank(1735, 650, 32, 180, 20, "#5d7388", "#a9bfd1")
    p.plank(1650, 515, 330, 32, -13)
    rng = Random(11)
    for _ in range(18):
        x, y, r = rng.uniform(1290, 1880), rng.uniform(440, 940), rng.uniform(8, 20)
        turn = rng.uniform(0, 6)
        p.poly(rng.choice(("#f5b465", "#a9bfd1", "#8fe0ff")),
               [(x+cos(turn+a)*r, y+sin(turn+a)*r) for a in (0, 2.2, 4)], 3)
    # Where the first bird hit.
    star = [(1385+cos(i*pi/9)*(92 if i % 2 else 48), 600+sin(i*pi/9)*(92 if i % 2 else 48))
            for i in range(18)]
    p.poly("#ffcd44", star, 6)
    p.oval("#fff6d6", 1385, 600, 34)


def _slingshot(p):
    """A bolted pipe slingshot, pulled by a hand drawn like the tracking overlay."""
    for side in (-1, 1):
        p.line(INK, 58, (470, 985), (470, 850), (470+side*78, 740), (470+side*78, 650))
    for side in (-1, 1):
        p.line("#3f8f9b", 40, (470, 985), (470, 850), (470+side*78, 740), (470+side*78, 650))
        p.line("#8fd8d8", 8, (462, 975), (462, 852), (462+side*78, 742), (462+side*78, 655))
        p.oval("#ffcd44", 470+side*78, 668, 26)
    tip = (236, 800)
    for anchor in ((392, 668), (548, 668)):
        p.line(INK, 20, anchor, tip)
        p.line("#ff6f6f", 11, anchor, tip)
    wrist = (40, 1010)
    fingers = [[(92, 930), (150, 872), (196, 832), tip], [(118, 960), (178, 925), (190, 895), (160, 890)],
               [(128, 992), (184, 972), (188, 944), (158, 938)], [(122, 1022), (168, 1014), (172, 990), (146, 984)],
               [(52, 930), (76, 868), (112, 826), (150, 806)]]
    for finger in fingers:
        p.line(INK, 22, wrist, *finger)
    for finger in fingers:
        p.line("#eafffa", 8, wrist, *finger)
        for joint in finger:
            p.oval(INK, *joint, 15)
            p.oval(MINT, *joint, 10)
    for i in range(9):  # The launch arc ends at the hit.
        t = i/8
        p.oval("#fff6d6", 590+t*700, 640 - 175*sin(pi*(.12+t*.8)), 9-t*2)


def scene():
    """Return the full-size still artwork."""
    p = _Paint()
    _backdrop(p)
    _tower(p)
    _slingshot(p)
    image = pg.transform.smoothscale(p.image, settings.RENDER_SIZE)

    def place(sprite, x, y, turn=0):
        sprite = pg.transform.rotozoom(sprite, turn, 1)
        image.blit(sprite, sprite.get_rect(center=(x, y)))

    place(cast.hog(76, boss=True), 1600, 905, -6)
    place(cast.hog(56), 1612, 680, 14)
    place(cast.hog(50), 1835, 470, -28)
    place(cast.bird("boulder", 74), 640, 920)
    place(cast.bird("ember", 54), 236, 795, 18)
    return image


def flyers():
    """Sprites that bob gently over the artwork, with their centres."""
    return [(pg.transform.rotozoom(cast.bird("dash", 66), 10, 1), (1270, 470)),
            (pg.transform.rotozoom(cast.bird("nova", 60), 8, 1), (180, 500)),
            (cast.bird("trio", 62), (420, 480))]
