"""The five launchable comet critters. The physics world applies abilities."""

from game import settings


class Ember:
    name = "ember"
    radius = settings.EMBER_RADIUS
    mass = settings.EMBER_MASS
    friction = settings.EMBER_FRICTION
    has_ability = False


class Dash(Ember):
    """Bursts forward."""
    name = "dash"
    radius = settings.DASH_RADIUS
    mass = settings.DASH_MASS
    has_ability = True


class Trio(Ember):
    """Splits into three."""
    name = "trio"
    radius = settings.TRIO_RADIUS
    mass = settings.TRIO_MASS
    has_ability = True


class Boulder(Ember):
    """Drops straight down."""
    name = "boulder"
    radius = settings.BOULDER_RADIUS
    mass = settings.BOULDER_MASS
    has_ability = True


class Nova(Ember):
    """Releases a shockwave."""
    name = "nova"
    radius = settings.NOVA_RADIUS
    mass = settings.NOVA_MASS
    has_ability = True


CRITTERS = {critter.name: critter for critter in (Ember, Dash, Trio, Boulder, Nova)}
