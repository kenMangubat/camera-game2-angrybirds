"""Exercise mouse input and rendering without opening a window."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import ANY, Mock, call, patch

import pygame
from pygame._sdl2 import Window

from game import app, settings
from game.entities.slingshot import Phase
from game.levels.loader import FIRST_LEVEL
from game.levels.session import Result
from game.ui.scenes import PlayScene
from game.vision.hand_tracker import HandTracker, CameraStatus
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

    def test_letterbox_bars_do_not_send_clicks_or_invalid_coordinates(self):
        with (
            patch.object(pygame.mouse, "get_pos", return_value=(-12, 800)),
            patch.object(pygame.mouse, "get_pressed", return_value=(True, False, False)),
        ):
            state = MousePointer().read()
        self.assertFalse(state.visible)
        self.assertFalse(state.curled)
        self.assertEqual((state.x, state.y), (0, 719))

    def test_invisible_pointer_leaves_screen_unchanged(self):
        screen = pygame.Surface(settings.WINDOW_SIZE)
        screen.fill(settings.BACKGROUND_COLOR)
        app.draw_pointer(screen, PointerState(50, 50, False, False, 0))
        self.assertEqual(screen.get_at((50, 50)), settings.BACKGROUND_COLOR)


class WindowTests(unittest.TestCase):
    def setUp(self):
        local = self.enterContext(TemporaryDirectory())
        self.log = Path(local) / "Fingerfling" / "game.log"
        self.enterContext(
            patch.dict(
                os.environ,
                LOCALAPPDATA=local,
                SDL_VIDEODRIVER="dummy",
                SDL_AUDIODRIVER="dummy",
            )
        )
        # Never open a native dialog or change the test runner's DPI awareness.
        self.windows = self.enterContext(patch.object(app.ctypes, "windll", create=True))
        self.enterContext(patch.object(app.sys, "platform", "win32"))

    def test_camera_error_can_switch_to_mouse_in_place(self):
        tracker = HandTracker()
        tracker._publish(CameraStatus(error="Camera unavailable"))
        events = [[], [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_m)],
                  [pygame.event.Event(pygame.QUIT)]]
        with (
            patch.object(tracker, "start"),
            patch.object(pygame.event, "get", side_effect=events),
            patch.object(MousePointer, "read", return_value=PointerState(0, 0, True, False, 0)) as read,
        ):
            self.assertEqual(app.run(tracker), 0)
        read.assert_called_once()
        self.assertIn("Camera unavailable", self.log.read_text(encoding="utf-8"))

    def test_hand_uses_dwell_instead_of_curl_to_press_pause(self):
        pygame.font.init()
        self.addCleanup(pygame.font.quit)
        scene = PlayScene()
        scene.allow_click = False
        for ms in (0, 500, 999):
            scene.update(PointerState(*settings.PAUSE_CENTER, True, True, ms), 1/60)
            self.assertFalse(scene.hud.paused)
        scene.update(PointerState(*settings.PAUSE_CENTER, True, True, 1000), 1/60)
        self.assertTrue(scene.hud.paused)

    def test_switching_input_drops_old_pull_and_dwell_history(self):
        pygame.font.init()
        self.addCleanup(pygame.font.quit)
        scene = PlayScene(FIRST_LEVEL)
        for mouse in (False, True):
            scene.change_input(allow_click=False)
            for ms, x in [(50000, 220), (50500, 220), (50800, 90)]:
                scene.update(PointerState(x, 520, True, False, ms), 1/60)
            self.assertEqual(scene.session.sling.phase, Phase.PULLING)
            scene.change_input(allow_click=mouse)
            scene.update(PointerState(90, 560, True, True, 10), 1/60)
            self.assertEqual(scene.session.sling.phase, Phase.IDLE)
            self.assertEqual(len(scene.session.critters), 3)
            scene.update(PointerState(*settings.PAUSE_CENTER, True, False, 800), 1/60)
            scene.change_input(allow_click=mouse)
            scene.update(PointerState(*settings.PAUSE_CENTER, True, False, 1850), 1/60)
            self.assertFalse(scene.hud.paused)

    def test_play_win_and_hover_to_retry(self):
        pygame.font.init()
        self.addCleanup(pygame.font.quit)
        scene = PlayScene(FIRST_LEVEL)
        screen = pygame.Surface(settings.WINDOW_SIZE)
        for i in range(180):
            point = (220, 520) if i <= 30 else (90, 560)
            state = PointerState(*point, True, i == 48, round(i*1000/60))
            scene.update(state, 1/60)
            if i in (10, 45, 70, 102, 179):
                scene.draw(screen)
        self.assertEqual(scene.session.result, Result.WON)
        self.assertTrue(scene.session.finished)
        for ms in (3000, 3999, 4000):
            self.assertEqual(scene.session.result, Result.WON)
            scene.update(PointerState(*scene.retry.center, True, False, ms), 1/60)
        self.assertEqual(scene.session.result, Result.PLAYING)
        self.assertEqual(len(scene.session.critters), 3)
        self.assertEqual(len(scene.session.world.targets), 4)

    def test_tower_hud_pauses_toggles_and_switches_levels(self):
        pygame.font.init()
        self.addCleanup(pygame.font.quit)
        scene = PlayScene()
        screen = pygame.Surface(settings.WINDOW_SIZE)

        def press(point):
            scene.update(PointerState(*point, True, True, 0), 1/60)
            scene.update(PointerState(*point, True, False, 10), 1/60)
            scene.draw(screen)

        self.assertEqual(len(scene.level.clunkers), 3)
        press(settings.GUIDE_CENTER)
        self.assertFalse(scene.hud.guide)
        press(settings.PAUSE_CENTER)
        self.assertTrue(scene.hud.paused)
        steps = scene.session.world.steps
        scene.update(PointerState(220, 520, True, False, 100), 0.1)
        self.assertEqual(scene.session.world.steps, steps)
        press(settings.PAUSE_CENTER)
        self.assertFalse(scene.hud.paused)
        press(settings.PAUSE_CENTER)
        press(scene.hud.switch.center)
        self.assertEqual(len(scene.level.clunkers), 1)
        self.assertFalse(scene.hud.paused)
        press(settings.PAUSE_CENTER)
        press(scene.hud.switch.center)
        self.assertEqual(len(scene.level.clunkers), 3)

    def test_tower_win_and_restart_clear_score(self):
        pygame.font.init()
        self.addCleanup(pygame.font.quit)
        scene = PlayScene()
        screen = pygame.Surface(settings.WINDOW_SIZE)
        for i in range(240):
            point = (220, 520) if i <= 30 else (90, 573)
            scene.update(PointerState(*point, True, i == 48, round(i*1000/60)), 1/60)
            if i in (0, 45, 115, 239):
                scene.draw(screen)
        self.assertEqual(scene.session.result, Result.WON)
        self.assertTrue(scene.session.finished)
        broken = len(scene.level.blocks) - len(scene.session.world.targets)
        self.assertEqual(scene.session.score, 3*500 + 2*1000 + broken*50)
        scene.restart()
        self.assertEqual(scene.session.score, 0)
        self.assertEqual(len(scene.session.critters), 3)
        self.assertFalse(scene.trail)

    def test_loop_redraws_pointer_and_exits(self):
        start, end = (100, 120), (930, 490)
        frames = []

        def capture_frame():
            screen = pygame.display.get_surface()
            self.assertEqual(screen.get_size(), (1280, 720))
            self.assertFalse(pygame.mouse.get_visible())
            frames.append((screen.get_at(start)[:3], screen.get_at(end)[:3]))
            if len(frames) == 1:
                # The dummy driver cannot toggle full screen through pygame.
                Window.from_display_module().set_windowed()
                Window.from_display_module().size = (1920, 1080)
            else:
                self.assertEqual(pygame.display.get_window_size(), (1920, 1080))

        events = [[], [], [pygame.event.Event(pygame.QUIT)]]
        with (
            patch.object(pygame.event, "get", side_effect=events),
            patch.object(pygame.mouse, "get_pos", side_effect=[start, end]),
            patch.object(pygame.mouse, "get_pressed", side_effect=[(False,), (True,)]),
            patch.object(pygame.display, "flip", side_effect=capture_frame),
            patch.object(settings, "FPS_SAMPLE_MS", 1),
        ):
            self.assertEqual(app.run(MousePointer()), 0)

        self.assertFalse(pygame.display.get_init())
        self.assertEqual(frames[0][0], settings.POINTER_COLOR)
        self.assertEqual(frames[1][1], settings.CURLED_COLOR)
        self.assertNotEqual(frames[1][0], settings.POINTER_COLOR)
        self.assertNotEqual(frames[0][1], settings.CURLED_COLOR)
        log = self.log.read_text(encoding="utf-8")
        for field in (settings.APP_VERSION, "screens=", "camera=off", "average FPS"):
            self.assertIn(field, log)

    def test_minimize_button_works_by_hover_and_click(self):
        pygame.font.init()
        self.addCleanup(pygame.font.quit)
        scene = PlayScene()
        with patch.object(pygame.display, "iconify") as iconify:
            for ms in (0, 1000, 2500):
                scene.update(PointerState(*settings.MINIMIZE_CENTER, True, False, ms), 1/60)
            iconify.assert_called_once_with()
            scene.update(PointerState(640, 200, True, False, 2600), 1/60)
            scene.update(PointerState(*settings.MINIMIZE_CENTER, True, True, 2700), 1/60)
            self.assertEqual(iconify.call_count, 2)

    def test_window_keys_and_pause_when_minimized(self):
        def key(value):
            return pygame.event.Event(pygame.KEYDOWN, key=value)

        events = [
            [key(pygame.K_F11), key(pygame.K_F10), pygame.event.Event(pygame.WINDOWMINIMIZED)],
            [key(pygame.K_ESCAPE)],
        ]
        with (
            patch.object(pygame.event, "get", side_effect=events),
            patch.object(pygame.display, "toggle_fullscreen") as toggle,
            patch.object(pygame.display, "iconify") as iconify,
            patch.object(PlayScene, "pause") as pause,
        ):
            self.assertEqual(app.run(MousePointer()), 0)
        for action in (toggle, iconify, pause):
            action.assert_called_once_with()

    def test_windows_startup_order_and_escape(self):
        startup = Mock()
        startup.attach_mock(self.windows.shcore.SetProcessDpiAwareness, "dpi")
        startup.attach_mock(
            self.windows.shell32.SetCurrentProcessExplicitAppUserModelID, "app_id"
        )
        escape = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)
        with (
            patch.object(pygame, "init", wraps=pygame.init) as init,
            patch.object(pygame.display, "set_icon", wraps=pygame.display.set_icon) as icon,
            patch.object(pygame.display, "set_mode", wraps=pygame.display.set_mode) as mode,
            patch.object(pygame.event, "get", return_value=[escape]),
        ):
            startup.attach_mock(init, "init")
            startup.attach_mock(icon, "icon")
            startup.attach_mock(mode, "mode")
            self.assertEqual(app.run(MousePointer()), 0)
        self.assertEqual(startup.mock_calls, [
            call.dpi(2),
            call.app_id("Fingerfling.Game"),
            call.init(),
            call.icon(ANY),
            call.mode((1280, 720), pygame.SCALED | pygame.RESIZABLE | pygame.FULLSCREEN),
        ])

    def test_error_logged_and_shown_after_pointer_cleanup(self):
        pointer = Mock()
        pointer.read.side_effect = RuntimeError("Pointer failed")
        with patch.object(pygame.event, "get", return_value=[]):
            self.assertEqual(app.run(pointer), 1)
        pointer.stop.assert_called_once_with()
        self.assertFalse(pygame.get_init())
        self.assertIn("RuntimeError: Pointer failed", self.log.read_text(encoding="utf-8"))
        self.windows.user32.MessageBoxW.assert_called_once_with(
            None, "Pointer failed", "Fingerfling", 0x10
        )
