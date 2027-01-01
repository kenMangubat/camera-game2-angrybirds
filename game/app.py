"""Fingerfling window, startup diagnostics and main loop."""

import ctypes
from contextlib import ExitStack
from datetime import datetime
import os
from pathlib import Path
import sys
import traceback

import pygame

from game import settings
from game.ui import assets
from game.ui.scenes import PlayScene
from game.vision.hand_tracker import CameraStatus, HandTracker
from game.vision.mouse_pointer import MousePointer
from game.vision.pointer import PointerSource, PointerState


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


def draw_pointer(screen: pygame.Surface, state: PointerState) -> None:
    if not state.visible:
        return

    center = (round(state.x), round(state.y))
    color = settings.CURLED_COLOR if state.curled else settings.POINTER_COLOR
    pygame.draw.circle(screen, "#443420", center, settings.RING_RADIUS+1, settings.RING_WIDTH+2)
    pygame.draw.circle(screen, color, center, settings.POINTER_RADIUS)
    pygame.draw.circle(screen, color, center, settings.RING_RADIUS, settings.RING_WIDTH)


def _window_icon() -> pygame.Surface:
    if settings.ICON_PATH.is_file():
        return pygame.image.load(settings.ICON_PATH)

    # Use the pointer until the final artwork ships in milestone 7.
    center = settings.RING_RADIUS + 1
    icon = pygame.Surface((2 * center, 2 * center), pygame.SRCALPHA)
    draw_pointer(icon, PointerState(center, center, True, False, 0))
    return icon


def _camera_notice(status: CameraStatus, visible: bool) -> pygame.Surface | None:
    if status.error:
        message = status.error
    elif status.size is None:
        message = "Starting hand tracking…" if status.index is None else f"Opening camera {status.index}…"
    elif not visible:
        message = "Show your hand to the camera"
    else:
        return None
    lines = message.splitlines()
    lines.append("B  Background     C  Change camera     M  Mouse mode" if status.can_switch else "M  Mouse mode")
    face = assets.font(18)
    labels = [face.render(line, True, "white") for line in lines]
    box = pygame.Surface((max(label.get_width() for label in labels)+44, 26*len(lines)+20), pygame.SRCALPHA)
    pygame.draw.rect(box, (17, 24, 44, 215), box.get_rect(), border_radius=16)
    for i, label in enumerate(labels):
        box.blit(label, label.get_rect(center=(box.get_width()//2, 23+i*26)))
    if box.get_width() > settings.WINDOW_SIZE[0]:
        return pygame.transform.smoothscale_by(box, settings.WINDOW_SIZE[0]/box.get_width())
    return box


def _loop(screen: pygame.Surface, pointer: PointerSource, cleanup: ExitStack) -> None:
    scene = PlayScene()
    tracker = pointer if isinstance(pointer, HandTracker) else None
    scene.change_input(allow_click=tracker is None)
    notice = last_notice = last_status = None
    show_camera = True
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
                scene.pause()
            if tracker and event.type == pygame.KEYDOWN:
                if event.key == pygame.K_b:
                    show_camera = not show_camera
                elif event.key == pygame.K_c:
                    scene.change_input(allow_click=False)
                    tracker.next_camera()
                elif event.key == pygame.K_m:
                    tracker.request_stop()
                    tracker = None
                    pointer = MousePointer()
                    pointer.start()
                    cleanup.callback(pointer.stop)
                    scene.change_input(allow_click=True)
                    _log("Switched to mouse mode")

        if tracker:
            state, status, frame = tracker.snapshot()
        else:
            state = pointer.read()
            frame = None
        if not show_camera or frame is None:
            backdrop = last_frame_ms = None
        elif frame.timestamp_ms != last_frame_ms:
            backdrop = assets.camera_background(frame)
            last_frame_ms = frame.timestamp_ms

        scene.update(state, clock.get_time() / 1000)
        scene.draw(screen, backdrop)
        if tracker:
            if status != last_status:
                _log(f"camera={status.index} size={status.size} {status.error}")
                last_status = status
            if (status, state.visible) != last_notice:
                last_notice = status, state.visible
                notice = _camera_notice(status, state.visible)
            if notice:
                screen.blit(notice, notice.get_rect(midtop=(settings.WINDOW_SIZE[0]//2, 108)))
        draw_pointer(screen, state)
        pygame.display.flip()
        frame_ms = clock.tick(settings.FPS)
        if elapsed_ms < settings.FPS_SAMPLE_MS:
            elapsed_ms += frame_ms
            frames += 1
            if elapsed_ms >= settings.FPS_SAMPLE_MS:
                _log(f"Startup average FPS: {frames * 1000 / elapsed_ms:.1f}")


def run(pointer: PointerSource) -> int:
    try:
        _configure_windows()
        pygame.init()
        pygame.display.set_icon(_window_icon())
        pygame.display.set_caption("Fingerfling")
        screen = pygame.display.set_mode(
            settings.WINDOW_SIZE, pygame.SCALED | pygame.RESIZABLE | pygame.FULLSCREEN
        )
        hand_mode = isinstance(pointer, HandTracker)
        camera_info = "starting" if hand_mode else "off (mouse mode)"
        _log(
            f"Fingerfling {settings.APP_VERSION} | screens={pygame.display.get_desktop_sizes()} "
            f"window={pygame.display.get_window_size()} camera={camera_info}"
        )
        with ExitStack() as cleanup:
            if hand_mode:
                cleanup.callback(pygame.mouse.set_visible, pygame.mouse.set_visible(False))
            pointer.start()
            cleanup.callback(pointer.stop)
            _loop(screen, pointer, cleanup)
    except Exception as error:
        _report_error(error)
        return 1
    finally:
        pygame.quit()
    return 0
