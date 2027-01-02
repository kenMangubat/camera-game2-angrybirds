"""One fixed-step Pymunk world. Only this module owns physics objects."""

from math import degrees, radians

import pymunk

from game import settings
from game.entities.blocks import Block
from game.entities.clunkers import Clunker
from game.entities.critters import Bird, Ember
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
        self.flyers: list[pymunk.Circle] = []
        self.critter: Ember | None = None
        self._ability_available = False
        self._touching = False
        self.abilities = []
        self.blasts = []
        self.impacted = False
        self.bird = Bird.RED
        self._landed_at: int | None = None
        self.landing_strength = 0.0
        self.bomb_fuses: dict[pymunk.Circle, int] = {}
        self._burst_until = 0

        y = settings.GROUND_Y
        self.ground = pymunk.Segment(self.space.static_body, (0, y), (settings.WINDOW_SIZE[0], y), 0)
        self.ground.friction = settings.GROUND_FRICTION
        self.space.add(self.ground)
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

    def launch(self, critter: Ember, shot: Shot, bird: Bird = Bird.RED) -> None:
        self.critter = critter
        self.bird = bird
        self._add_flyer(tuple(shot.position), tuple(shot.velocity))
        self.impacted = False
        self._landed_at = None
        self.landing_strength = 0.0
        self._touching = False
        self._ability_available = bird in (Bird.YELLOW, Bird.BLACK)

    def _add_flyer(self, position, velocity) -> None:
        critter = self.critter
        moment = pymunk.moment_for_circle(critter.mass, 0, critter.radius)
        body = pymunk.Body(critter.mass, moment)
        body.position = position
        body.velocity = velocity
        shape = pymunk.Circle(body, critter.radius)
        shape.friction = critter.friction
        self.space.add(body, shape)
        self.flyers.append(shape)

    def clear_flyers(self) -> None:
        for shape in self.flyers:
            self.space.remove(shape, shape.body)
        self.flyers.clear()
        self._landed_at = None
        self.landing_strength = 0.0
        self.bomb_fuses.clear()
        self._burst_until = 0
        self._ability_available = False

    @property
    def ability_ready(self) -> bool:
        return (self._ability_available and not self._touching and bool(self.flyers)
                and not self.flyers[0].body.is_sleeping)

    @property
    def bomb_pending(self) -> bool:
        return bool(self.bomb_fuses) or self.steps < self._burst_until

    @property
    def landing_age(self) -> int | None:
        if self._landed_at is None or not self.flyers:
            return None
        return self.steps - self._landed_at

    @property
    def effects_pending(self) -> bool:
        age = self.landing_age
        return self.bomb_pending or (age is not None and age < settings.LANDING_STEPS)

    def use_ability(self) -> bool:
        """Apply the visible bird's power once, regardless of its level profile."""
        if not self.ability_ready:
            return False
        self._ability_available = False
        if self.bird == Bird.BLACK:
            self._detonate(self.flyers[0])
        elif self.bird == Bird.YELLOW:
            self.flyers[0].body.velocity *= settings.DASH_BOOST
            self.abilities.append("dash")
        return True

    def _detonate(self, shape) -> None:
        self._shockwave(shape.body.position)
        self.abilities.append("nova")
        self.bomb_fuses.pop(shape, None)
        self.space.remove(shape, shape.body)
        self.flyers.remove(shape)
        self.impacted = True
        self._burst_until = self.steps + settings.BURST_STEPS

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

    def _land(self, flyer, normal_impulse):
        body = flyer.body
        # A circular collider can roll on a flat floor indefinitely. Absorb
        # the roll on contact, leaving airborne motion and tower impacts alone.
        if body.velocity.x or body.angular_velocity:
            body.velocity = 0, body.velocity.y
            body.angular_velocity = 0
        if self._landed_at is not None:
            return

        self._ability_available = False
        self._landed_at = self.steps + 1  # post_solve runs before the step counter advances.
        rebound = min(settings.MAX_REBOUND_SPEED,
                      normal_impulse / body.mass * settings.LANDING_RESTITUTION)
        self.landing_strength = rebound / settings.MAX_REBOUND_SPEED
        if self.bird == Bird.BLACK:
            self.bomb_fuses[flyer] = self._landed_at
            body.velocity = 0, 0
        else:
            body.velocity = 0, -rebound

    def _impact(self, arbiter, space, data):
        flyer = next((s for s in arbiter.shapes if s in self.flyers), None)
        if flyer is not None:
            self.impacted = True
            self._touching = True
            if self.ground in arbiter.shapes:
                self._land(flyer, abs(arbiter.total_impulse.y))
        if self.steps >= settings.DAMAGE_DELAY_STEPS:
            self.damage.hit(arbiter.shapes, arbiter.total_impulse.length)

    @staticmethod
    def _outside(shape):
        box = shape.bb
        width, height = settings.WINDOW_SIZE
        return box.right < 0 or box.left > width or box.top < 0 or box.bottom > height

    def step(self) -> None:
        self._touching = False
        self.space.step(settings.STEP)
        self.steps += 1
        for shape in list(self.flyers):
            start = self.bomb_fuses.get(shape)
            if start is not None and self.steps - start >= settings.BOMB_FUSE_STEPS:
                self._detonate(shape)
            elif self._outside(shape):
                self.impacted = True
                self._ability_available = False
                self.bomb_fuses.pop(shape, None)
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

    def flyer_poses(self):
        """Yield the drawing position and elapsed fuse time for the active shot."""
        for shape in self.flyers:
            start = self.bomb_fuses.get(shape)
            yield tuple(shape.body.position), None if start is None else self.steps - start

    def poses(self):
        for shape, item in self.targets.items():
            body = shape.body
            yield item, tuple(body.position), degrees(body.angle), self.damage.health[shape]
