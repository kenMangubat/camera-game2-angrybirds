"""Pointer gestures for grabbing, aiming and launching one critter."""

from collections import deque
from dataclasses import dataclass
from enum import Enum, auto

from pygame.math import Vector2

from game import settings
from game.entities.critters import Ember
from game.vision.pointer import PointerState


class Phase(Enum):
    IDLE = auto()
    HOVERING = auto()
    PULLING = auto()
    FLYING = auto()
    SETTLING = auto()


@dataclass(frozen=True)
class Shot:
    position: Vector2
    velocity: Vector2


def aim(point: Vector2, radius: float = Ember.radius) -> Shot:
    origin = Vector2(settings.SLING_ORIGIN)
    pull = origin - point
    if pull.length() > settings.MAX_PULL:
        pull.scale_to_length(settings.MAX_PULL)
    # Keep the bottom of the critter above the ground even on vertical pulls.
    pull.y = max(pull.y, origin.y + radius - settings.GROUND_Y)
    return Shot(origin - pull, pull * (settings.MAX_LAUNCH_SPEED / settings.MAX_PULL))


class Slingshot:
    def __init__(self):
        self.phase = Phase.IDLE
        self.hover_start = 0
        self.hover_fraction = 0.0
        self.shot = aim(Vector2(settings.SLING_ORIGIN))
        self.preview: Shot | None = None
        self.history: deque[PointerState] = deque()
        self.settling_steps = 0
        self.radius = Ember.radius
        self.ability_armed = False

    def _reset(self):
        self.phase = Phase.IDLE
        self.hover_fraction = 0.0
        self.shot = aim(Vector2(settings.SLING_ORIGIN))
        self.preview = None
        self.history.clear()

    def cancel_pull(self) -> None:
        if self.phase in (Phase.HOVERING, Phase.PULLING):
            self._reset()

    def _previous_aim(self, timestamp_ms: int) -> Shot:
        # Keep the samples on either side of the lookback time. Interpolating
        # avoids adding a whole frame of extra lag at slower input rates.
        target = timestamp_ms - settings.AIM_LOOKBACK_MS
        while len(self.history) > 1 and self.history[1].timestamp_ms <= target:
            self.history.popleft()
        first = self.history[0]
        point = Vector2(first.x, first.y)
        if len(self.history) > 1 and target > first.timestamp_ms:
            second = self.history[1]
            fraction = (target - first.timestamp_ms) / (second.timestamp_ms - first.timestamp_ms)
            point = point.lerp((second.x, second.y), min(1, fraction))
        return aim(point, self.radius)

    def read_ability(self, state: PointerState) -> bool:
        """Detect a new curl in flight, never the curl that launched."""
        if self.phase != Phase.FLYING or not state.visible:
            self.ability_armed = False
            return False
        if state.curled and self.ability_armed:
            self.ability_armed = False
            return True
        self.ability_armed = not state.curled
        return False

    def read(self, state: PointerState) -> Shot | None:
        if self.phase in (Phase.FLYING, Phase.SETTLING):
            return None
        point = Vector2(state.x, state.y)
        if not state.visible:
            self.cancel_pull()
        elif self.phase == Phase.PULLING:
            if not state.curled and state.timestamp_ms > self.history[-1].timestamp_ms:
                self.history.append(state)
            corrected = self._previous_aim(state.timestamp_ms)
            self.shot = aim(point, self.radius)
            distance = corrected.position.distance_to(settings.SLING_ORIGIN)
            self.preview = corrected if distance >= settings.MIN_PULL else None
            if state.curled:
                if self.preview is None:
                    self._reset()
                else:
                    self.shot = corrected
                    self.phase = Phase.FLYING
                    self.ability_armed = False
                    return corrected
        elif state.curled or point.distance_to(settings.SLING_ORIGIN) > max(Ember.radius, self.radius):
            if self.phase == Phase.HOVERING:
                self._reset()
        else:
            if self.phase == Phase.IDLE:
                self.phase = Phase.HOVERING
                self.hover_start = state.timestamp_ms
            self.hover_fraction = (state.timestamp_ms - self.hover_start) / settings.HOVER_MS
            if self.hover_fraction >= 1:
                self.phase = Phase.PULLING
                self.history.append(state)
                self.shot = aim(point, self.radius)
        return None

    def after_step(self, impacted: bool, still: bool) -> None:
        if self.phase == Phase.FLYING and impacted:
            self.phase = Phase.SETTLING
            self.settling_steps = 0
        elif self.phase == Phase.SETTLING:
            self.settling_steps += 1
            if still or self.settling_steps >= settings.SETTLE_STEPS:
                self._reset()
