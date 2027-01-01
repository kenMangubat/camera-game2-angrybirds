"""Exercise mouse input and rendering without opening a window."""

import os
import unittest
from unittest.mock import patch

import pygame

from game import app, settings
from game.vision.mouse_pointer import MousePointer
from game.vision.pointer import PointerState


class PointerTests(unittest.TestCase):
    def test_mouse_movement_and_left_button(self):
        positions = [(40, 70), (600, 300), (1200, 690)]
        buttons = [(False, False, True), (True, False, False), (False, False, False)]
        with (
            patch.object(pygame.mouse, "get_pos", side_effect=positions),
            patch.object(pygame.mouse, "get_pressed", side_effect=buttons),
            patch.object(pygame.time, "get_ticks", side_effect=[10, 27, 44]),
        ):
            pointer = MousePointer()
            self.assertEqual(pointer.read(), PointerState(40, 70, True, False, 10))
            self.assertEqual(pointer.read(), PointerState(600, 300, True, True, 27))
            self.assertEqual(pointer.read(), PointerState(1200, 690, True, False, 44))

    def test_invisible_pointer_leaves_screen_unchanged(self):
        screen = pygame.Surface(settings.WINDOW_SIZE)
        screen.fill(settings.BACKGROUND_COLOR)
        app.draw_pointer(screen, PointerState(50, 50, False, False, 0))
        self.assertEqual(screen.get_at((50, 50)), settings.BACKGROUND_COLOR)

    def test_loop_redraws_pointer_and_exits(self):
        start, end = (100, 120), (930, 490)
        frames = []

        def capture_frame():
            screen = pygame.display.get_surface()
            self.assertEqual(screen.get_size(), (1280, 720))
            self.assertFalse(pygame.mouse.get_visible())
            frames.append((screen.get_at(start)[:3], screen.get_at(end)[:3]))

        events = [[], [], [pygame.event.Event(pygame.QUIT)]]
        with (
            patch.dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy"),
            patch.object(pygame.event, "get", side_effect=events),
            patch.object(pygame.mouse, "get_pos", side_effect=[start, end]),
            patch.object(pygame.mouse, "get_pressed", side_effect=[(False,), (True,)]),
            patch.object(pygame.display, "flip", side_effect=capture_frame),
        ):
            app.run(MousePointer())

        self.assertFalse(pygame.display.get_init())
        self.assertEqual(frames, [
            (settings.POINTER_COLOR, settings.BACKGROUND_COLOR),
            (settings.BACKGROUND_COLOR, settings.CURLED_COLOR),
        ])
