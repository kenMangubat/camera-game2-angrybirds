"""Exercise camera compositing without opening a webcam or recording any images."""

from types import SimpleNamespace
import unittest
from unittest.mock import patch

import pygame

from game import app, settings
from game.ui.assets import camera_background
from game.vision.gestures import camera_crop, Gestures
from game.vision.hand_tracker import CameraFrame, CameraStatus, HandTracker
from game.vision.pointer import PointerState


class BackgroundTests(unittest.TestCase):
    def test_aspect_ratio_and_pointer_match_displayed_pixels(self):
        for width, height, expected in [(640, 480, (96, 114, 448, 252)),
                                        (1280, 720, (192, 108, 896, 504))]:
            with self.subTest(size=(width, height)):
                self.assertEqual(camera_crop(width, height), expected)
                left, top, w, h = expected
                point = SimpleNamespace(x=(left + .25*w)/width, y=(top + .75*h)/height)
                state = Gestures().update([point]*21, width, height, 100)
                self.assertAlmostEqual(state.x, 320)
                self.assertAlmostEqual(state.y, 540)

    def test_frame_is_aligned_with_joints_and_floor(self):
        frame = CameraFrame(1, (16, 9), bytes([96, 64, 32])*144, ((320, 300),)*21)
        surface = camera_background(frame)
        self.assertEqual(surface.get_size(), settings.WINDOW_SIZE)
        self.assertEqual(surface.get_at((320, 300))[:3], (255, 255, 255))
        self.assertGreater(surface.get_at((700, settings.GROUND_Y)).r, 180)
        self.assertLess(surface.get_at((700, 690)).r, surface.get_at((700, 610)).r)

    def test_expiry_camera_switch_and_shutdown_clear_the_view(self):
        for action in ("next_camera", "request_stop"):
            tracker = HandTracker()
            frame = CameraFrame(100, (1, 1), bytes(3), ())
            tracker._publish(CameraStatus(0, (640, 480)), frame=frame)
            with patch("game.vision.hand_tracker._now_ms", return_value=299) as clock:
                self.assertIs(tracker.snapshot()[2], frame)
                clock.return_value = 300
                self.assertIsNone(tracker.snapshot()[2])
                tracker._publish(CameraStatus(), frame=CameraFrame(300, (1, 1), bytes(3), ()))
                getattr(tracker, action)()
                self.assertIsNone(tracker.snapshot()[2])

    def test_toggle_reuses_same_sample_and_preserves_hand_input(self):
        tracker = HandTracker()
        frame = CameraFrame(1, (16, 9), bytes(432), ())
        point = PointerState(400, 500, True, False, 1)
        toggle = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_b)
        events = [[], [], [toggle], [toggle], [pygame.event.Event(pygame.QUIT)]]
        screen = pygame.Surface(settings.WINDOW_SIZE)
        with (
            patch.object(pygame.event, "get", side_effect=events),
            patch.object(tracker, "snapshot", return_value=(point, CameraStatus(0, frame.size), frame)),
            patch.object(app, "PlayScene") as scene,
            patch.object(app, "_log"),
            patch.object(app.assets, "camera_background", wraps=camera_background) as compose,
            patch.object(pygame.display, "flip"),
        ):
            with app.ExitStack() as cleanup:
                app._loop(screen, tracker, cleanup)
        self.assertEqual(compose.call_count, 2)
        draws = [call.args[1] for call in scene.return_value.draw.call_args_list]
        self.assertIs(draws[0], draws[1])
        self.assertIsNone(draws[2])
        self.assertIsNotNone(draws[3])
        self.assertEqual([call.args[0] for call in scene.return_value.update.call_args_list], [point]*4)
