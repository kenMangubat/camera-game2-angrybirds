"""One attempt at a level, independent of rendering and input hardware."""

from collections import deque
from enum import Enum, auto

from game import settings
from game.entities.blocks import Block
from game.entities.slingshot import Phase, Shot, Slingshot
from game.levels.loader import Level
from game.physics.world import World
from game.vision.pointer import PointerState


class Result(Enum):
    PLAYING = auto()
    WON = auto()
    LOST = auto()


class Session:
    def __init__(self, level: Level):
        self.world = World(level)
        self.level = level
        self.critters = deque(level.critters)
        self.sling = Slingshot()
        self.pending: Shot | None = None
        self.ability = False
        self.result = Result.PLAYING
        self.victory_steps = 0

    @property
    def score(self) -> int:
        blocks = sum(isinstance(item, Block) for item in self.world.targets.values())
        pigs = len(self.world.targets) - blocks
        bonus = len(self.critters) * settings.RESERVE_POINTS if self.result == Result.WON else 0
        return ((len(self.level.blocks) - blocks) * settings.BLOCK_POINTS
                + (len(self.level.clunkers) - pigs) * settings.PIG_POINTS + bonus)

    @property
    def stars(self) -> int:
        return min(3, 1 + len(self.critters)) if self.result == Result.WON else 0

    @property
    def targets_left(self) -> int:
        return sum(not isinstance(item, Block) for item in self.world.targets.values())

    @property
    def finished(self) -> bool:
        return self.result == Result.LOST or self.victory_steps >= settings.VICTORY_STEPS

    def update(self, state: PointerState, seconds: float) -> None:
        if self.finished:
            return
        if self.result == Result.WON:
            # The result is final, but let the tower collapse before covering it.
            remaining = settings.VICTORY_STEPS - self.victory_steps
            for _ in range(min(remaining, self.world.steps_due(seconds))):
                self.world.step()
                self.victory_steps += 1
            return
        if self.pending is None:
            # Read the ability first, so a launching curl is never seen twice.
            if self.sling.read_ability(state):
                self.ability = True
            if self.critters:
                self.sling.radius = self.critters[0].radius
                self.pending = self.sling.read(state)
        for _ in range(self.world.steps_due(seconds)):
            if self.pending is not None:
                self.world.launch(self.critters.popleft(), self.pending)
                self.pending = None
                self.ability = False
            if self.ability:
                self.world.use_ability()
                self.ability = False
            self.world.step()
            if not self.world.has_clunkers:
                self.result = Result.WON
                break
            if self.sling.phase in (Phase.FLYING, Phase.SETTLING):
                self.sling.after_step(self.world.impacted, self.world.still)
                if self.sling.phase == Phase.IDLE:
                    self.world.clear_flyers()
                    if not self.critters:
                        self.result = Result.LOST
                        break
