"""One fixed-step Pymunk world. Only this module owns physics objects."""

from math import degrees, radians

import pymunk

from game import settings
from game.entities.blocks import Block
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
        self.targets: dict[pymunk.Shape, Block | Clunker] = {}
        self.flyers: list[pymunk.Circle] = []  # Three after Trio splits.
        self.critter: Ember | None = None
        self.ability_ready = False
        self.abilities = []
        self.blasts = []
        self.impacted = False

        y = settings.GROUND_Y
        ground = pymunk.Segment(self.space.static_body, (0, y), (settings.WINDOW_SIZE[0], y), 0)
        ground.friction = settings.GROUND_FRICTION
        self.space.add(ground)
        for item in (*level.blocks, *level.clunkers):
            body = pymunk.Body()
            body.position = item.x, item.y
            if isinstance(item, Block):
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

        shapes = list(self.targets)  # Blocks come first, in level order.
        self.joints = []
        for joint in level.joints:
            a, b = (self.space.static_body if index is None else shapes[index].body
                    for index in (joint.a, joint.b))
            if joint.type == "pivot":
                link = pymunk.PivotJoint(a, b, joint.anchor_a, joint.anchor_b)
            else:
                length = (a.local_to_world(joint.anchor_a) - b.local_to_world(joint.anchor_b)).length
                link = pymunk.SlideJoint(a, b, joint.anchor_a, joint.anchor_b, 0, length)
            self.space.add(link)
            self.joints.append((joint.type, link))

    def steps_due(self, seconds: float) -> int:
        """Accumulate fractions of a step and discard excess time on slow frames."""
        self._fraction += min(seconds, settings.MAX_CATCH_UP) * settings.PHYSICS_HZ
        count = int(self._fraction + 1e-9)
        self._fraction -= count
        return count

    def launch(self, critter: Ember, shot: Shot) -> None:
        self.critter = critter
        self._add_flyer(tuple(shot.position), tuple(shot.velocity))
        self.impacted = False
        self.ability_ready = critter.has_ability

    def _add_flyer(self, position, velocity) -> None:
        critter = self.critter
        moment = pymunk.moment_for_circle(critter.mass, 0, critter.radius)
        body = pymunk.Body(critter.mass, moment)
        body.position = position
        body.velocity = velocity
        shape = pymunk.Circle(body, critter.radius)
        shape.friction = critter.friction
        # Split critters start in the same place and must not push each other.
        shape.filter = pymunk.ShapeFilter(group=1)
        self.space.add(body, shape)
        self.flyers.append(shape)

    def clear_flyers(self) -> None:
        for shape in self.flyers:
            self.space.remove(shape, shape.body)
        self.flyers.clear()
        self.ability_ready = False

    def use_ability(self) -> bool:
        """Apply the critter's ability between steps, at most once per launch."""
        if not self.ability_ready or self.impacted or not self.flyers:
            return False
        self.ability_ready = False
        body = self.flyers[0].body
        if self.critter.name == "dash":
            body.velocity *= settings.DASH_BOOST
        elif self.critter.name == "trio":
            for angle in (-settings.TRIO_SPREAD, settings.TRIO_SPREAD):
                self._add_flyer(body.position, body.velocity.rotated_degrees(angle))
        elif self.critter.name == "boulder":
            body.velocity = 0, settings.BOULDER_DROP_SPEED
        elif self.critter.name == "nova":
            self._shockwave(body.position)
        self.abilities.append(self.critter.name)
        return True

    def _shockwave(self, center) -> None:
        self.blasts.append((self.steps, tuple(center)))
        for shape in self.targets:
            distance = max(0.0, shape.point_query(center).distance)
            strength = 1 - distance / settings.NOVA_REACH
            if strength <= 0:
                continue
            body = shape.body
            push = (body.position - center).normalized() * settings.NOVA_PUSH * strength
            body.activate()
            body.velocity += push
            if self.steps >= settings.DAMAGE_DELAY_STEPS:
                self.damage.hurt(shape, settings.NOVA_DAMAGE * strength)

    def trajectory(self, shot: Shot, radius: float = Ember.radius):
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
            if point.y + radius > settings.GROUND_Y:
                break
            hits = self.space.segment_query(previous, point, radius, query)
            if any(hit.shape in self.targets for hit in hits):
                break
            yield tuple(point)
            previous = point

    def _impact(self, arbiter, space, data):
        if any(shape in self.flyers for shape in arbiter.shapes):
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
        for shape in list(self.flyers):
            if self._outside(shape):
                self.impacted = True
                self.space.remove(shape, shape.body)
                self.flyers.remove(shape)
        # Process removals in level order, never from a collision callback.
        for shape in list(self.targets):
            if shape in self.damage.pending or self._outside(shape):
                self.breaks.append((self.steps, self.targets[shape], tuple(shape.body.position)))
                self._release(shape.body)
                self.space.remove(shape, shape.body)
                del self.targets[shape]
                del self.damage.health[shape]
        self.damage.pending.clear()

    def _release(self, body) -> None:
        """Cut every joint on a broken block and wake what it was holding."""
        for entry in [entry for entry in self.joints if body in (entry[1].a, entry[1].b)]:
            self.joints.remove(entry)
            for other in (entry[1].a, entry[1].b):
                if other is not body and other.body_type == pymunk.Body.DYNAMIC:
                    other.activate()
            self.space.remove(entry[1])

    def links(self):
        """Yield each joint's type and its two ends in game coordinates."""
        for kind, link in self.joints:
            yield (kind, tuple(link.a.local_to_world(link.anchor_a)),
                   tuple(link.b.local_to_world(link.anchor_b)))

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
        return tuple(self.flyers[0].body.position) if self.flyers else None

    @property
    def flyer_positions(self):
        return [tuple(shape.body.position) for shape in self.flyers]

    def poses(self):
        for shape, item in self.targets.items():
            body = shape.body
            yield item, tuple(body.position), degrees(body.angle), self.damage.health[shape]
