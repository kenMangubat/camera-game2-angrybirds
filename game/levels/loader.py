"""Validate levels before creating physics bodies."""

from dataclasses import dataclass
import json
from math import isfinite
from pathlib import Path

from game.entities.blocks import MATERIALS, Block
from game.entities.clunkers import CLUNKERS, Clunker
from game.entities.critters import CRITTERS, Ember

DATA = Path(__file__).resolve().parent / "data"


def campaign_path(number: int) -> Path:
    return DATA / f"level_{number:02}.json"


def next_level(path: Path) -> Path | None:
    """Return the next campaign level, if it has been made."""
    prefix, _, number = path.stem.partition("_")
    if prefix != "level" or not number.isdigit():
        return None
    following = campaign_path(int(number) + 1)
    return following if following.is_file() else None


FIRST_LEVEL = campaign_path(1)
TOWER = DATA / "tower.json"
ABILITY_YARD = DATA / "ability_yard.json"


@dataclass(frozen=True)
class Level:
    id: int
    name: str
    critters: tuple[Ember, ...]
    blocks: tuple[Block, ...]
    clunkers: tuple[Clunker, ...]
    cast: str = "classic"  # Which character art the play scene uses.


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
        require(isinstance(name, str) and name in CRITTERS, f"critters[{i}]",
                f"one of {', '.join(CRITTERS)}")
    cast = data.get("cast", "classic")
    require(cast in ("classic", "flock"), "cast", "classic or flock")
    require(cast == "flock" or set(data["critters"]) == {"ember"}, "cast",
            "flock when a level uses critters other than ember")

    blocks = []
    for i, item in enumerate(data["blocks"]):
        field = f"blocks[{i}]"
        require(isinstance(item, dict), field, "an object")
        material = item.get("material")
        require(isinstance(material, str) and material in MATERIALS, f"{field}.material",
                f"one of {', '.join(MATERIALS)}")
        block = MATERIALS[material]
        numbers(item, field, ("x", "y", "w", "h", "angle"))
        finish = item.get("finish", block.finishes[0])
        require(finish in block.finishes,
                f"{field}.finish", "a supported surface")
        blocks.append(block(item["x"], item["y"], item["w"], item["h"], item["angle"], finish))

    clunkers = []
    for i, item in enumerate(data["clunkers"]):
        field = f"clunkers[{i}]"
        require(isinstance(item, dict), field, "an object")
        kind = item.get("type")
        require(isinstance(kind, str) and kind in CLUNKERS, f"{field}.type",
                f"one of {', '.join(CLUNKERS)}")
        numbers(item, field, ("x", "y", "radius"))
        clunkers.append(CLUNKERS[kind](item["x"], item["y"], item["radius"]))

    return Level(data["id"], data["name"], tuple(CRITTERS[name]() for name in data["critters"]),
                 tuple(blocks), tuple(clunkers), cast)
