"""Full HD controls and results. Hit testing stays in the 720p game world."""

from functools import lru_cache
from math import pi
from textwrap import wrap

import pygame as pg

from game import settings
from game.ui import assets
from game.ui.assets import hd
from game.vision.pointer import PointerState

INK = "#102039"
PANEL = "#192e4a"
RIM = "#426183"
GOLD = "#ffcd44"
MINT = "#68f1d3"
WHITE = "#f8fcff"


def _center(screen, image, point):
    screen.blit(image, image.get_rect(center=point))


@lru_cache(maxsize=64)
def _text(message, size, color=WHITE, *, detail=False):
    font = assets.font(size) if detail else pg.font.Font(settings.DISPLAY_FONT_PATH, size)
    image = font.render(message, True, color)
    return image.subsurface(image.get_bounding_rect())


def _box(size, radius, fill, edge, shadow):
    """Build a smooth raised face with a narrow top highlight."""
    w, h = size
    face = pg.Surface((2*w, 2*h+14), pg.SRCALPHA)
    rect = pg.Rect(0, 0, 2*w, 2*h)
    pg.draw.rect(face, shadow, rect.move(0, 12), border_radius=radius*2)
    pg.draw.rect(face, edge, rect, border_radius=radius*2)
    pg.draw.rect(face, fill, rect.inflate(-8, -8).move(0, 2), border_radius=radius*2-4)
    return pg.transform.smoothscale(face, (w, h+7))


def _star(canvas, center, radius, color):
    points = [pg.Vector2(center) + pg.Vector2(0, -radius*(.52 if i%2 else 1)).rotate(i*36)
              for i in range(10)]
    pg.draw.polygon(canvas, color, points)


@lru_cache(maxsize=16)
def _icon(name, size, color):
    canvas = pg.Surface((200, 200), pg.SRCALPHA)
    if name == "pause":
        for x in (43, 115):
            pg.draw.rect(canvas, color, (x, 29, 42, 142), border_radius=14)
    elif name == "resume":
        pg.draw.polygon(canvas, color, [(54, 18), (54, 182), (180, 100)])
    elif name == "minimize":
        pg.draw.rect(canvas, color, (27, 86, 146, 28), border_radius=14)
    elif name in ("eye", "off"):
        points = [(x, 100 + sign*round(62*(1-((x-100)/96)**2)))
                  for sign in (1, -1) for x in range(4, 197, 2)]
        pg.draw.polygon(canvas, color, points[:97] + points[97:][::-1])
        pg.draw.circle(canvas, INK, (100, 100), 42)
        pg.draw.circle(canvas, color, (100, 100), 22)
        if name == "off":
            for width, fill in ((42, INK), (20, "#ff8a7c")):
                pg.draw.line(canvas, fill, (27, 27), (173, 173), width)
    elif name == "retry":
        pg.draw.arc(canvas, color, (24, 24, 152, 152), -pi*.78, pi*.8, 25)
        pg.draw.polygon(canvas, color, [(6, 13), (11, 92), (89, 80)])
    elif name == "levels":
        pg.draw.polygon(canvas, color, [(4, 58), (100, 13), (196, 58), (100, 105)])
        for y in (93, 132):
            pg.draw.lines(canvas, color, False, [(13, y), (100, y+42), (187, y)], 19)
    elif name == "star":
        _star(canvas, (100, 108), 100, "#e18a1e")
        _star(canvas, (100, 98), 98, color)
        pg.draw.polygon(canvas, "#fff4a1", [(100, 6), (100, 96), (71, 58)])
    return pg.transform.smoothscale(canvas, (size, size))


@lru_cache(maxsize=12)
def _control(icon, hovered):
    active = icon in ("pause", "resume")
    face = pg.Surface((216, 216), pg.SRCALPHA)
    pg.draw.circle(face, (5, 14, 32, 150), (108, 114), 99)
    pg.draw.circle(face, MINT if hovered else INK, (108, 106), 99)
    pg.draw.circle(face, "#ed961e" if active else RIM, (108, 106), 91)
    pg.draw.circle(face, "#fff3a3" if active else "#6283a2", (108, 100), 88)
    pg.draw.circle(face, GOLD if active else PANEL, (108, 103), 85)
    face = pg.transform.smoothscale(face, (108, 108))
    _center(face, _icon(icon, 54, INK if active else WHITE), (54, 52))
    return face


