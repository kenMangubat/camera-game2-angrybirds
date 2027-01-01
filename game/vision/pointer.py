"""Input shared by mouse and hand tracking."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class PointerState:
    x: float
    y: float
    visible: bool
    curled: bool
    timestamp_ms: int


class PointerSource(Protocol):
    def start(self) -> None: ...

    def read(self) -> PointerState:
        """Return the latest state in game coordinates without blocking."""
        ...

    def stop(self) -> None: ...
