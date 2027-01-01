"""Playable meadow view with the tower and the original practice hut."""

from dataclasses import replace
from math import pi

import pygame as pg

from game import settings
from game.entities.blocks import Wood
from game.entities.slingshot import Phase
from game.levels.loader import FIRST_LEVEL, TOWER, load_level
from game.levels.session import Result, Session
from game.ui import assets
from game.ui.hud import HUD
from game.vision.pointer import PointerState


class PlayScene:
    def __init__(self, level_path=TOWER):
        self.allow_click = True
        self.background = assets.landscape()
        self.fork = assets.slingshot()
        self.hud = HUD()
        self.retry = self.hud.retry
        atlas = assets.characters()
        self.birds = [assets.fit(sprite, width) for sprite, width in zip(atlas[:3], (44, 46, 39))]
        self.pigs = atlas[3:]
        self._load(level_path)

    def _load(self, path):
        self.level = load_level(path)
        self.other = FIRST_LEVEL if path == TOWER else TOWER
        self.sprites = {}
        for block in self.level.blocks:
            for damaged in (False, True):
                self.sprites[block, damaged] = assets.beam(block, damaged)
        for i, pig in enumerate(self.level.clunkers):
            size = round(pig.radius*2)
            self.sprites[pig, False] = pg.transform.smoothscale(
                self.pigs[i % len(self.pigs)], (size, size)
            )
        self.restart()

    def restart(self):
        self.session = Session(self.level)
        self.hud.paused = False
        self.bursts = []
        self.active_bird = 0
        self.trail = []

    def pause(self):
        """Stop play while the window is out of sight."""
        if not self.session.finished:
            self.session.sling.cancel_pull()
            self.hud.paused = True

    def change_input(self, *, allow_click: bool):
        """A new input source has its own clock and no shared gesture history."""
        self.session.sling.cancel_pull()
        self.hud.hover = None
        self.hud.was_pressed = False
        self.allow_click = allow_click

    def update(self, state: PointerState, seconds: float):
        if not state.visible:
            self.session.sling.cancel_pull()
        action = self.hud.read(state, self.session.finished, allow_click=self.allow_click)
        if action == "pause":
            self.hud.paused = not self.hud.paused
            return
        if action == "minimize":
            pg.display.iconify()
            return
        if action == "guide":
            self.hud.guide = not self.hud.guide
        elif action == "retry":
            self.restart()
            return
        elif action == "switch":
            self._load(self.other)
            return
        if self.session.finished or self.hud.paused:
            return
        if self.hud.hover:
            state = replace(state, visible=False, curled=False)

        world = self.session.world
        previous_count = len(self.session.critters)
        self.session.update(state, seconds)
        if previous_count != len(self.session.critters):
            self.active_bird = len(self.level.critters) - previous_count
            self.trail.clear()
        if self.session.sling.phase == Phase.FLYING and world.ember_position:
            pos = pg.Vector2(world.ember_position)
            if not self.trail or self.trail[-1].distance_to(pos) >= 24:
                self.trail.append(pos)
        for step, item, pos in world.breaks:
            color = assets.GOLD if isinstance(item, Wood) else assets.MINT
            self.bursts.append((step, pg.Vector2(pos), color))
        world.breaks.clear()
        self.bursts = [b for b in self.bursts if world.steps - b[0] < settings.BURST_STEPS]

    def _bird(self, screen, index, point):
        bird = self.birds[index % len(self.birds)]
        # Anchor the body, leaving the crest and tail free of the collider.
        x, y = point
        ox, oy = ((-3, -3), (-2, -2), (0, -5))[index % len(self.birds)]
        screen.blit(bird, bird.get_rect(center=(round(x+ox), round(y+oy))))

    def _sling(self, screen):
        sling = self.session.sling
        x, y = settings.SLING_ORIGIN
        left, right = (x-29, y), (x+27, y)
        loaded = bool(self.session.critters) and sling.phase in (
            Phase.IDLE, Phase.HOVERING, Phase.PULLING
        )
        first = len(self.level.critters) - len(self.session.critters)
        for i in range(len(self.session.critters) - int(loaded)):
            self._bird(screen, first+int(loaded)+i, (x-55-i*47, settings.GROUND_Y-18))

        screen.blit(self.fork, (x-40, y-24))
        if not loaded:
            pg.draw.lines(screen, "#481f11", False, [left, (x, y+9), right], 5)
            return
        pos = sling.shot.position
        if sling.phase == Phase.PULLING and sling.preview and self.hud.guide:
            for point in self.session.world.trajectory(sling.preview):
                pg.draw.circle(screen, "#6f96a7", point, 4)
                pg.draw.circle(screen, "white", point, 3)
        pg.draw.line(screen, "#411809", right, pos, 9)
        self._bird(screen, first, pos)
        pouch = pos + pg.Vector2(-15, 4)
        pg.draw.line(screen, "#4a1b0c", left, pouch, 9)
        pg.draw.line(screen, "#86432c", left, pouch, 3)
        if sling.phase == Phase.HOVERING:
            pg.draw.arc(screen, "#71400f", (x-29, y-29, 58, 58), 0, 2*pi, 5)
            pg.draw.arc(screen, assets.GOLD, (x-29, y-29, 58, 58),
                        pi/2, pi/2 + 2*pi*sling.hover_fraction, 5)

    def draw(self, screen, backdrop=None):
        screen.blit(self.background if backdrop is None else backdrop, (0, 0))
        world = self.session.world
        for point in self.trail:
            pg.draw.circle(screen, "white", point, 2)
        for item, pos, angle, health in world.poses():
            damaged = isinstance(item, Wood) and health < item.health
            sprite = self.sprites[item, damaged]
            if abs(angle) > 0.5:
                sprite = pg.transform.rotozoom(sprite, -angle, 1)
            screen.blit(sprite, sprite.get_rect(center=pos))
        self._sling(screen)
        if world.ember_position is not None:
            self._bird(screen, self.active_bird, world.ember_position)

        for start, center, color in self.bursts:
            fraction = (world.steps - start) / settings.BURST_STEPS
            for angle in range(0, 360, 30):
                ray = pg.Vector2(1, 0).rotate(angle)
                inner = center + ray * (12 + 46*fraction)
                pg.draw.line(screen, color, inner, inner + ray * (18*(1-fraction)), 3)
        other = "Practice hut" if self.other == FIRST_LEVEL else "Meadow Tower"
        self.hud.draw(screen, self.session.score, self.session.finished,
                      self.session.result == Result.WON, other)