@lru_cache(maxsize=3)
def _medal(state):
    canvas = pg.Surface((400, 400), pg.SRCALPHA)
    for radius, color in [(194, INK), (182, "#eb8e21"), (172, "#ffef9d"), (158, GOLD)]:
        pg.draw.circle(canvas, color, (200, 200), radius)
    if state == "lost":
        for radius, color in [(125, "#ad382e"), (115, "#ff684c"), (87, WHITE),
                              (60, "#ff684c"), (32, WHITE)]:
            pg.draw.circle(canvas, color, (195, 209), radius)
        pg.draw.line(canvas, INK, (194, 211), (310, 95), 21)
        pg.draw.polygon(canvas, "#197d87", [(260, 145), (263, 84), (323, 24),
                                            (323, 81), (378, 81), (316, 143)])
        pg.draw.polygon(canvas, MINT, [(260, 145), (263, 84), (323, 24), (323, 81)])
    elif state == "won":
        pg.draw.polygon(canvas, INK, [(78, 135), (145, 176), (200, 93), (255, 176),
                                      (322, 135), (293, 251), (107, 251)])
        pg.draw.rect(canvas, INK, (109, 265, 182, 24), border_radius=12)
        _star(canvas, (200, 197), 43, GOLD)
    else:
        _center(canvas, _icon("pause", 180, INK), (200, 200))
    return pg.transform.smoothscale(canvas, (180, 180))


@lru_cache(maxsize=16)
def _score(value):
    number = _text(f"{value:,}", 46)
    label = _text("SCORE", 24, GOLD)
    width = 84 + label.get_width() + 16 + number.get_width() + 30
    box = _box((width, 84), 42, INK, RIM, "#0a1729")
    _center(box, _icon("star", 50, GOLD), (44, 43))
    box.blit(label, label.get_rect(midleft=(84, 44)))
    box.blit(number, number.get_rect(midright=(width-30, 43)))
    return box


@lru_cache(maxsize=8)
def _action(label, primary, hovered):
    face = _box(hd(settings.RETRY_RECT[2:]), 31,
                ("#ffe37a" if hovered else GOLD) if primary else ("#386087" if hovered else "#294766"),
                "#fff3aa" if primary else (MINT if hovered else "#507298"),
                "#d8861e" if primary else "#0c1b33")
    ink = INK if primary else WHITE
    icon = _icon("retry" if primary else "levels", 42, ink)
    title = _text(label, 42 if primary else 36, ink)
    x = (face.get_width()-title.get_width()-58)//2
    face.blit(icon, (x, 27))
    face.blit(title, title.get_rect(midleft=(x+58, 48)))
    return face


