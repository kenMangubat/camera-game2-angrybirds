"""Playable view shared by all campaign and practice levels."""

from dataclasses import replace
from math import cos, pi, sin

import pygame as pg

from game import settings
from game.audio import Audio
from game.entities.blocks import Block, Glass, Metal
from game.entities.critters import Bird
from game.entities.slingshot import Phase
from game.levels.loader import TOWER, load_level, next_level
from game.levels.progress import Progress
from game.levels.session import Result, Session
from game.ui import assets
from game.ui.hud import HUD, MINT, WHITE, Status, _center, _text
from game.vision.pointer import PointerState


class PlayScene:
    def __init__(self, level_path=TOWER, progress=None, audio=None):
        self.progress = progress or Progress()
        self.audio = audio or Audio()
        self.session = None
        self.background = assets.landscape()
        self.fork = assets.slingshot()
        self.hud = HUD()
        self.retry = self.hud.retry
        atlas = assets.characters()
        self.bird_art = atlas[:3]
        self.pigs = atlas[3:]
        self.open(level_path)

    def open(self, path):
        self._record()
        self.level = load_level(path)
        self.key = path.stem
        self.next_path = next_level(path)
        self.session = None
        self.sprites = {}
        for block in self.level.blocks:
            for damaged in (False, True):
                self.sprites[block, damaged] = assets.beam(block, damaged)
        # Keep level one's red, yellow, black order independent of shot abilities.
        # Scale the body and its anchor together for different collision radii.
        self.birds = []
        for i, critter in enumerate(self.level.critters):
            index = Bird.for_shot(i)
            width, ox, oy = ((44, -3, -3), (46, -2, -2), (39, 0, -5))[index]
            scale = critter.radius / settings.EMBER_RADIUS
            sprite = assets.fit(self.bird_art[index], round(width * scale))
            self.birds.append((sprite, round(ox * scale), round(oy * scale)))
        for i, pig in enumerate(self.level.clunkers):
            size = round(pig.radius*2)
            self.sprites[pig, False] = pg.transform.smoothscale(
                self.pigs[i % len(self.pigs)], (size, size)
            )
        self.restart()

    def _record(self):
        """Save a win once, including one left before the results appear."""
        if self.session and self.session.result == Result.WON and not self.recorded:
            self.recorded = True
            self.new_best = self.progress.record(self.key, self.session.stars, self.session.score)

    @property
    def modal(self):
        return self.hud.paused or self.session.finished

    def restart(self):
        self._record()
        self.recorded = self.new_best = False
        self.points = []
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
        was_pulling = self.session.sling.phase == Phase.PULLING
        if not state.visible:
            self.session.sling.cancel_pull()
            if was_pulling and self.session.sling.phase == Phase.IDLE:
                self.audio.play("cancel")
        has_next = self.next_path is not None and self.session.result == Result.WON
        # Opening the hand can move the fingertip onto a button. Let the
        # airborne gesture take priority over dwell until the hand closes.
        using_palm = (state.palm_open and not self.modal
                      and self.session.sling.phase in (Phase.FLYING, Phase.SETTLING))
        hud_state = replace(state, visible=False) if using_palm else state
        action = self.hud.read(hud_state, self.session.finished, has_next)
        if action is not None:
            self.audio.play("click")
        if action in ("pause", "resume"):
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
        elif action in ("levels", "next"):
            self._record()
            return action
        if self.session.finished or self.hud.paused:
            return
        if self.hud.hover:
            state = replace(state, visible=False, curled=False, palm_open=False)

        world = self.session.world
        previous_phase = self.session.sling.phase
        previous_count = len(self.session.critters)
        previous_impacted = world.impacted
        previous_result = self.session.result
        self.session.update(state, seconds)
        if previous_phase != Phase.PULLING and self.session.sling.phase == Phase.PULLING:
            self.audio.play("grab")
        elif (previous_phase == Phase.PULLING and self.session.sling.phase == Phase.IDLE
              and previous_count == len(self.session.critters)):
            self.audio.play("cancel")
        if previous_count != len(self.session.critters):
            self.active_bird = len(self.level.critters) - previous_count
            self.trail.clear()
            self.audio.play("launch")
            self.audio.play(("bird_red", "bird_chuck", "bird_bomb")[world.bird])
        for ability in world.abilities:
            self.audio.play(ability)
        world.abilities.clear()
        if not previous_impacted and world.impacted and world.flyers and not world.breaks:
            self.audio.play("impact")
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
            self.points.append((step, pg.Vector2(pos), settings.BLOCK_POINTS
                                if isinstance(item, Block) else settings.PIG_POINTS))
            self.audio.play(
                "glass" if isinstance(item, Glass)
                else "metal" if isinstance(item, Metal)
                else "stone" if isinstance(item, Block) and item.finish in ("stone", "left_cap", "right_cap")
                else "wood" if isinstance(item, Block)
                else "pig"
            )
        world.breaks.clear()
        if previous_result == Result.PLAYING and self.session.result != previous_result:
            self.audio.play("win" if self.session.result == Result.WON else "lose")
        self.blasts += world.blasts
        world.blasts.clear()
        self.blasts = [b for b in self.blasts if world.steps - b[0] < settings.BURST_STEPS]
        self.bursts = [b for b in self.bursts if world.steps - b[0] < settings.BURST_STEPS]
        self.points = [p for p in self.points if world.steps - p[0] < settings.POINTS_STEPS]
        if self.session.finished:
            self._record()

    def _bird(self, screen, index, point, fuse_age=None, landing_age=None):
        bird, ox, oy = self.birds[index]
        # Anchor the body, leaving the crest and tail free of the collider.
        x, y = point
        if fuse_age is not None:
            bird = assets.armed_bomb(bird, fuse_age)
        if landing_age is None:
            rect = bird.get_rect(center=(round(x+ox), round(y+oy)))
        else:
            # Compress at impact, stretch on the rebound, then settle upright.
            # Keep the bottom on the collider even as the sprite changes height.
            t = landing_age / settings.LANDING_STEPS
            if t < 1:
                strength = settings.LANDING_SQUASH * self.session.world.landing_strength
                scale = 1 - strength * cos(3*pi*t) * (1-t)**2
                w, h = bird.get_size()
                bird = pg.transform.smoothscale(bird, (round(w/scale), round(h*scale)))
            radius = self.level.critters[index].radius
            bottom = min(settings.GROUND_Y, round(y) + radius)
            rect = bird.get_rect(midbottom=(round(x+ox), bottom))
            # A contact shadow marks the landing spot between the meadow banks.
            height = settings.GROUND_Y - bottom
            if height < radius:
                shadow = pg.Rect(0, 0, round(2*radius - height), round(.32*radius))
                shadow.center = (round(x), settings.GROUND_Y)
                pg.draw.ellipse(screen, (14, 14, 28, round(88*(1-height/radius))), shadow)
        if fuse_age is not None:
            tip = pg.Vector2(rect.left + rect.width * .46, rect.top)
            for angle in range(0, 360, 72):
                ray = pg.Vector2(1, 0).rotate(angle + fuse_age * 4)
                pg.draw.line(screen, assets.GOLD, tip + ray * 3, tip + ray * 8, 2)
            pg.draw.circle(screen, "#fffbd0", tip, 3)
        screen.blit(bird, rect)

    def _reserves(self, screen, start):
        """Fit up to four reserves beside the sling, including large Boulders."""
        waiting = self.birds[start:]
        queue_right = max(settings.SLING_ORIGIN[0]-34, sum(bird.get_width()+2 for bird, _, _ in waiting))
        for index, (bird, _, oy) in enumerate(waiting, start):
            y = settings.GROUND_Y - self.level.critters[index].radius + oy
            rect = bird.get_rect(right=queue_right, centery=y)
            screen.blit(bird, rect)
            queue_right = rect.left - 2

    def _sling(self, scenery, screen):
        sling = self.session.sling
        x, y = settings.SLING_ORIGIN
        left, right = (x-29, y), (x+27, y)
        loaded = bool(self.session.critters) and sling.phase in (
            Phase.IDLE, Phase.HOVERING, Phase.PULLING
        )
        first = len(self.level.critters) - len(self.session.critters)
        self._reserves(screen, first + int(loaded))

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
        for kind, start, end in world.links():
            if kind == "rope":
                pg.draw.line(scenery, "#3b2413", assets.hd(start), assets.hd(end), 9)
                pg.draw.line(scenery, "#d9b27a", assets.hd(start), assets.hd(end), 4)
        for item, pos, angle, health in world.poses():
            damaged = isinstance(item, Block) and health < item.health
            sprite = self.sprites[item, damaged]
            if abs(angle) > 0.5:
                sprite = pg.transform.rotozoom(sprite, -angle, 1)
            if isinstance(item, Block):
                scenery.blit(sprite, sprite.get_rect(center=assets.hd(pos)))
            else:
                screen.blit(sprite, sprite.get_rect(center=pos))
        for kind, start, _ in world.links():
            if kind == "pivot":
                pg.draw.circle(scenery, "#26323d", assets.hd(start), 13)
                pg.draw.circle(scenery, assets.GOLD, assets.hd(start), 8)
        self._sling(scenery, screen)
        for position, fuse_age in world.flyer_poses():
            self._bird(screen, self.active_bird, position, fuse_age, world.landing_age)
            if world.ability_ready:
                pg.draw.circle(screen, assets.MINT, position, world.critter.radius+9, 3)

        for start, center in self.blasts:
            fraction = (world.steps - start) / settings.BURST_STEPS
            if world.bird == Bird.BLACK:
                size = settings.NOVA_REACH * sin(pi * fraction ** .55)
                for scale, color in ((.78, "#e74618"), (.62, "#ffb312"), (.44, "#fff9c9")):
                    pg.draw.polygon(screen, color, [
                        center + pg.Vector2(size * scale * (1 if i % 2 else .5), 0).rotate(i * 15)
                        for i in range(24)
                    ])
            pg.draw.circle(screen, "#fff3b0", center, 20+(settings.NOVA_REACH-20)*fraction,
                           max(2, round(14*(1-fraction))))

        for start, center, color in self.bursts:
            fraction = (world.steps - start) / settings.BURST_STEPS
            for angle in range(0, 360, 30):
                ray = pg.Vector2(1, 0).rotate(angle)
                inner = center + ray * (12 + 46*fraction)
                pg.draw.line(screen, color, inner, inner + ray * (18*(1-fraction)), 3)

    def draw_hud(self, overlay):
        session = self.session
        won = session.result == Result.WON
        self.hud.draw(overlay, Status(
            self.level.name, session.score, session.targets_left, len(session.critters),
            session.finished, won, session.stars, self.progress.best(self.key), self.new_best,
            won and self.next_path is not None))
        if self.modal:
            return
        for start, center, value in self.points:
            rise = (session.world.steps - start) / settings.POINTS_STEPS
            label = _text(f"+{value}", 44 if value >= settings.PIG_POINTS else 28,
                          MINT if value >= settings.PIG_POINTS else WHITE)
            x, y = assets.hd(center - pg.Vector2(0, 24 + 40*rise))
            x = max(60, min(x, overlay.get_width()-60))
            _center(overlay, label, (x, max(210, y)))
