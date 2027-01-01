"""Fingerfling window and main loop."""

import pygame

from game import settings
from game.vision.pointer import PointerSource, PointerState


def draw_pointer(screen: pygame.Surface, state: PointerState) -> None:
    if not state.visible:
        return

    center = (round(state.x), round(state.y))
    color = settings.CURLED_COLOR if state.curled else settings.POINTER_COLOR
    pygame.draw.circle(screen, color, center, settings.POINTER_RADIUS)
    pygame.draw.circle(screen, color, center, settings.RING_RADIUS, settings.RING_WIDTH)


def _loop(screen: pygame.Surface, pointer: PointerSource) -> None:
    clock = pygame.time.Clock()
    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                return

        state = pointer.read()
        screen.fill(settings.BACKGROUND_COLOR)
        draw_pointer(screen, state)
        pygame.display.flip()
        clock.tick(settings.FPS)


def run(pointer: PointerSource) -> None:
    pygame.init()
    try:
        screen = pygame.display.set_mode(settings.WINDOW_SIZE)
        pygame.display.set_caption("Fingerfling")
        pointer.start()
        try:
            _loop(screen, pointer)
        finally:
            pointer.stop()
    finally:
        pygame.quit()
