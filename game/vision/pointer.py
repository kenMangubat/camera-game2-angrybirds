"""Hand input in game coordinates."""

from dataclasses import dataclass


@dataclass(frozen=True)
class PointerState:
    x: float
    y: float
    visible: bool
    curled: bool
    timestamp_ms: int
    palm_open: bool = False
