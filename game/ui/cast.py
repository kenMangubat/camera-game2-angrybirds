"""Original Fingerfling characters, drawn in code: comet critters and scrap robots."""

from math import cos, pi, sin

import pygame as pg

SCALE = 4  # Draw large, then shrink for smooth edges.
DARK = "#1b1630"


def _canvas(radius):
    side = round(radius * 4) * SCALE
    return pg.Surface((side, side), pg.SRCALPHA), side // 2, radius * SCALE


def _finish(canvas):
    return pg.transform.smoothscale_by(canvas, 1 / SCALE)


def _star(center, outer, inner, points, turn=-pi/2):
    return [(center[0] + cos(turn + i*pi/points) * (inner if i % 2 else outer),
             center[1] + sin(turn + i*pi/points) * (inner if i % 2 else outer))
            for i in range(points*2)]


def _tail(canvas, c, r, colors, reach):
    for i, color in enumerate(colors):
        k = 1 - i*.24
        pg.draw.polygon(canvas, color, [
            (c, c-r*.9*k), (c-r*reach*.72*k, c-r*.62*k), (c-r*.95*k, c-r*.2*k),
            (c-r*reach*k, c+r*.1*k), (c-r*.95*k, c+r*.38*k),
            (c-r*reach*.66*k, c+r*.74*k), (c, c+r*.9*k)])


def _face(canvas, x, y, r, glow="white"):
    """Two tall glowing eyes and a small grin, shared by every comet."""
    for dx in (-.26, .26):
        pg.draw.ellipse(canvas, DARK, (x+(dx-.15)*r, y-.36*r, .3*r, .5*r))
        pg.draw.ellipse(canvas, glow, (x+(dx-.07)*r, y-.29*r, .17*r, .24*r))
    pg.draw.arc(canvas, DARK, (x-.25*r, y-.02*r, .5*r, .4*r), pi*1.1, pi*1.9, max(3, round(r*.09)))


def comet(kind, radius):
    canvas, c, r = _canvas(radius)
    if kind == "ember":
        _tail(canvas, c, r, ("#c9371f", "#ff7a1f", "#ffc23d"), 1.9)
        pg.draw.circle(canvas, "#8a2716", (c, c), r)
        pg.draw.circle(canvas, "#ff8a2b", (c, c), r*.9)
        pg.draw.circle(canvas, "#ffb454", (c+r*.14, c-r*.16), r*.62)
        _face(canvas, c+r*.2, c, r)
    elif kind == "dash":
        for dy, reach in ((-.45, 1.55), (0, 1.98), (.45, 1.4)):
            pg.draw.line(canvas, "#7ff5e6", (c-r*reach, c+dy*r), (c, c+dy*r), round(r*.16))
        body = [(c+r*1.05, c), (c+r*.35, c-r*.68), (c-r*.5, c-r*.6),
                (c-r*1.1, c), (c-r*.5, c+r*.6), (c+r*.35, c+r*.68)]
        pg.draw.polygon(canvas, "#1fb8b0", body)
        pg.draw.polygon(canvas, "#0b5a63", body, round(r*.12))
        _face(canvas, c+r*.2, c, r*.9, "#eafffb")
    elif kind in ("trio", "spark"):
        spots = [(c, c, r)] if kind == "spark" else [
            (c, c-r*.5, r*.66), (c-r*.55, c+r*.42, r*.66), (c+r*.55, c+r*.42, r*.66)]
        if kind == "trio":
            pg.draw.polygon(canvas, "#e5c6ff", [(x, y) for x, y, _ in spots], round(r*.16))
        for x, y, size in spots:
            pg.draw.polygon(canvas, "#4b1d86", _star((x, y), size*1.12, size*.66, 4))
            pg.draw.polygon(canvas, "#a65cf0", _star((x, y), size*.92, size*.54, 4))
            _face(canvas, x, y+size*.06, size*.72)
    elif kind == "boulder":
        pg.draw.circle(canvas, "#33363f", (c, c), r)
        pg.draw.circle(canvas, "#8a8f9c", (c, c), r*.92)
        for x, y, size in ((-.5, -.42, .2), (-.56, .3, .15), (.06, .66, .17), (.1, -.7, .13)):
            pg.draw.circle(canvas, "#5c616d", (c+x*r, c+y*r), size*r)
            pg.draw.circle(canvas, "#747986", (c+(x+.04)*r, c+(y+.04)*r), size*r*.7)
        _face(canvas, c+r*.25, c+r*.02, r*.9, "#ffe7a3")
    elif kind == "nova":
        pg.draw.polygon(canvas, "#e29a12", _star((c, c), r*1.45, r*.9, 8))
        pg.draw.polygon(canvas, "#ffe27a", _star((c, c), r*1.24, r*.84, 8))
        pg.draw.circle(canvas, "#fffbe6", (c, c), r*.84)
        _face(canvas, c, c, r)
    else:
        raise ValueError(f"Unknown comet: {kind}")
    return _finish(canvas)


def robot(radius, boss=False):
    """A riveted scrap robot inside its round collider."""
    canvas, c, r = _canvas(radius)
    shell, edge, light = (("#8c3f58", "#3d1628", "#ff5a4f") if boss
                          else ("#c07a45", "#4c2b17", "#6ff0ff"))
    for side in (-1, 1):
        pg.draw.line(canvas, edge, (c+side*r*.4, c-r*.7), (c+side*r*.55, c-r*1.2), round(r*.1))
        pg.draw.circle(canvas, light, (c+side*r*.55, c-r*1.2), r*.13)
    body = [(c+cos(pi/8+i*pi/4)*r, c+sin(pi/8+i*pi/4)*r) for i in range(8)]
    pg.draw.polygon(canvas, shell, body)
    pg.draw.polygon(canvas, edge, body, round(r*.12))
    for x, y in ((-.62, -.5), (.62, -.5), (-.62, .5), (.62, .5)):
        pg.draw.circle(canvas, edge, (c+x*r, c+y*r), r*.08)
    pg.draw.rect(canvas, edge, (c-r*.62, c-r*.34, r*1.24, r*.42), border_radius=round(r*.16))
    if boss:
        pg.draw.rect(canvas, light, (c-r*.5, c-r*.2, r, r*.13), border_radius=round(r*.06))
        for x in (-.5, 0, .5):
            pg.draw.polygon(canvas, "#f0b93a", [
                (c+(x-.2)*r, c-r*.84), (c+x*r, c-r*1.24), (c+(x+.2)*r, c-r*.84)])
    else:
        for x in (-.28, .28):
            pg.draw.rect(canvas, light, (c+(x-.12)*r, c-r*.24, r*.24, r*.2))
    pg.draw.rect(canvas, edge, (c-r*.4, c+r*.3, r*.8, r*.3))
    for i in range(4):
        pg.draw.rect(canvas, "#d9d2c4", (c+(-.34+i*.18)*r, c+r*.35, r*.11, r*.2))
    return _finish(canvas)
