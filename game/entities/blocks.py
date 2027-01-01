"""Wooden beams in level coordinates."""

from dataclasses import dataclass

from game import settings


@dataclass(frozen=True)
class Wood:
    x: float
    y: float
    w: float
    h: float
    angle: float
    finish: str = "wood"

    density = settings.WOOD_DENSITY
    health = settings.WOOD_HEALTH
    friction = settings.WOOD_FRICTION
