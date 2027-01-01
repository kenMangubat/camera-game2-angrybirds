"""The gameplay and window controls, live score and pause/result overlays."""

from math import pi

import pygame as pg

from game import settings
from game.ui import assets
from game.vision.pointer import PointerState


def _button(icon):
    canvas = pg.Surface((200, 200), pg.SRCALPHA)
    for color, y, radius in [((24, 61, 72, 65), 108, 90), ("#b89c35", 99, 89),
                              ("#fffbdb", 97, 88), ("#eea208", 97, 80),
                              ("#ffbf05", 100, 77)]:
        pg.draw.circle(canvas, color, (100, y), radius)
    pg.draw.ellipse(canvas, "#ffed82", (31, 28, 138, 84))
    pg.draw.ellipse(canvas, "#fffac4", (54, 34, 48, 11))
    brown = "#a55409"
    if icon == "pause":
        for x in (54, 106):
            pg.draw.rect(canvas, brown, (x, 55, 42, 93), border_radius=17)
            pg.draw.rect(canvas, "white", (x+4, 60, 33, 78), border_radius=15)
    elif icon == "minimize":
        pg.draw.rect(canvas, brown, (47, 105, 106, 38), border_radius=17)
        pg.draw.rect(canvas, "white", (52, 110, 96, 25), border_radius=12)
    elif icon == "resume":
        pg.draw.polygon(canvas, brown, [(68, 45), (68, 157), (155, 101)])
        pg.draw.polygon(canvas, "white", [(74, 56), (74, 142), (144, 100)])
    else:
        pg.draw.ellipse(canvas, brown, (48, 63, 110, 85))
        pg.draw.ellipse(canvas, "white", (56, 71, 94, 65))
        pg.draw.circle(canvas, brown, (112, 94), 21)
        pg.draw.polygon(canvas, "#ffde50", [(44, 49), (155, 49), (155, 99), (44, 60)])
        pg.draw.line(canvas, brown, (39, 58), (163, 105), 20)
        if icon == "off":
            pg.draw.line(canvas, "#af3217", (46, 150), (152, 46), 13)
    return pg.transform.smoothscale(canvas, (100, 100))


