"""Main menu poster with the classic cast from the supplied screenshots."""

from math import cos, pi, sin
from random import Random

import pygame as pg

from game import settings
from game.ui import assets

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

    def plank(self, x, y, w, h, angle):
        """A tilted beam with a light upper edge and two nails."""
        color, shine = "#d98b3f", "#f5b465"
        c, s = cos(angle*pi/180), sin(angle*pi/180)

        def at(px, py):
            return x + px*c - py*s, y + px*s + py*c
        a, b = w/2, h/2
        self.poly(color, [at(-a, -b), at(a, -b), at(a, b), at(-a, b)], 6)
        self.line(shine, 5, at(-a+9, -b+8), at(a-9, -b+8))
        self.line("#8c442f", 6, at(-a+8, b-7), at(a-8, b-7))
        self.poly("#b55d2a", [at(-a+42, 0), at(a/4, -3), at(-a/3, 4)])
        self.poly(shine, [at(-a/5, 7), at(a-27, -3), at(a-52, 4)])
        for px in (-a+20, a-20):
            self.oval(INK, *at(px, 2), 7)
            self.oval("#dfcec3", *at(px-1, 0), 3)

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
    for x, y, r in ((184, 170, 7), (420, 104, 13), (1496, 190, 11), (1740, 96, 8),
                    (96, 423, 12), (596, 375, 9), (1816, 258, 12)):
        p.poly("#ffe6b6", [(x, y-r), (x+r*.2, y-r*.2), (x+r*.7, y), (x+r*.2, y+r*.2),
                           (x, y+r), (x-r*.2, y+r*.2), (x-r*.7, y), (x-r*.2, y-r*.2)])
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
    for x in range(0, 1920, 11):
        y = 978 + 10*sin(x/110)
        h = rng.randrange(8, 32)
        p.poly("#33204a", [(x-8, y+22), (x-3, y), (x+rng.randrange(-14, 15), y-h),
                           (x+5, y), (x+15, y-h*.6), (x+11, y+22)])


def _wordmark(p):
    """Bake smooth lettering into the poster so it is drawn only once."""
    font = pg.font.Font(settings.DISPLAY_FONT_PATH, 200*S)
    layers = []
    for title, cy in (("ANGRY BIRDS", 94), ("Fingerfling", 262)):
        face = font.render(title, True, "white")
        face = face.subsurface(face.get_bounding_rect())
        rect = face.get_rect(center=(960*S, cy*S))
        edge = face.copy()
        edge.fill("#102039", special_flags=pg.BLEND_RGB_MULT)
        for angle in range(0, 360, 10):
            offset = pg.Vector2(14*S, 0).rotate(angle)
            x, y = round(offset.x), round(offset.y)
            p.image.blit(edge, rect.move(x, y+15*S))
            p.image.blit(edge, rect.move(x, y))
        layers.append((face, rect))
    for face, rect in layers:
        p.image.blit(face, rect.move(0, -3*S))
        ramp = pg.Surface((1, rect.height))
        for y in range(rect.height):
            ramp.set_at((0, y), pg.Color("#ffed85").lerp("#ffad1f", y/rect.height))
        face.blit(pg.transform.scale(ramp, rect.size), (0, 0), special_flags=pg.BLEND_RGB_MULT)
        p.image.blit(face, rect)


def _tower(p):
    """The tower breaks up outward, leaving the middle clear for the buttons."""
    p.oval("#211435", 1610, 986, 240, 20)
    p.plank(1438, 870, 238, 48, 84)
    p.plank(1792, 870, 236, 48, 96)
    p.plank(1614, 732, 480, 48, 0)
    p.plank(1485, 612, 198, 42, 77)
    p.plank(1777, 608, 202, 42, 105)
    p.plank(1658, 460, 414, 46, -11)
    rng = Random(11)
    for x, y in ((1300, 645), (1356, 598), (1440, 345), (1510, 372), (1570, 312),
                 (1856, 523), (1854, 610), (1890, 574), (1370, 806), (1840, 890)):
        r = rng.uniform(9, 21)
        turn = rng.uniform(0, 6)
        p.poly(rng.choice(("#f5b465", "#a9bfd1", "#8fe0ff")),
               [(x+cos(turn+a)*r, y+sin(turn+a)*r) for a in (0, 2.2, 4)], 3)
    # Where the first bird hit.
    for radius, color in ((110, "#ff8628"), (78, "#ffda42"), (47, "#fffbe0")):
        points = [(1442+cos(i*pi/9)*radius*(1 if i % 2 else .43),
                   498+sin(i*pi/9)*radius*(1 if i % 2 else .43)) for i in range(18)]
        p.poly(color, points, 5 if radius == 110 else 0)


