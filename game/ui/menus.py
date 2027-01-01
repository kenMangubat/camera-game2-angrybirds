"""Main menu, help and level select. Every choice works by holding a finger."""

from functools import lru_cache
from math import sin

import pygame as pg

from game import settings
from game.levels.loader import ABILITY_YARD, TOWER, campaign_path
from game.ui import poster
from game.ui.assets import hd
from game.ui.hud import (GOLD, INK, MINT, PANEL, RIM, WHITE, _box, _center, _icon, _text,
                         draw_button, draw_control, star_row)
from game.ui.widgets import Dwell

HELP = (
    ("1", "Point with your index finger to move the dot."),
    ("2", "Hold the dot on the loaded bird for half a second."),
    ("3", "Pull back and aim, then curl your finger to launch."),
    ("4", "Green ring? Straighten and curl again for its ability."),
    ("5", "Hold the dot on any button for one second to press it."),
)


@lru_cache(maxsize=4)
def _title(message, size):
    """Light letters over a solid dark edge, readable over any camera picture."""
    face, edge = _text(message, size, GOLD), _text(message, size, INK)
    pad = size // 10
    image = pg.Surface((face.get_width()+2*pad, face.get_height()+3*pad), pg.SRCALPHA)
    for angle in range(0, 360, 20):
        offset = pg.Vector2(pad*.8, 0).rotate(angle)
        image.blit(edge, (pad+offset.x, pad+offset.y))
        image.blit(edge, (pad+offset.x, 1.8*pad+offset.y))
    image.blit(face, (pad, pad))
    return image


class _Screen:
    """Shared pointer handling for screens without a physics world."""
    modal = True
    artwork = None  # Replaces the camera picture when set.
    shade = (3, 10, 29, 120)

    def __init__(self):
        self.dwell = Dwell()

    def change_input(self):
        self.dwell.hover = None

    def controls(self):
        """Yield key, icon and center for each round control."""
        return ()

    def buttons(self):
        """Yield key and rectangle for each available button."""
        return ()

    def update(self, state, seconds):
        hover = None
        if state.visible:
            point = pg.Vector2(state.x, state.y)
            for key, _, center in self.controls():
                if point.distance_to(center) <= settings.CONTROL_RADIUS:
                    hover = key
            for key, rect in self.buttons():
                if rect.collidepoint(point):
                    hover = key
        action = self.dwell.select(hover, state.timestamp_ms)
        if action == "minimize":
            pg.display.iconify()
            return None
        return action

    def draw_hud(self, overlay):
        overlay.fill(self.shade)
        for key, icon, center in self.controls():
            draw_control(overlay, icon, center, self.dwell, key)


class Menu(_Screen):
    shade = (0, 0, 0, 0)

    def __init__(self):
        super().__init__()
        self.artwork = poster.scene()
        self.flyers = poster.flyers()
        self.seconds = 0.0
        self.play = pg.Rect(settings.RETRY_RECT).move(0, -settings.BUTTON_GAP)
        self.help = self.play.move(0, settings.BUTTON_GAP)
        self.quit = self.help.move(0, settings.BUTTON_GAP)

    def controls(self):
        yield "minimize", "minimize", settings.PAUSE_CENTER

    def buttons(self):
        yield "play", self.play
        yield "help", self.help
        yield "quit", self.quit

    def update(self, state, seconds):
        self.seconds += min(seconds, settings.MAX_CATCH_UP)
        return super().update(state, seconds)

    def draw_hud(self, overlay):
        super().draw_hud(overlay)
        for i, (sprite, (x, y)) in enumerate(self.flyers):
            _center(overlay, sprite, (x, y + round(12*sin(self.seconds*2.4 + i*1.9))))
        _center(overlay, _title("Fingerfling", 200), (960, 235))
        draw_button(overlay, self.play, "Play", "resume", True, self.dwell, "play")
        draw_button(overlay, self.help, "How to play", "help", False, self.dwell, "help")
        draw_button(overlay, self.quit, "Quit", "quit", False, self.dwell, "quit")


class Help(_Screen):
    def controls(self):
        yield "back", "back", settings.PAUSE_CENTER

    def draw_hud(self, overlay):
        super().draw_hud(overlay)
        _center(overlay, _title("How to play", 96), (960, 130))
        overlay.blit(_box((1240, 620), 48, PANEL, RIM, "#0a172c"), (340, 230))
        for i, (number, line) in enumerate(HELP):
            y = 300 + i*120
            pg.draw.circle(overlay, MINT, (430, y), 36)
            _center(overlay, _text(number, 40, INK), (430, y))
            label = _text(line, 38)
            overlay.blit(label, label.get_rect(midleft=(500, y)))


@lru_cache(maxsize=64)
def _card(number, state, stars, hovered):
    """A campaign level: open, locked behind the previous one, or not made yet."""
    ready = state == "open"
    face = _box(hd((150, 120)), 28, ("#386087" if hovered else "#294766") if ready else "#16263d",
                (MINT if hovered else "#507298") if ready else "#2a3f5a", "#0a1729")
    middle = face.get_width() // 2
    _center(face, _text(str(number), 72, WHITE if ready else "#5f7891"), (middle, 66))
    if ready:
        star_row(face, (middle, 140), 38, stars, 8)
    elif state == "locked":
        _center(face, _icon("lock", 40, "#5f7891"), (middle, 138))
    else:
        _center(face, _text("SOON", 28, "#5f7891"), (middle, 140))
    return face


class LevelSelect(_Screen):
    def __init__(self, progress):
        super().__init__()
        self.progress = progress
        self.cards = [pg.Rect(217 + (i % 5)*174, 150 + (i // 5)*140, 150, 120)
                      for i in range(settings.CAMPAIGN_LEVELS)]
        self.practice = [(TOWER, "Meadow Tower", pg.Rect(300, 484, 320, 64)),
                         (ABILITY_YARD, "Ability Yard", pg.Rect(660, 484, 320, 64))]

    def state(self, number):
        if not campaign_path(number).is_file():
            return "soon"
        return "open" if self.progress.unlocked(number) else "locked"

    def controls(self):
        yield "back", "back", settings.PAUSE_CENTER
        yield "minimize", "minimize", settings.GUIDE_CENTER

    def buttons(self):
        for number, rect in enumerate(self.cards, 1):
            if self.state(number) == "open":
                yield campaign_path(number), rect
        for path, _, rect in self.practice:
            yield path, rect

    def draw_hud(self, overlay):
        super().draw_hud(overlay)
        _center(overlay, _title("Choose a level", 84), (960, 120))
        for number, rect in enumerate(self.cards, 1):
            path = campaign_path(number)
            hovered = self.dwell.hover == path
            overlay.blit(_card(number, self.state(number), self.progress.stars(path.stem), hovered),
                         hd(rect.topleft))
            if hovered and self.dwell.progress:
                x, y = hd(rect.bottomleft)
                pg.draw.rect(overlay, MINT, (x, y+10, round(hd(rect.size)[0]*self.dwell.progress), 7),
                             border_radius=3)
        _center(overlay, _text("PRACTICE", 30, GOLD), (960, 690))
        for path, label, rect in self.practice:
            draw_button(overlay, rect, label, "levels", False, self.dwell, path)
            star_row(overlay, (hd(rect.center)[0], hd(rect.bottomleft)[1]+44), 34,
                     self.progress.stars(path.stem), 8)
