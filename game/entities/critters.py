"""Three bird colors with level-specific collision sizes and masses."""

from enum import IntEnum

from game import settings


class Bird(IntEnum):
    """The same shot order drives the sprite, launch sound and power."""
    RED = 0
    YELLOW = 1
    BLACK = 2

    @classmethod
    def for_shot(cls, index: int):
        return cls(index % len(cls))


class Ember:
    """Level profiles affect physics only. The bird color determines its move."""
    name = "ember"
    radius = settings.EMBER_RADIUS
    mass = settings.EMBER_MASS
    friction = settings.EMBER_FRICTION


class Dash(Ember):
    name = "dash"
    radius = settings.DASH_RADIUS
    mass = settings.DASH_MASS


class Trio(Ember):
    name = "trio"
    radius = settings.TRIO_RADIUS
    mass = settings.TRIO_MASS


class Boulder(Ember):
    name = "boulder"
    radius = settings.BOULDER_RADIUS
    mass = settings.BOULDER_MASS


class Nova(Ember):
    name = "nova"
    radius = settings.NOVA_RADIUS
    mass = settings.NOVA_MASS


CRITTERS = {critter.name: critter for critter in (Ember, Dash, Trio, Boulder, Nova)}
