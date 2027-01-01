"""Wood, glass and metal blocks in level coordinates."""

from dataclasses import dataclass

from game import settings


@dataclass(frozen=True)
class Block:
    x: float
    y: float
    w: float
    h: float
    angle: float
    finish: str


class Wood(Block):
    finishes = ("wood", "stone", "ice", "left_cap", "right_cap")
    density = settings.WOOD_DENSITY
    health = settings.WOOD_HEALTH
    friction = settings.WOOD_FRICTION


class Glass(Block):
    finishes = ("ice",)
    density = settings.GLASS_DENSITY
    health = settings.GLASS_HEALTH
    friction = settings.GLASS_FRICTION


class Metal(Block):
    finishes = ("metal",)
    density = settings.METAL_DENSITY
    health = settings.METAL_HEALTH
    friction = settings.METAL_FRICTION


# The first finish of each material is its default.
MATERIALS = {"wood": Wood, "glass": Glass, "metal": Metal}