@lru_cache(maxsize=3)
def _panel(state):
    panel = _box((648, 606), 56, PANEL, RIM, "#0a172c")
    title = {"paused": "Paused", "won": "Level cleared!", "lost": "Out of birds!"}[state]
    _center(panel, _text(title, 80), (324, 145))
    for x in (62, 510):
        pg.draw.rect(panel, RIM, (x, 236, 76, 3), border_radius=1)
    for x, y, size in ((135, 65, 14), (195, 35, 24), (453, 35, 24), (513, 65, 14)):
        pg.draw.polygon(panel, GOLD if size == 24 else MINT,
                        [(x, y-size//2), (x+size//3, y), (x, y+size//2), (x-size//3, y)])
    return panel


def camera_notice(status, visible, modal=False):
    if status.error:
        message = status.error
    elif status.size is None:
        message = "Starting hand tracking…" if status.index is None else f"Opening camera {status.index}…"
    elif not visible:
        message = "Show your hand to the camera"
    else:
        return None

    keys = [("B", "Background"), ("C", "Change camera")] if status.can_switch else [("Esc", "Quit")]
    rows = [part for line in message.splitlines() for part in wrap(line, 54)]
    if modal and len(rows) > 2:
        rows = [rows[0], "See game.log for details."]
    lines = [_text(line, 22, detail=True) if status.error else _text(line, 34) for line in rows]
    hints = [(_text(key, 20, INK, detail=True), _text(label, 20, "#d5e6fb", detail=True))
             for key, label in keys]
    badges = [max(32, key.get_width()+14) for key, _ in hints]
    total = sum(badge+label.get_width()+36 for badge, (_, label) in zip(badges, hints))-26
    w = max(total, *(line.get_width() for line in lines))+68
    h = 80 + 36*len(lines)
    box = _box((w, h), 30, INK, RIM, "#0a1729")
    for i, line in enumerate(lines):
        _center(box, line, (w//2, 36+i*36))
    x = (w-total)//2
    for badge, (key, label) in zip(badges, hints):
        pg.draw.rect(box, MINT, (x, h-52, badge, 32), border_radius=8)
        _center(box, key, (x+badge//2, h-36))
        box.blit(label, label.get_rect(midleft=(x+badge+10, h-36)))
        x += badge+label.get_width()+36
    return box


class HUD:
    def __init__(self):
        self.guide = True
        self.paused = False
        self.retry = pg.Rect(settings.RETRY_RECT)
        self.switch = self.retry.move(0, 80)
        self.hover = None
        self.started = 0
        self.used = False
        self.progress = 0

    def _controls(self, finished):
        if finished:
            yield "minimize", "minimize", settings.PAUSE_CENTER
        else:
            yield "pause", "resume" if self.paused else "pause", settings.PAUSE_CENTER
            yield "guide", "eye" if self.guide else "off", settings.GUIDE_CENTER
            yield "minimize", "minimize", settings.MINIMIZE_CENTER

    def _hit(self, state, finished):
        point = pg.Vector2(state.x, state.y)
        if not state.visible:
            return None
        for key, _, center in self._controls(finished):
            if point.distance_to(center) <= settings.CONTROL_RADIUS:
                return key
        if self.paused or finished:
            if self.retry.collidepoint(point):
                return "retry"
            if self.switch.collidepoint(point):
                return "switch"
        return None

    def read(self, state: PointerState, finished: bool):
        """Trigger once each time the pointer is held over a control."""
        hover = self._hit(state, finished)
        if self.hover != hover:
            self.hover = hover
            self.started = state.timestamp_ms
            self.progress = 0
            self.used = False
        if hover is None or self.used:
            return None
        self.progress = (state.timestamp_ms - self.started) / settings.RETRY_HOLD_MS
        if self.progress >= 1:
            self.used = True
            self.progress = 0
            return hover
        return None

    def draw(self, screen, score, finished, won, other_level):
        modal = self.paused or finished
        screen.fill((3, 10, 29, 157) if modal else (0, 0, 0, 0))
        for key, icon, center in self._controls(finished):
            here = hd(center)
            _center(screen, _control(icon, self.hover == key), here)
            if self.hover == key and self.progress:
                bounds = pg.Rect(0, 0, 112, 112)
                bounds.center = here
                pg.draw.arc(screen, MINT, bounds, pi/2, pi/2+2*pi*self.progress, 7)

        points = _score(score)
        if not modal:
            screen.blit(points, points.get_rect(topright=(screen.get_width()-32, 34)))
            return

        state = "paused" if self.paused else ("won" if won else "lost")
        screen.blit(_panel(state), (636, 246))
        _center(screen, _medal(state), (960, 246))
        _center(screen, points, (960, 482))
        for key, rect, label in (
            ("retry", self.retry, "Restart" if self.paused else "Play again"),
            ("switch", self.switch, other_level),
        ):
            screen.blit(_action(label, key == "retry", self.hover == key), hd(rect.topleft))
            if self.hover == key and self.progress:
                x, y = hd(rect.bottomleft)
                pg.draw.rect(screen, MINT, (x, y+12, round(hd(rect.size)[0]*self.progress), 7),
                             border_radius=3)