def _slingshot(p):
    """Draw the wooden fork and the bands behind the loaded bird."""
    p.oval("#211435", 482, 978, 92, 13)
    for width, color in ((66, INK), (52, "#935029"), (35, "#d98131")):
        for side in (-1, 1):
            p.line(color, width, (482, 956), (482, 790), (482+side*72, 670),
                   (482+side*94, 510))
    for side in (-1, 1):
        x = 482 + side*94
        p.line("#ffc35b", 8, (472, 784), (472+side*72, 667), (x-10, 510))
        p.oval(INK, x, 508, 32, 14)
        p.oval("#ffcf7a", x, 507, 25, 9)
        p.oval("#a85622", x, 507, 14, 4)
        p.line(INK, 29, (x, 551), (166, 733))
        p.line("#a13d39", 16, (x, 549), (166, 731))
        for dy in (540, 556, 572):
            p.line(INK, 19, (x-28, dy), (x+28, dy))
            p.line("#84302d", 10, (x-25, dy-2), (x+25, dy-2))
    p.line("#ffc35b", 8, (472, 785), (472, 949))
    p.oval("#884125", 492, 875, 6, 21)
    # Leave the title and the three buttons clear of the flight path.
    for i in range(14):
        t = i/13
        p.oval("#fff6d6", 632+t*494, 493-102*sin(pi*(.04+t*.84)), 8-t*4)
    for x, y, length in ((1140, 406, 142), (1165, 441, 124), (1096, 364, 201)):
        p.poly("#fff3ae", [(x, y), (x+length, y+28), (x+length, y+39)])
    for x, y in ((91, 329), (52, 380), (137, 393)):
        p.poly("#ffb681", [(x, y), (251, y-38), (248, y-22)])
    for angle in (-145, -110, -77, -42, -8):
        ray = pg.Vector2(1, 0).rotate(angle)
        fuse = pg.Vector2(254, 178)
        p.line("#ffda50", 7, fuse+ray*33, fuse+ray*53)


def _hand(p):
    """The mint fingertip touches the red bird, as in the camera controls."""
    wrist = (40, 1010)
    fingers = [[(92, 930), (150, 872), (184, 820), (184, 776)], [(118, 960), (178, 925), (190, 895), (160, 890)],
               [(128, 992), (184, 972), (188, 944), (158, 938)], [(122, 1022), (168, 1014), (172, 990), (146, 984)],
               [(52, 930), (76, 868), (112, 826), (133, 801)]]
    for finger in fingers:
        p.line(INK, 22, wrist, *finger)
    for finger in fingers:
        p.line("#eafffa", 8, wrist, *finger)
        for joint in finger:
            p.oval(INK, *joint, 15)
            p.oval(MINT, *joint, 10)


def scene():
    """Compose the menu once from full-resolution sprites, independent of play."""
    red, yellow, black, pig, helmet, aviator = assets.characters()
    p = _Paint()
    _backdrop(p)
    _wordmark(p)
    _tower(p)
    _slingshot(p)

    def place(sprite, width, center, angle=0):
        image = pg.transform.rotozoom(sprite, angle, S*width/sprite.get_width())
        pos = image.get_rect(center=(center[0]*S, center[1]*S))
        p.image.blit(image, pos)

    place(aviator, 226, (1614, 871))
    place(helmet, 202, (1628, 623))
    place(pig, 181, (1708, 341), 11)
    place(red, 296, (213, 658), 10)
    _hand(p)

    def flying(sprite, width, center, angle):
        # Rotate before downsampling to keep the outlines smooth at menu size.
        image = pg.transform.rotozoom(sprite, angle, 1)
        return assets.fit(image, round(image.get_width()*width/sprite.get_width())), center

    flyers = [flying(black, 210, (284, 305), 15),
              flying(yellow, 211, (1324, 450), -13)]
    return pg.transform.smoothscale(p.image, settings.RENDER_SIZE), flyers
