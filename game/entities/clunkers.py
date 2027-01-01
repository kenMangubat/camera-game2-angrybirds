"""The normal Clunker pig and the boss boar."""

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


class Boss(Clunker):
    density = settings.BOSS_DENSITY
    health = settings.BOSS_HEALTH


CLUNKERS = {"normal": Clunker, "boss": Boss}
