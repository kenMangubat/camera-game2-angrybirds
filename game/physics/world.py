"""One fixed-step Pymunk world. Only this module owns physics objects."""

from math import degrees, radians

import pymunk

from game import settings
from game.entities.blocks import Wood
from game.entities.clunkers import Clunker
from game.entities.critters import Ember
from game.entities.slingshot import Shot
from game.levels.loader import Level
from game.physics.damage import Damage


class World:
    def __init__(self, level: Level):
        self.space = pymunk.Space()
        self.space.gravity = settings.GRAVITY
        self.space.sleep_time_threshold = settings.SLEEP_TIME
        self.space.on_collision(None, None, post_solve=self._impact)
        self.steps = 0
        self._fraction = 0.0
        self.damage = Damage()
        self.breaks = []
        self.targets: dict[pymunk.Shape, Wood | Clunker] = {}
        self.ember: pymunk.Circle | None = None
        self.impacted = False

        y = settings.GROUND_Y
        ground = pymunk.Segment(self.space.static_body, (0, y), (settings.WINDOW_SIZE[0], y), 0)
        ground.friction = settings.GROUND_FRICTION
        self.space.add(ground)
        for item in (*level.blocks, *level.clunkers):
            body = pymunk.Body()
            body.position = item.x, item.y
            if isinstance(item, Wood):
                body.angle = radians(item.angle)
                if item.finish in ("left_cap", "right_cap"):
                    x, y = item.w / 2, item.h / 2
                    peak = -x if item.finish == "left_cap" else x
                    shape = pymunk.Poly(body, [(-x, y), (x, y), (peak, -y)])
                else:
                    shape = pymunk.Poly.create_box(body, (item.w, item.h))
            else:
                shape = pymunk.Circle(body, item.radius)
            shape.density = item.density
            shape.friction = item.friction
            self.space.add(body, shape)
            self.targets[shape] = item
            self.damage.health[shape] = item.health

    def steps_due(self, seconds: float) -> int:
        """Accumulate fractions of a step and discard excess time on slow frames."""
        self._fraction += min(seconds, settings.MAX_CATCH_UP) * settings.PHYSICS_HZ
        count = int(self._fraction + 1e-9)
        self._fraction -= count
        return count

    def launch(self, critter: Ember, shot: Shot) -> None:
        moment = pymunk.moment_for_circle(critter.mass, 0, critter.radius)
        body = pymunk.Body(critter.mass, moment)
        body.position = tuple(shot.position)
        body.velocity = tuple(shot.velocity)
        self.ember = pymunk.Circle(body, critter.radius)
        self.ember.friction = critter.friction
        self.space.add(body, self.ember)
        self.impacted = False

    def clear_ember(self) -> None:
        if self.ember is not None:
            self.space.remove(self.ember, self.ember.body)
            self.ember = None

    def trajectory(self, shot: Shot):
        """Sample free flight to the first obstacle without changing the world."""
        query = pymunk.ShapeFilter()
        gravity = pymunk.Vec2d(*settings.GRAVITY)
        start = pymunk.Vec2d(*shot.position)
        velocity = pymunk.Vec2d(*shot.velocity)
        previous = start
        for n in range(settings.PREVIEW_INTERVAL, settings.PREVIEW_STEPS, settings.PREVIEW_INTERVAL):
            # Pymunk advances position before applying gravity at each step.
            t = n * settings.STEP
            point = start + velocity * t + gravity * (t * (t - settings.STEP) / 2)
            if point.y + Ember.radius > settings.GROUND_Y:
                break
            hits = self.space.segment_query(previous, point, Ember.radius, query)
            if any(hit.shape in self.targets for hit in hits):
                break
            yield tuple(point)
            previous = point

    def _impact(self, arbiter, space, data):
        if self.ember in arbiter.shapes:
            self.impacted = True
        if self.steps >= settings.DAMAGE_DELAY_STEPS:
            self.damage.hit(arbiter.shapes, arbiter.total_impulse.length)

    @staticmethod
    def _outside(shape):
        box = shape.bb
        width, height = settings.WINDOW_SIZE
        return box.right < 0 or box.left > width or box.top < 0 or box.bottom > height

    def step(self) -> None:
        self.space.step(settings.STEP)
        self.steps += 1
        if self.ember is not None and self._outside(self.ember):
            self.impacted = True
            self.clear_ember()
        # Process removals in level order, never from a collision callback.
        for shape in list(self.targets):
            if shape in self.damage.pending or self._outside(shape):
                self.breaks.append((self.steps, self.targets[shape], tuple(shape.body.position)))
                self.space.remove(shape, shape.body)
                del self.targets[shape]
                del self.damage.health[shape]
        self.damage.pending.clear()

    @property
    def still(self) -> bool:
        return all(
            body.velocity.length <= settings.STILL_SPEED
            and abs(body.angular_velocity) <= settings.STILL_SPIN
            for body in self.space.bodies
        )

    @property
    def has_clunkers(self) -> bool:
        return any(isinstance(item, Clunker) for item in self.targets.values())

    @property
    def ember_position(self):
        return tuple(self.ember.body.position) if self.ember is not None else None

    def poses(self):
        for shape, item in self.targets.items():
            body = shape.body
            yield item, tuple(body.position), degrees(body.angle), self.damage.health[shape]
