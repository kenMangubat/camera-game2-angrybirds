"""Use the left mouse button to simulate curling the index finger."""

import pygame

from game import settings
from game.vision.pointer import PointerState


class MousePointer:
    def start(self) -> None:
        self._previous_visibility = pygame.mouse.set_visible(False)

    def read(self) -> PointerState:
        # SCALED already converts window pixels to game coordinates. The bars
        # around the game can return positions outside the playable surface.
        x, y = pygame.mouse.get_pos()
        width, height = settings.WINDOW_SIZE
        visible = 0 <= x < width and 0 <= y < height
        return PointerState(
            x=float(max(0, min(x, width - 1))),
            y=float(max(0, min(y, height - 1))),
            visible=visible,
            curled=visible and pygame.mouse.get_pressed()[0],
            timestamp_ms=pygame.time.get_ticks(),
        )

    def stop(self) -> None:
        pygame.mouse.set_visible(self._previous_visibility)
