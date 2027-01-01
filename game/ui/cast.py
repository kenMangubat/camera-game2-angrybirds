"""Original Fingerfling characters, drawn in code: five birds and the hogs."""

from math import cos, pi, sin

import pygame as pg

SCALE = 4  # Draw large, then shrink for smooth edges.
DARK = "#2a1d33"


class _Pen:
    """Draw in units of the collider radius, measured from the body's centre."""

    def __init__(self, radius):
        side = round(radius * 4) * SCALE
        self.canvas = pg.Surface((side, side), pg.SRCALPHA)
        self.c, self.r = side / 2, radius * SCALE

    def at(self, x, y):
        return self.c + x*self.r, self.c + y*self.r

    def oval(self, color, x, y, rx, ry):
        left, top = self.at(x-rx, y-ry)
        pg.draw.ellipse(self.canvas, color, (left, top, 2*rx*self.r, 2*ry*self.r))

    def shape(self, color, *points):
        pg.draw.polygon(self.canvas, color, [self.at(*point) for point in points])

    def line(self, color, width, *points):
        points = [self.at(*point) for point in points]
        pg.draw.lines(self.canvas, color, False, points, max(2, round(width*self.r)))

    def eye(self, x, y, size, iris="#3b2a4a"):
        """A round, bright and friendly eye."""
        self.oval(DARK, x, y, size*1.16, size*1.16)
        self.oval("white", x, y, size, size)
        self.oval(iris, x+size*.18, y+size*.05, size*.62, size*.62)
        self.oval("white", x+size*.36, y-size*.2, size*.22, size*.22)

    def finish(self):
        return pg.transform.smoothscale_by(self.canvas, 1 / SCALE)


def _robin(p):
    """Ember: an orange songbird with a cream chest and a blue scarf."""
    for dy in (-.18, .06, .3):
        p.shape("#a8501c", (-.7, dy-.12), (-1.55, dy-.1+dy*.5), (-1.4, dy+.16+dy*.5), (-.7, dy+.2))
    p.oval("#8f4217", 0, 0, 1, 1)
    p.oval("#f08a3c", 0, 0, .91, .91)
    p.oval("#ffe9c9", .28, .42, .54, .44)
    p.oval("#c9652a", -.38, .18, .42, .3)
    p.line("#1f5fa8", .2, (-.72, .1), (-.2, .36), (.42, .38), (.84, .16))
    p.shape("#2f7fd0", (-.6, .12), (-1.12, .62), (-.78, .74), (-.36, .3))
    p.eye(.4, -.26, .25)
    p.shape("#5b4632", (.78, -.24), (1.28, -.06), (.78, .06))


def _hummingbird(p):
    """Dash: a slim teal hummingbird with a long needle beak."""
    p.shape("#0d6f77", (-.6, -.1), (-1.8, -.3), (-1.45, .04), (-1.8, .4), (-.6, .3))
    p.shape("#9ff3ea", (-.05, -.3), (-1.1, -1.35), (-.85, -.45))
    p.shape("#5cd6cf", (.1, -.2), (-.55, -1.5), (-.4, -.2))
    p.oval("#0b5a63", 0, .06, 1, .66)
    p.oval("#22b9b4", 0, .05, .91, .57)
    p.oval("#d8fff6", .12, .32, .58, .26)
    p.oval("#e0468c", .5, .28, .28, .2)
    p.line("#33424d", .11, (.85, -.02), (1.9, -.16))
    p.eye(.5, -.1, .2)


def _chick(p, x=0, y=0, k=1):
    """One fluffy lilac chick with a curl of down on its head."""
    p.line("#6a46a5", .09*k, (x, y-.8*k), (x-.1*k, y-1.15*k), (x+.16*k, y-1.2*k))
    for i in range(10):
        angle = i*pi/5
        p.oval("#7d55bd", x+cos(angle)*.78*k, y+sin(angle)*.78*k, .26*k, .26*k)
    p.oval("#b48be8", x, y, .84*k, .84*k)
    p.oval("#eadbff", x+.1*k, y+.42*k, .46*k, .32*k)
    p.oval("#9a6fd6", x-.5*k, y+.14*k, .24*k, .32*k)
    p.eye(x+.02*k, y-.16*k, .2*k)
    p.eye(x+.5*k, y-.16*k, .2*k)
    p.shape("#ff9d5c", (x+.14*k, y+.06*k), (x+.42*k, y+.06*k), (x+.28*k, y+.28*k))


