"""Use the left mouse button to simulate curling the index finger."""

import pygame

from game.vision.pointer import PointerState


class MousePointer:
    def start(self) -> None:
        self._previous_visibility = pygame.mouse.set_visible(False)

    def read(self) -> PointerState:
        x, y = pygame.mouse.get_pos()
        return PointerState(
            x=float(x),
            y=float(y),
            visible=True,
            curled=pygame.mouse.get_pressed()[0],
            timestamp_ms=pygame.time.get_ticks(),
        )

    def stop(self) -> None:
        pygame.mouse.set_visible(self._previous_visibility)
