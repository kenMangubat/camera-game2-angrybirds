"""The normal scrap robot."""

from dataclasses import dataclass

from game import settings


@dataclass(frozen=True)
class Clunker:
    x: float
    y: float
    radius: float

    density = settings.CLUNKER_DENSITY
    health = settings.CLUNKER_HEALTH
    friction = settings.CLUNKER_FRICTION