def _owl(p):
    """Boulder: a heavy grey owl with wide eye discs and ear tufts."""
    for side in (-1, 1):
        p.shape("#4b5364", (side*.3, -.8), (side*.86, -1.22), (side*.82, -.5))
    p.oval("#4b5364", 0, 0, 1, 1)
    p.oval("#8792a6", 0, 0, .92, .92)
    p.oval("#d5dce6", 0, .48, .58, .44)
    for y, xs in ((.34, (-.3, 0, .3)), (.56, (-.16, .16))):
        for x in xs:
            p.line("#8792a6", .07, (x-.1, y), (x, y+.1), (x+.1, y))
    for side in (-1, 1):
        p.oval("#5f6a7e", side*.84, .2, .2, .48)
        p.oval("#e8edf4", side*.36, -.24, .38, .38)
        p.eye(side*.34, -.24, .23, "#c98a1b")
    p.shape("#e0a63a", (-.13, -.1), (.13, -.1), (0, .2))


def _cockatoo(p):
    """Nova: a white cockatoo whose golden crest spreads like sunrise."""
    for i in range(6):
        angle = -pi*.95 + i*pi*.15
        x, y = cos(angle), sin(angle)
        p.line("#d98a12", .26, (x*.6, y*.6), (x*1.48, y*1.48))
        p.line("#ffd24d", .16, (x*.6, y*.6), (x*1.45, y*1.45))
        p.oval("#ffd24d", x*1.47, y*1.47, .13, .13)
    p.shape("#d9d3c4", (-.6, .2), (-1.45, .62), (-1.1, .88), (-.3, .72))
    p.oval("#b5aa94", 0, 0, 1, 1)
    p.oval("#fffdf5", 0, 0, .91, .91)
    p.oval("#ece4d2", -.36, .26, .42, .34)
    p.oval("#ffc2a8", .3, .14, .17, .12)
    p.eye(.36, -.2, .25, "#2c5d8f")
    p.shape("#565062", (.74, -.22), (1.16, -.02), (.98, .36), (.72, .14))


BIRDS = {"ember": _robin, "dash": _hummingbird, "spark": _chick, "boulder": _owl, "nova": _cockatoo}


def bird(kind, radius):
    """Return a sprite centred on the collider. A "spark" is one of Trio's chicks."""
    pen = _Pen(radius)
    if kind == "trio":
        for x, y in ((-.5, .4), (.54, .4), (0, -.42)):
            _chick(pen, x, y, .62)
    else:
        BIRDS[kind](pen)
    return pen.finish()


def hog(radius, boss=False):
    """A pink farm pig in a neckerchief, or the bristly plum boar who leads them."""
    p = _Pen(radius)
    skin, edge, ear, snout = (("#7b4a68", "#3c2036", "#5d3350", "#a8738f") if boss
                              else ("#f4a6b4", "#9a4a5e", "#dd7f93", "#ffccd3"))
    if boss:  # A swept mane instead of the smaller pigs' smooth heads.
        for i in range(7):
            angle = -pi*.86 + i*pi*.12
            x, y = cos(angle), sin(angle)
            p.shape("#2b1830", (x*.8-y*.16, y*.8+x*.16), (x*1.36-.1, y*1.36), (x*.8+y*.16, y*.8-x*.16))
    p.oval(edge, 0, 0, 1, 1)
    p.oval(skin, 0, 0, .91, .91)
    for side in (-1, 1):  # Folded, drooping ears.
        p.shape(edge, (side*.34, -.86), (side*1.06, -.84), (side*1.0, -.1))
        p.shape(ear, (side*.44, -.79), (side*.97, -.76), (side*.95, -.26))
        p.eye(side*.36, -.26, .19, "#8c2f2f" if boss else "#4a3226")
    if boss:
        for side in (-1, 1):
            p.shape(edge, (side*.34, .4), (side*.78, .36), (side*.84, -.14), (side*.56, .2))
            p.shape("#fff3da", (side*.42, .35), (side*.7, .32), (side*.8, -.04), (side*.58, .24))
    else:
        p.shape("#2f6fb5", (-.72, .58), (.72, .58), (0, 1.02))
        for x, y in ((-.26, .68), (.26, .68), (0, .82)):
            p.oval("white", x, y, .06, .06)
    p.oval(edge, 0, .2, .46, .33)
    p.oval(snout, 0, .19, .39, .26)
    for side in (-1, 1):
        p.oval(edge, side*.15, .19, .07, .12)
    return p.finish()
