"""Playable view for the tower, practice hut and ability yard."""

from dataclasses import replace
from math import pi

import pygame as pg

from game import settings
from game.entities.blocks import Block, Glass, Metal
from game.entities.clunkers import Boss
from game.entities.slingshot import Phase
from game.levels.loader import ABILITY_YARD, FIRST_LEVEL, TOWER, load_level
from game.levels.session import Result, Session
from game.ui import assets, cast
from game.ui.hud import HUD
from game.vision.pointer import PointerState


# The pause and result menus step through these in order.
LEVELS = {TOWER: "Meadow Tower", FIRST_LEVEL: "Practice hut", ABILITY_YARD: "Ability Yard"}


class PlayScene:
    def __init__(self, level_path=TOWER):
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
        paths = list(LEVELS)
        self.other = paths[(paths.index(path) + 1) % len(paths)]
        self.sprites = {}
        for block in self.level.blocks:
            for damaged in (False, True):
                self.sprites[block, damaged] = assets.beam(block, damaged)
        self.comets = None
        if self.level.cast == "comets":
            self.comets = {c.name: cast.comet(c.name, c.radius) for c in self.level.critters}
            self.comets["spark"] = cast.comet("spark", settings.TRIO_RADIUS)
        for i, pig in enumerate(self.level.clunkers):
            if self.comets:
                self.sprites[pig, False] = cast.robot(pig.radius, isinstance(pig, Boss))
                continue
            size = round(pig.radius*2)
            self.sprites[pig, False] = pg.transform.smoothscale(
                self.pigs[i % len(self.pigs)], (size, size)
            )
        self.restart()

    def restart(self):
        self.session = Session(self.level)
        self.hud.paused = False
        self.bursts = []
        self.blasts = []
        self.active_bird = 0
        self.trail = []
        self.trail_ends = []

    def pause(self):
        """Stop play while the window is out of sight."""
        if not self.session.finished:
            self.session.sling.cancel_pull()
            self.hud.paused = True

    def change_input(self):
        """A new input source has its own clock and no shared gesture history."""
        self.session.sling.cancel_pull()
        self.hud.hover = None

    def update(self, state: PointerState, seconds: float):
        if not state.visible:
            self.session.sling.cancel_pull()
        action = self.hud.read(state, self.session.finished)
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
        # A win freezes the sling in FLYING, so check the result as well.
        flying = (self.session.sling.phase == Phase.FLYING
                  and self.session.result == Result.PLAYING)
        if not flying:
            self.trail.clear()
            self.trail_ends.clear()
        else:
            for i, point in enumerate(world.flyer_positions):
                pos = pg.Vector2(point)
                if i >= len(self.trail_ends) or self.trail_ends[i].distance_to(pos) >= 24:
                    self.trail.append(pos)
                    self.trail_ends[i:i+1] = [pos]
        for step, item, pos in world.breaks:
            color = ("#bff0ff" if isinstance(item, Glass) else "#c3d0db" if isinstance(item, Metal)
                     else assets.GOLD if isinstance(item, Block) else assets.MINT)
            self.bursts.append((step, pg.Vector2(pos), color))
        world.breaks.clear()
        self.blasts += world.blasts
        world.blasts.clear()
        self.blasts = [b for b in self.blasts if world.steps - b[0] < settings.BURST_STEPS]
        self.bursts = [b for b in self.bursts if world.steps - b[0] < settings.BURST_STEPS]

    def _bird(self, screen, index, point):
        if self.comets:
            name = self.level.critters[index].name
            if name == "trio" and len(self.session.world.flyers) > 1 and index == self.active_bird:
                name = "spark"
            sprite = self.comets[name]
            screen.blit(sprite, sprite.get_rect(center=(round(point[0]), round(point[1]))))
            return
        bird = self.birds[index % len(self.birds)]
        # Anchor the body, leaving the crest and tail free of the collider.
        x, y = point
        ox, oy = ((-3, -3), (-2, -2), (0, -5))[index % len(self.birds)]
        screen.blit(bird, bird.get_rect(center=(round(x+ox), round(y+oy))))

    def _sling(self, scenery, screen):
        sling = self.session.sling
        x, y = settings.SLING_ORIGIN
        left, right = (x-29, y), (x+27, y)
        loaded = bool(self.session.critters) and sling.phase in (
            Phase.IDLE, Phase.HOVERING, Phase.PULLING
        )
        first = len(self.level.critters) - len(self.session.critters)
        for i in range(len(self.session.critters) - int(loaded)):
            index = first + int(loaded) + i
            radius = self.level.critters[index].radius
            self._bird(screen, index, (x-55-i*47, settings.GROUND_Y-radius))

        scenery.blit(self.fork, assets.hd((x-40, y-24)))
        if not loaded:
            anchors = [assets.hd(point) for point in (left, (x, y+9), right)]
            pg.draw.lines(scenery, "#481f11", False, anchors, 8)
            return
        pos = sling.shot.position
        if sling.phase == Phase.PULLING and sling.preview and self.hud.guide:
            for point in self.session.world.trajectory(sling.preview, sling.radius):
                pg.draw.circle(scenery, "#6f96a7", assets.hd(point), 6)
                pg.draw.circle(scenery, "white", assets.hd(point), 4)
        pg.draw.line(scenery, "#411809", assets.hd(right), assets.hd(pos), 14)
        self._bird(screen, first, pos)
        pouch = pos + pg.Vector2(-15, 4)
        pg.draw.line(screen, "#4a1b0c", left, pouch, 9)
        pg.draw.line(screen, "#86432c", left, pouch, 3)
        if sling.phase == Phase.HOVERING:
            pg.draw.arc(screen, "#71400f", (x-29, y-29, 58, 58), 0, 2*pi, 5)
            pg.draw.arc(screen, assets.GOLD, (x-29, y-29, 58, 58),
                        pi/2, pi/2 + 2*pi*sling.hover_fraction, 5)

    def draw(self, scenery, screen, backdrop=None):
        """Keep the original character layer over the high-resolution scenery."""
        scenery.blit(self.background if backdrop is None else backdrop, (0, 0))
        screen.fill((0, 0, 0, 0))
        world = self.session.world
        for point in self.trail:
            pg.draw.circle(scenery, "white", assets.hd(point), 3)
        for item, pos, angle, health in world.poses():
            damaged = isinstance(item, Block) and health < item.health
            sprite = self.sprites[item, damaged]
            if abs(angle) > 0.5:
                sprite = pg.transform.rotozoom(sprite, -angle, 1)
            if isinstance(item, Block):
                scenery.blit(sprite, sprite.get_rect(center=assets.hd(pos)))
            else:
                screen.blit(sprite, sprite.get_rect(center=pos))
        self._sling(scenery, screen)
        for position in world.flyer_positions:
            self._bird(screen, self.active_bird, position)
            if world.ability_ready and not world.impacted:
                # A ring shows that curling again will use the ability.
                pg.draw.circle(screen, assets.MINT, position, world.critter.radius+9, 3)

        for start, center in self.blasts:
            fraction = (world.steps - start) / settings.BURST_STEPS
            pg.draw.circle(screen, "#fff3b0", center, 20+(settings.NOVA_REACH-20)*fraction,
                           max(2, round(14*(1-fraction))))

        for start, center, color in self.bursts:
            fraction = (world.steps - start) / settings.BURST_STEPS
            for angle in range(0, 360, 30):
                ray = pg.Vector2(1, 0).rotate(angle)
                inner = center + ray * (12 + 46*fraction)
                pg.draw.line(screen, color, inner, inner + ray * (18*(1-fraction)), 3)

    def draw_hud(self, overlay):
        self.hud.draw(overlay, self.session.score, self.session.finished,
                      self.session.result == Result.WON, LEVELS[self.other])
