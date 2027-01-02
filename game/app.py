"""Fingerfling window, startup diagnostics and main loop."""

import ctypes
from contextlib import ExitStack
from datetime import datetime
from functools import lru_cache
import os
from pathlib import Path
import sys
import traceback

import pygame
from pygame._sdl2 import Renderer, Texture, Window

from game import settings
from game.audio import Audio
from game.levels.progress import Progress, default_path
from game.ui import assets
from game.ui.assets import hd
from game.ui.flow import Game
from game.ui.hud import camera_notice
from game.vision.hand_tracker import HandTracker
from game.vision.pointer import PointerState


def _configure_windows() -> None:
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except OSError:
        pass  # The process may already be DPI-aware.
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(settings.APP_ID)


def _log(message: str) -> None:
    """Keep diagnostics outside the application, even on read-only installs."""
    local = os.environ.get("LOCALAPPDATA")
    if local:
        folder = Path(local) / "Fingerfling"
        try:
            folder.mkdir(parents=True, exist_ok=True)
            with (folder / "game.log").open("a", encoding="utf-8") as log:
                print(f"{datetime.now():%Y-%m-%d %H:%M:%S} {message}", file=log)
            return
        except OSError:
            pass  # A log write failure should not stop the game.
    if sys.stderr:
        print(message, file=sys.stderr)


def _report_error(error: Exception) -> None:
    _log(traceback.format_exc())
    if sys.platform == "win32":
        ctypes.windll.user32.MessageBoxW(None, str(error), "Fingerfling", 0x10)
    elif sys.stderr:
        print(f"Fingerfling: {error}", file=sys.stderr)


@lru_cache(maxsize=2)
def _pointer_icon(curled):
    color = settings.CURLED_COLOR if curled else settings.POINTER_COLOR
    dot, ring, stroke = hd((settings.POINTER_RADIUS, settings.RING_RADIUS, settings.RING_WIDTH))
    size = 2 * (ring + 2)
    icon = pygame.Surface((size*2, size*2), pygame.SRCALPHA)
    center = (size, size)
    pygame.draw.circle(icon, "#102039", center, size, 2*stroke+8)
    pygame.draw.circle(icon, color, center, 2*dot)
    pygame.draw.circle(icon, color, center, 2*ring, 2*stroke)
    return pygame.transform.smoothscale(icon, (size, size))


def draw_pointer(screen: pygame.Surface, state: PointerState) -> None:
    if state.visible:
        icon = _pointer_icon(state.curled)
        screen.blit(icon, icon.get_rect(center=hd((state.x, state.y))))


def _window_icon() -> pygame.Surface:
    if settings.ICON_PATH.is_file():
        return pygame.image.load(settings.ICON_PATH)

    # Use the pointer until the final artwork ships in milestone 7.
    return _pointer_icon(False)


class _Display:
    """Present the world and HD interface together using Pygame's scaled renderer."""

    def __init__(self, screen):
        self.scenery = pygame.Surface(settings.RENDER_SIZE)
        self.action = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
        self.overlay = pygame.Surface(settings.RENDER_SIZE, pygame.SRCALPHA)
        self.renderer = Renderer.from_window(Window.from_display_module())
        self.layers = []
        for surface in (self.scenery, self.action, self.overlay):
            texture = Texture(self.renderer, surface.get_size(), streaming=True)
            if surface.get_flags() & pygame.SRCALPHA:
                texture.blend_mode = pygame.BLENDMODE_BLEND
            self.layers.append((texture, surface))

    def present(self):
        # SDL maps each layer directly to the same letterboxed viewport.
        self.renderer.clear()
        for texture, surface in self.layers:
            texture.update(surface)
            texture.draw()
        self.renderer.present()


def _loop(screen: pygame.Surface, tracker: HandTracker) -> None:
    display = _Display(screen)
    overlay = display.overlay
    audio = Audio(log=_log)
    scene = Game(Progress(default_path(), _log), audio)
    notice = last_notice = last_status = None
    show_camera = True
    minimized = False
    backdrop = last_frame_ms = None
    clock = pygame.time.Clock()
    elapsed_ms = 0
    frames = 0
    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                return
            if event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                scene.restart()
            if event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
                # Calling set_mode again can fail to recreate the renderer.
                pygame.display.toggle_fullscreen()
            if event.type == pygame.KEYDOWN and event.key == pygame.K_F10:
                pygame.display.iconify()
            if event.type == pygame.WINDOWMINIMIZED:
                minimized = True
                scene.pause()
                audio.pause_music()
            if minimized and event.type in (pygame.WINDOWRESTORED, pygame.WINDOWMAXIMIZED):
                minimized = False
                audio.resume_music()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_b:
                    show_camera = not show_camera
                elif event.key == pygame.K_c:
                    scene.change_input()
                    tracker.next_camera()
                elif event.key == pygame.K_m:
                    audio.toggle_mute()

        if minimized:
            # Keep pumping window events without activating controls off screen.
            clock.tick(settings.FPS)
            continue

        state, status, frame = tracker.snapshot()
        if not show_camera or frame is None:
            backdrop = last_frame_ms = None
        elif frame.timestamp_ms != last_frame_ms:
            backdrop = assets.camera_background(frame)
            last_frame_ms = frame.timestamp_ms

        scene.update(state, clock.get_time() / 1000)
        if scene.quit:
            return
        scene.draw(display.scenery, display.action, backdrop)
        scene.draw_hud(overlay)
        if status != last_status:
            _log(f"camera={status.index} size={status.size} {status.error}")
            last_status = status
        modal = scene.modal
        if (status, state.visible, modal) != last_notice:
            last_notice = status, state.visible, modal
            notice = camera_notice(status, state.visible, modal)
        if notice:
            pos = notice.get_rect(centerx=overlay.get_width()//2, top=22)
            if modal:
                pos.bottom = overlay.get_height()-40
            overlay.blit(notice, pos)
        draw_pointer(overlay, state)
        display.present()
        frame_ms = clock.tick(settings.FPS)
        if elapsed_ms < settings.FPS_SAMPLE_MS:
            elapsed_ms += frame_ms
            frames += 1
            if elapsed_ms >= settings.FPS_SAMPLE_MS:
                _log(f"Startup average FPS: {frames * 1000 / elapsed_ms:.1f}")


def run(tracker: HandTracker) -> int:
    try:
        _configure_windows()
        os.environ.setdefault("SDL_RENDER_SCALE_QUALITY", "linear")
        # Pygame 2.6.1 reads this separate boolean on WINDOWRESTORED.
        # Keep fractional scaling (e.g. 720p to 1080p) when leaving the taskbar.
        os.environ["SDL_HINT_RENDER_SCALE_QUALITY"] = "1"
        pygame.init()
        pygame.display.set_icon(_window_icon())
        pygame.display.set_caption("Fingerfling")
        screen = pygame.display.set_mode(
            settings.WINDOW_SIZE, pygame.SCALED | pygame.RESIZABLE | pygame.FULLSCREEN
        )
        _log(
            f"Fingerfling {settings.APP_VERSION} | screens={pygame.display.get_desktop_sizes()} "
            f"window={pygame.display.get_window_size()} render={settings.RENDER_SIZE} "
            f"audio={'on' if pygame.mixer.get_init() else 'off'} camera=starting"
        )
        with ExitStack() as cleanup:
            cleanup.callback(pygame.mouse.set_visible, pygame.mouse.set_visible(False))
            tracker.start()
            cleanup.callback(tracker.stop)
            _loop(screen, tracker)
    except Exception as error:
        _report_error(error)
        return 1
    finally:
        pygame.quit()
    return 0