def _title(text, size, cartoon=False):
    """Paint white letters with a continuous dark contour at twice resolution."""
    font = assets.font(size*2)
    width = font.size(text)[0]
    canvas = pg.Surface((width+size, size*4), pg.SRCALPHA)
    edge = max(3, round(size*.12))
    x = edge
    glyphs = []
    for i, letter in enumerate(text if cartoon else [text]):
        glyph = font.render(letter, True, "white")
        if cartoon:
            big = i == 0 or letter.isdigit()
            glyph = pg.transform.smoothscale(
                glyph, (round(glyph.get_width()*.76), int(size*(3.2 if big else 2.52)))
            )
            glyph = pg.transform.rotate(glyph, (-4, 3, -2, 1)[i % 4])
        ink = glyph.subsurface(glyph.get_bounding_rect())
        pos = ink.get_rect(bottomleft=(x, size*3))
        glyphs.append((ink, pos))
        x += pos.width + edge
    for ink, pos in glyphs:
        shadow = ink.copy()
        shadow.fill("#160f0c", special_flags=pg.BLEND_RGB_MULT)
        for angle in range(0, 360, 30):
            offset = pg.Vector2(edge, 0).rotate(angle)
            canvas.blit(shadow, pos.move(round(offset.x), round(offset.y)))
    for ink, pos in glyphs:
        canvas.blit(ink, pos)
    content = canvas.subsurface(canvas.get_bounding_rect())
    return pg.transform.smoothscale(content, (content.get_width()//2, content.get_height()//2))


class HUD:
    def __init__(self):
        self.buttons = {key: _button(key) for key in ("pause", "resume", "eye", "off", "minimize")}
        self.score_label = _title("SCORE:", 32, True)
        self.score = None
        self.guide = True
        self.paused = False
        self.retry = pg.Rect(settings.RETRY_RECT)
        self.switch = self.retry.move(0, 84)
        self.shade = pg.Surface(settings.WINDOW_SIZE, pg.SRCALPHA)
        self.shade.fill((25, 39, 51, 136))
        self.labels = {}
        self.was_pressed = False
        self.hover = None
        self.started = 0
        self.used = False
        self.progress = 0

    def _hit(self, state, finished):
        point = pg.Vector2(state.x, state.y)
        if not state.visible:
            return None
        if point.distance_to(settings.MINIMIZE_CENTER) <= settings.CONTROL_RADIUS:
            return "minimize"
        if not finished:
            if point.distance_to(settings.PAUSE_CENTER) <= settings.CONTROL_RADIUS:
                return "pause"
            if point.distance_to(settings.GUIDE_CENTER) <= settings.CONTROL_RADIUS:
                return "guide"
        if self.paused or finished:
            if self.retry.collidepoint(point):
                return "retry"
            if self.switch.collidepoint(point):
                return "switch"
        return None

    def read(self, state: PointerState, finished: bool, *, allow_click=True):
        """Trigger once per hover or on the first frame of a click."""
        hover = self._hit(state, finished)
        clicked = allow_click and state.curled and not self.was_pressed
        self.was_pressed = state.curled
        if self.hover != hover:
            self.hover = hover
            self.started = state.timestamp_ms
            self.progress = 0
            self.used = False
        if hover is None or (self.used and not clicked):
            return None
        self.progress = (state.timestamp_ms - self.started) / settings.RETRY_HOLD_MS
        if clicked or self.progress >= 1:
            self.used = True
            self.progress = 0
            return hover
        return None

    def _text(self, screen, message, size, center):
        key = (message, size)
        if key not in self.labels:
            self.labels[key] = _title(message, size)
        label = self.labels[key]
        screen.blit(label, label.get_rect(center=center))

    def draw(self, screen, score, finished, won, other_level):
        if self.paused or finished:
            screen.blit(self.shade, (0, 0))
        controls = [("minimize", "minimize", settings.MINIMIZE_CENTER)]
        if not finished:
            controls += [
                ("pause", "resume" if self.paused else "pause", settings.PAUSE_CENTER),
                ("guide", "eye" if self.guide else "off", settings.GUIDE_CENTER),
            ]
        for key, icon, center in controls:
            button = self.buttons[icon]
            screen.blit(button, button.get_rect(center=center))
            if self.hover == key and self.progress:
                bounds = pg.Rect(0, 0, 94, 94)
                bounds.center = center
                pg.draw.arc(screen, "white", bounds, pi/2, pi/2+2*pi*self.progress, 5)
        if self.score != score:
            self.score = score
            self.number = _title(str(score), 32, True)
        screen.blit(self.score_label, (1042, 16))
        screen.blit(self.number, self.number.get_rect(topright=(1264, 16)))
        if self.paused or finished:
            title = "Paused" if self.paused else ("Level cleared!" if won else "Out of birds!")
            self._text(screen, title, 54, (640, 291))
            for key, rect, label in (
                ("retry", self.retry, "Restart" if self.paused else "Play again"),
                ("switch", self.switch, other_level),
            ):
                pg.draw.rect(screen, "#9f580e", rect.move(0, 4), border_radius=32)
                pg.draw.rect(screen, assets.CREAM, rect, border_radius=32)
                pg.draw.rect(screen, "#ffb305", rect.inflate(-8, -8), border_radius=28)
                pg.draw.rect(screen, "#ffdc56", rect.inflate(-22, -36).move(0, -10), border_radius=14)
                self._text(screen, label, 23, rect.center)
                if self.hover == key and self.progress:
                    pg.draw.rect(screen, "white", (rect.left, rect.bottom+7,
                                                   rect.width*self.progress, 5), border_radius=2)
