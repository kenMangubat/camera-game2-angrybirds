"""Exercise hand input and rendering without opening a window."""

import ctypes
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import ANY, Mock, call, patch

import pygame
from pygame._sdl2 import Renderer, Window

from game import app, settings
from game.entities.slingshot import Phase, aim
from game.levels.loader import FIRST_LEVEL
from game.levels.session import Result
from game.ui.assets import hd
from game.ui.hud import camera_notice
from game.ui.scenes import PlayScene
from game.vision.hand_tracker import HandTracker, CameraStatus
from game.vision.pointer import PointerState


class FakeTracker(HandTracker):
    """Replay pointer states without opening a camera."""

    def __init__(self, *states):
        super().__init__()
        self.states = iter(states)

    def start(self):
        pass

    def snapshot(self):
        state = next(self.states, PointerState(0, 0, False, False, 0))
        return state, CameraStatus(0, (1920, 1080)), None


class PointerTests(unittest.TestCase):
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

    def test_camera_error_offers_no_mouse_mode(self):
        tracker = HandTracker()
        tracker._publish(CameraStatus(error="Camera unavailable"))
        events = [[], [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_m)],
                  [pygame.event.Event(pygame.QUIT)]]
        with (
            patch.object(tracker, "start"),
            patch.object(pygame.event, "get", side_effect=events),
            patch.object(tracker, "snapshot", wraps=tracker.snapshot) as snapshot,
        ):
            self.assertEqual(app.run(tracker), 0)
        self.assertEqual(snapshot.call_count, 2)  # M no longer replaces the tracker.
        self.assertIn("Camera unavailable", self.log.read_text(encoding="utf-8"))

    def test_hand_uses_dwell_instead_of_curl_to_press_pause(self):
        pygame.font.init()
        self.addCleanup(pygame.font.quit)
        scene = PlayScene()
        for ms in (0, 500, 999):
            scene.update(PointerState(*settings.PAUSE_CENTER, True, True, ms), 1/60)
            self.assertFalse(scene.hud.paused)
        scene.update(PointerState(*settings.PAUSE_CENTER, True, True, 1000), 1/60)
        self.assertTrue(scene.hud.paused)

    def test_landing_compresses_rebounds_and_settles_before_reload(self):
        pygame.font.init()
        self.addCleanup(pygame.font.quit)
        scene = PlayScene(FIRST_LEVEL, audio=Mock())
        session = scene.session
        session.sling.phase = Phase.FLYING
        session.pending = aim(pygame.Vector2(180, 520))
        state = PointerState(0, 0, False, False, 0)
        screen = pygame.Surface(settings.WINDOW_SIZE, pygame.SRCALPHA)
        scenery = pygame.Surface(settings.RENDER_SIZE)
        world = session.world
        for _ in range(settings.PHYSICS_HZ):
            scene.update(state, settings.STEP)
            if world.landing_age is not None:
                break
        self.assertEqual(world.landing_age, 0)
        area = pygame.Rect(0, 0, 80, 80)
        area.midbottom = (round(world.ember_position[0]), settings.GROUND_Y)
        frames = []
        for age in range(settings.LANDING_STEPS):
            self.assertEqual(session.sling.phase, Phase.SETTLING)
            if age in (0, settings.LANDING_STEPS // 3, settings.LANDING_STEPS - 1):
                scene.draw(scenery, screen)
                frames.append(screen.subsurface(area).get_bounding_rect(128))
            scene.update(state, settings.STEP)
        impact, rebound, rest = frames
        self.assertGreater(impact.width, rest.width)
        self.assertLess(impact.height, rest.height)
        self.assertEqual(impact.bottom, rest.bottom)
        self.assertLess(rebound.bottom, rest.bottom)
        self.assertEqual(impact.centerx, rest.centerx)
        self.assertEqual(rest.size, scene.birds[0][0].get_size())
        self.assertEqual(session.sling.phase, Phase.IDLE)
        self.assertIsNone(world.landing_age)

    def test_bomb_animates_only_during_play_and_resets_on_restart(self):
        pygame.font.init()
        self.addCleanup(pygame.font.quit)
        scene = PlayScene(FIRST_LEVEL, audio=Mock())
        scene.session.critters.popleft()
        scene.session.critters.popleft()
        scene.session.sling.phase = Phase.FLYING
        scene.session.pending = aim(pygame.Vector2(180, 520))
        state = PointerState(0, 0, False, False, 0)
        world = scene.session.world
        screen = pygame.Surface(settings.WINDOW_SIZE, pygame.SRCALPHA)
        scenery = pygame.Surface(settings.RENDER_SIZE)
        original = pygame.image.tobytes(scene.birds[2][0], "RGBA")

        def frame():
            scene.draw(scenery, screen)
            rect = pygame.Rect(0, 0, 40, 40)
            rect.center = world.ember_position
            return screen.subsurface(rect).copy()

        for _ in range(settings.PHYSICS_HZ):
            scene.update(state, settings.STEP)
            if world.bomb_pending:
                break
        self.assertTrue(world.bomb_pending)
        first = frame()
        scene.pause()
        for _ in range(200):
            scene.update(state, 1/60)
        self.assertEqual(next(world.flyer_poses())[1], 0)
        scene.hud.paused = False
        for _ in range(settings.BOMB_SCOWL_STEPS):
            scene.update(state, settings.STEP)
        angry = frame()
        self.assertNotEqual(pygame.image.tobytes(first, "RGBA"), pygame.image.tobytes(angry, "RGBA"))
        for _ in range(settings.BOMB_FUSE_STEPS - settings.BOMB_SCOWL_STEPS - 1):
            scene.update(state, settings.STEP)
        red = frame()
        self.assertGreater(red.get_at((12, 20)).r, angry.get_at((12, 20)).r + 150)
        self.assertEqual(original, pygame.image.tobytes(scene.birds[2][0], "RGBA"))
        scene.restart()
        scene.update(state, settings.STEP)
        self.assertFalse(scene.session.world.bomb_pending)
        self.assertFalse(scene.blasts)
        self.assertEqual(len(scene.session.critters), 3)

    def test_switching_input_drops_old_pull_and_dwell_history(self):
        pygame.font.init()
        self.addCleanup(pygame.font.quit)
        scene = PlayScene(FIRST_LEVEL)
        for _ in range(2):
            scene.change_input()
            for ms, x in [(50000, 220), (50500, 220), (50800, 90)]:
                scene.update(PointerState(x, 520, True, False, ms), 1/60)
            self.assertEqual(scene.session.sling.phase, Phase.PULLING)
            scene.change_input()
            scene.update(PointerState(90, 560, True, True, 10), 1/60)
            self.assertEqual(scene.session.sling.phase, Phase.IDLE)
            self.assertEqual(len(scene.session.critters), 3)
            scene.update(PointerState(*settings.PAUSE_CENTER, True, False, 800), 1/60)
            scene.change_input()
            scene.update(PointerState(*settings.PAUSE_CENTER, True, False, 1850), 1/60)
            self.assertFalse(scene.hud.paused)

    def test_play_win_and_hover_to_retry(self):
        pygame.font.init()
        self.addCleanup(pygame.font.quit)
        scene = PlayScene(FIRST_LEVEL)
        scenery = pygame.Surface(settings.RENDER_SIZE)
        screen = pygame.Surface(settings.WINDOW_SIZE, pygame.SRCALPHA)
        for i in range(180):
            point = (220, 520) if i <= 30 else (90, 560)
            state = PointerState(*point, True, i == 48, round(i*1000/60))
            scene.update(state, 1/60)
            if i in (10, 45, 70, 102, 179):
                scene.draw(scenery, screen)
        self.assertEqual(scene.session.result, Result.WON)
        self.assertTrue(scene.session.finished)
        for ms in (3000, 3999, 4000):
            self.assertEqual(scene.session.result, Result.WON)
            scene.update(PointerState(*scene.retry.center, True, False, ms), 1/60)
        self.assertEqual(scene.session.result, Result.PLAYING)
        self.assertEqual(len(scene.session.critters), 3)
        self.assertEqual(len(scene.session.world.targets), 4)

    def test_hd_result_overlay_tracks_logical_buttons_and_clears_on_replay(self):
        pygame.font.init()
        self.addCleanup(pygame.font.quit)
        scene = PlayScene()
        overlay = pygame.Surface(settings.RENDER_SIZE, pygame.SRCALPHA)
        scene.session.result = Result.LOST
        scene.draw_hud(overlay)
        self.assertEqual(overlay.get_at((0, 0)).a, 157)
        for action, point in (("retry", scene.retry.center), ("levels", scene.hud.levels.center),
                              ("minimize", settings.PAUSE_CENTER)):
            self.assertEqual(overlay.get_at(hd(point)).a, 255)
            self.assertEqual(scene.hud._hit(PointerState(*point, True, False, 0), True), action)
        for ms in (0, 1000):
            scene.update(PointerState(*scene.retry.center, True, False, ms), 0)
        scene.draw_hud(overlay)
        self.assertEqual(overlay.get_at(hd(scene.retry.center)).a, 0)
        self.assertEqual(overlay.get_at(hd(settings.GUIDE_CENTER)).a, 255)

    def test_camera_prompt_fits_below_result_and_hides_when_tracking(self):
        pygame.font.init()
        self.addCleanup(pygame.font.quit)
        ready = CameraStatus(0, (1920, 1080))
        self.assertIsNone(camera_notice(ready, True))
        for status in (ready, CameraStatus(), CameraStatus(error=settings.MODEL_URL),
                       CameraStatus(error="Model missing", can_switch=False)):
            notice = camera_notice(status, False, modal=True)
            self.assertLessEqual(notice.get_height(), 180)
            self.assertLess(notice.get_width(), 1100)

    def test_tower_hud_pauses_toggles_and_resumes(self):
        pygame.font.init()
        self.addCleanup(pygame.font.quit)
        scene = PlayScene()
        scenery = pygame.Surface(settings.RENDER_SIZE)
        screen = pygame.Surface(settings.WINDOW_SIZE, pygame.SRCALPHA)

        def press(point):
            # Leave the control first, then hold over it for one second.
            scene.update(PointerState(0, 0, False, False, 0), 0)
            for ms in (0, 1000):
                scene.update(PointerState(*point, True, False, ms), 1/60)
            scene.draw(scenery, screen)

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
        press(scene.hud.primary.center)
        self.assertFalse(scene.hud.paused)

    def test_tower_win_and_restart_clear_score(self):
        pygame.font.init()
        self.addCleanup(pygame.font.quit)
        scene = PlayScene()
        scenery = pygame.Surface(settings.RENDER_SIZE)
        screen = pygame.Surface(settings.WINDOW_SIZE, pygame.SRCALPHA)
        for i in range(240):
            point = (220, 520) if i <= 30 else (90, 573)
            scene.update(PointerState(*point, True, i == 48, round(i*1000/60)), 1/60)
            if i in (0, 45, 115, 239):
                scene.draw(scenery, screen)
        self.assertEqual(scene.session.result, Result.WON)
        self.assertTrue(scene.session.finished)
        broken = len(scene.level.blocks) - len(scene.session.world.targets)
        self.assertEqual(scene.session.score, 3*500 + 2*1000 + broken*50)
        scene.restart()
        self.assertEqual(scene.session.score, 0)
        self.assertEqual(len(scene.session.critters), 3)
        self.assertFalse(scene.trail)

    def test_trail_disappears_when_flight_ends(self):
        pygame.font.init()
        self.addCleanup(pygame.font.quit)
        for path in (None, FIRST_LEVEL):  # A winning shot, then one that only lands.
            with self.subTest(path=path):
                scene = PlayScene(path) if path else PlayScene()
                seen = False
                for i in range(240):
                    point = (220, 520) if i <= 30 else ((90, 573) if path is None else (150, 540))
                    scene.update(PointerState(*point, True, i == 48, round(i*1000/60)), 1/60)
                    flying = (scene.session.sling.phase == Phase.FLYING
                              and scene.session.result == Result.PLAYING)
                    seen |= flying and len(scene.trail) > 1
                    if not flying:
                        self.assertFalse(scene.trail)
                self.assertTrue(seen)
                expected = Result.WON if path is None else Result.PLAYING
                self.assertEqual(scene.session.result, expected)

    def test_loop_redraws_pointer_and_exits(self):
        start, end = (100, 120), (930, 490)
        frames = []

        present = app._Display.present

        def capture_frame(display):
            screen = pygame.display.get_surface()
            self.assertEqual(screen.get_size(), (1280, 720))
            self.assertFalse(pygame.mouse.get_visible())
            self.assertEqual(display.scenery.get_size(), (1920, 1080))
            self.assertEqual(display.action.get_size(), settings.WINDOW_SIZE)
            self.assertEqual(display.overlay.get_size(), (1920, 1080))
            frames.append((display.overlay.get_at((150, 180))[:3],
                           display.overlay.get_at((1395, 735))[:3]))
            present(display)
            if len(frames) == 1:
                # The dummy driver cannot toggle full screen through pygame.
                Window.from_display_module().set_windowed()
                Window.from_display_module().size = (1920, 1080)
            else:
                self.assertEqual(pygame.display.get_window_size(), (1920, 1080))

        events = [[], [], [pygame.event.Event(pygame.QUIT)]]
        with (
            patch.object(pygame.event, "get", side_effect=events),
            patch.object(app._Display, "present", capture_frame),
            patch.object(settings, "FPS_SAMPLE_MS", 1),
        ):
            tracker = FakeTracker(PointerState(*start, True, False, 0),
                                  PointerState(*end, True, True, 17))
            self.assertEqual(app.run(tracker), 0)

        self.assertFalse(pygame.display.get_init())
        self.assertEqual(frames[0][0], settings.POINTER_COLOR)
        self.assertEqual(frames[1][1], settings.CURLED_COLOR)
        self.assertNotEqual(frames[1][0], settings.POINTER_COLOR)
        self.assertNotEqual(frames[0][1], settings.CURLED_COLOR)
        log = self.log.read_text(encoding="utf-8")
        for field in (settings.APP_VERSION, "screens=", "camera=starting", "average FPS"):
            self.assertIn(field, log)

    def test_minimize_button_works_by_hover(self):
        pygame.font.init()
        self.addCleanup(pygame.font.quit)
        scene = PlayScene()
        with patch.object(pygame.display, "iconify") as iconify:
            for ms in (0, 1000, 2500):
                scene.update(PointerState(*settings.MINIMIZE_CENTER, True, False, ms), 1/60)
            iconify.assert_called_once_with()

    @unittest.skipUnless(os.name == "nt", "Uses the SDL2 DLL bundled with Pygame on Windows")
    def test_restore_keeps_the_full_1080p_viewport(self):
        # The dummy driver has no taskbar. Send SDL2 window events through its
        # native event watcher, which a mocked pygame.event.get would bypass.
        sdl = ctypes.CDLL(str(Path(pygame.__file__).with_name("SDL2.dll")))
        views = []

        def exercise_restore(screen, tracker):
            window = Window.from_display_module()
            window.set_windowed()
            window.size = (1920, 1080)
            renderer = Renderer.from_window(window)
            pygame.event.get()
            for _ in range(2):
                # SDL_Event is 56 bytes. SDL_WindowEvent starts with type,
                # timestamp, window ID and the one-byte event code.
                for code in (7, 9):  # SDL_WINDOWEVENT_MINIMIZED, RESTORED
                    event = (ctypes.c_uint32 * 14)(0x200, 0, window.id, code)
                    self.assertEqual(sdl.SDL_PushEvent(ctypes.byref(event)), 1)
                self.assertIn(pygame.WINDOWRESTORED, [e.type for e in pygame.event.get()])
                views.append((renderer.scale, renderer.get_viewport().topleft))

        os.environ.pop("SDL_HINT_RENDER_SCALE_QUALITY", None)
        with patch.object(app, "_loop", exercise_restore):
            self.assertEqual(app.run(FakeTracker()), 0)
        self.assertEqual(views, [((1.5, 1.5), (0, 0))] * 2)

    def test_hidden_menu_ignores_hands_and_restore_requires_a_fresh_hover(self):
        events = [[], [pygame.event.Event(pygame.WINDOWMINIMIZED)], [],
                  [pygame.event.Event(pygame.WINDOWRESTORED)], [], [], [], [],
                  [pygame.event.Event(pygame.QUIT)]]
        # Stay on minus through restore, then leave it and return.
        tracker = FakeTracker(*(PointerState(*pos, True, False, ms) for pos, ms in (
            (settings.PAUSE_CENTER, 0), (settings.PAUSE_CENTER, 2000),
            (settings.PAUSE_CENTER, 3500), ((640, 20), 3600),
            (settings.PAUSE_CENTER, 3700), (settings.PAUSE_CENTER, 4800),
        )))
        with (
            patch.object(pygame.event, "get", side_effect=events),
            patch.object(pygame.display, "iconify") as iconify,
            patch.object(tracker, "snapshot", wraps=tracker.snapshot) as snapshot,
            patch.object(app, "Audio") as audio,
        ):
            self.assertEqual(app.run(tracker), 0)
        self.assertEqual(snapshot.call_count, 6)
        iconify.assert_called_once_with()
        audio.return_value.pause_music.assert_called_once_with()
        audio.return_value.resume_music.assert_called_once_with()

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
            patch.object(app.Game, "pause") as pause,
        ):
            self.assertEqual(app.run(FakeTracker()), 0)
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
            self.assertEqual(app.run(FakeTracker()), 0)
        self.assertEqual(startup.mock_calls, [
            call.dpi(2),
            call.app_id("Fingerfling.Game"),
            call.init(),
            call.icon(ANY),
            call.mode((1280, 720), pygame.SCALED | pygame.RESIZABLE | pygame.FULLSCREEN),
        ])

    def test_error_logged_and_shown_after_pointer_cleanup(self):
        pointer = Mock()
        pointer.snapshot.side_effect = RuntimeError("Pointer failed")
        with patch.object(pygame.event, "get", return_value=[]):
            self.assertEqual(app.run(pointer), 1)
        pointer.stop.assert_called_once_with()
        self.assertFalse(pygame.get_init())
        self.assertIn("RuntimeError: Pointer failed", self.log.read_text(encoding="utf-8"))
        self.windows.user32.MessageBoxW.assert_called_once_with(
            None, "Pointer failed", "Fingerfling", 0x10
        )
