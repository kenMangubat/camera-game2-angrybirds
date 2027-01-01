"""Validate the meadow tower and practice hut before creating physics bodies."""

from dataclasses import dataclass
import json
from math import isfinite
from pathlib import Path

from game.entities.blocks import Wood
from game.entities.clunkers import Clunker
from game.entities.critters import Ember

DATA = Path(__file__).resolve().parent / "data"
FIRST_LEVEL = DATA / "level_01.json"
TOWER = DATA / "tower.json"


@dataclass(frozen=True)
class Level:
    id: int
    name: str
    critters: tuple[Ember, ...]
    blocks: tuple[Wood, ...]
    clunkers: tuple[Clunker, ...]


def load_level(path: Path = FIRST_LEVEL) -> Level:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(f"{path}: {error}") from error

    def require(condition, field, expected):
        if not condition:
            raise ValueError(f"{path}: {field} must be {expected}")

    def numbers(item, prefix, fields):
        for key in fields:
            value = item.get(key)
            require(type(value) in (float, int) and isfinite(value),
                    f"{prefix}.{key}", "a finite number")
            if key in ("radius", "w", "h"):
                require(value > 0, f"{prefix}.{key}", "positive")

    require(isinstance(data, dict), "level", "an object")
    require(type(data.get("id")) is int and data["id"] > 0, "id", "a positive integer")
    require(isinstance(data.get("name"), str) and data["name"].strip(), "name", "nonempty")
    for key in ("critters", "blocks", "clunkers", "joints"):
        require(isinstance(data.get(key), list), key, "an array")
    require(data["critters"], "critters", "nonempty")
    require(data["clunkers"], "clunkers", "nonempty")
    require(not data["joints"], "joints[0].type", "omitted (joints are unsupported)")

    for i, name in enumerate(data["critters"]):
        require(name == "ember", f"critters[{i}]", "ember")

    blocks = []
    for i, item in enumerate(data["blocks"]):
        field = f"blocks[{i}]"
        require(isinstance(item, dict), field, "an object")
        require(item.get("material") == "wood", f"{field}.material", "wood")
        numbers(item, field, ("x", "y", "w", "h", "angle"))
        finish = item.get("finish", "wood")
        require(finish in ("wood", "stone", "ice", "left_cap", "right_cap"),
                f"{field}.finish", "a supported surface")
        blocks.append(Wood(item["x"], item["y"], item["w"], item["h"], item["angle"], finish))

    clunkers = []
    for i, item in enumerate(data["clunkers"]):
        field = f"clunkers[{i}]"
        require(isinstance(item, dict), field, "an object")
        require(item.get("type") == "normal", f"{field}.type", "normal")
        numbers(item, field, ("x", "y", "radius"))
        clunkers.append(Clunker(item["x"], item["y"], item["radius"]))

    return Level(data["id"], data["name"], tuple(Ember() for _ in data["critters"]),
                 tuple(blocks), tuple(clunkers))
