"""Turn a single mirrored hand's normalized landmarks into game input."""

from dataclasses import replace
from math import atan2, degrees, hypot, tau

from game import settings
from game.vision.pointer import PointerState


def finger_angle(hand, width: int, height: int) -> float | None:
    """Angle 5–6–8 in image pixels. Coincident landmarks have no direction."""
    return _angle(hand[5], hand[6], hand[8], width, height)


def _angle(base, joint, tip, width, height):
    if base is None or joint is None or tip is None:
        return None
    ax = (base.x - joint.x) * width
    ay = (base.y - joint.y) * height
    bx = (tip.x - joint.x) * width
    by = (tip.y - joint.y) * height
    if (ax == 0 and ay == 0) or (bx == 0 and by == 0):
        return None
    return degrees(atan2(abs(ax * by - ay * bx), ax * bx + ay * by))


def open_palm(hand, width: int, height: int) -> bool:
    """Check extension relative to the hand, independent of rotation or handedness."""
    def distance(a, b):
        return hypot((hand[a].x - hand[b].x) * width, (hand[a].y - hand[b].y) * height)

    if len(hand) < 21 or hand[0] is None:
        return False
    for base in (5, 9, 13, 17):
        angle = _angle(hand[base], hand[base+1], hand[base+3], width, height)
        if angle is None or angle < settings.STRAIGHT_DEGREES:
            return False
        if distance(0, base+3) <= distance(0, base+1):
            return False
    # A folded thumb can still be straight across the palm. Its tip must
    # extend away from the little finger, beyond the width of the knuckles.
    thumb = _angle(hand[2], hand[3], hand[4], width, height)
    return (thumb is not None and thumb >= settings.THUMB_STRAIGHT_DEGREES
            and distance(4, 17) > max(distance(3, 17), distance(5, 17)))


def camera_crop(width: int, height: int) -> tuple[int, int, int, int]:
    """Use the same central, aspect-correct region for the picture and pointing."""
    game_w, game_h = settings.WINDOW_SIZE
    scale = min(width / game_w, height / game_h) * settings.HAND_AREA
    w, h = max(1, round(game_w * scale)), max(1, round(game_h * scale))
    return (width - w) // 2, (height - h) // 2, w, h


def project(point, width: int, height: int) -> tuple[float, float]:
    """Leave off-screen joints unclamped so connecting lines clip naturally."""
    left, top, w, h = camera_crop(width, height)
    game_w, game_h = settings.WINDOW_SIZE
    return (point.x * width - left) * game_w / w, (point.y * height - top) * game_h / h


class OneEuro:
    """Adaptive low-pass filter for one axis in pixels, sampled at irregular times."""

    def __init__(self):
        self.last_ms = None
        self.speed = 0.0

    def update(self, value: float, ms: int) -> float:
        if self.last_ms is None:
            self.filtered = self.raw = value
            self.last_ms = ms
            return value
        dt = (ms - self.last_ms) / 1000
        if dt <= 0:
            return self.filtered

        def alpha(hz):
            weight = tau * hz * dt
            return weight / (1 + weight)

        velocity = (value - self.raw) / dt
        self.speed += alpha(settings.FILTER_DERIVATIVE_HZ) * (velocity - self.speed)
        cutoff = settings.FILTER_MIN_HZ + settings.FILTER_BETA * abs(self.speed)
        self.filtered += alpha(cutoff) * (value - self.filtered)
        self.last_ms, self.raw = ms, value
        return self.filtered


class Gestures:
    def __init__(self):
        self.last = PointerState(0, 0, False, False, 0)
        self.pending_since = None
        self.palm_since = None
        self.x = OneEuro()
        self.y = OneEuro()

    def _curl(self, angle: float | None, ms: int) -> bool:
        current = self.last.curled
        change = angle is not None and (
            (current and angle > settings.STRAIGHT_DEGREES)
            or (not current and angle < settings.CURL_DEGREES)
        )
        if not change:
            self.pending_since = None
        elif self.pending_since is None:
            self.pending_since = ms
        elif ms - self.pending_since >= settings.CURL_HOLD_MS:
            self.pending_since = None
            return not current
        return current

    def update(self, hand, width: int, height: int, ms: int) -> PointerState:
        if self.last.visible and ms - self.last.timestamp_ms >= settings.HAND_LOST_MS:
            self.last = PointerState(self.last.x, self.last.y, False, False, ms)
            self.x, self.y = OneEuro(), OneEuro()
            self.pending_since = None
            self.palm_since = None
        if not hand:
            self.pending_since = None
            self.palm_since = None
            # Retain the detection time so an occlusion can't finish a hover.
            if self.last.visible:
                return replace(self.last, palm_open=False)
            return PointerState(self.last.x, self.last.y, False, False, ms)

        curled = self._curl(finger_angle(hand, width, height), ms)
        if not open_palm(hand, width, height):
            self.palm_since = None
        elif self.palm_since is None:
            self.palm_since = ms
        palm = (not curled and self.palm_since is not None
                and ms - self.palm_since >= settings.PALM_HOLD_MS)
        if self.last.visible and not curled and self.pending_since is not None:
            # At low frame rates the 150 ms lookback can land between the
            # last straight tip and the first bent one. Keep that interval steady.
            x, y = self.last.x, self.last.y
        else:
            px, py = project(hand[8], width, height)
            x = self.x.update(max(0.0, min(px, settings.WINDOW_SIZE[0])), ms)
            y = self.y.update(max(0.0, min(py, settings.WINDOW_SIZE[1])), ms)
        self.last = PointerState(x, y, True, curled, ms, palm_open=palm)
        return self.last
