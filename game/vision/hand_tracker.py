"""Publish the latest pointer and matching in-memory camera view together."""

from contextlib import closing
from dataclasses import dataclass, field, replace
import sys
from threading import Event, Lock, Thread
from time import monotonic_ns

from game import settings
from game.vision.gestures import Gestures, camera_crop, project
from game.vision.pointer import PointerState


def _now_ms():
    return monotonic_ns() // 1_000_000


def _landmarker():
    from mediapipe.tasks.python import BaseOptions, vision

    options = vision.HandLandmarkerOptions(
        base_options=BaseOptions(model_asset_buffer=settings.MODEL_PATH.read_bytes()),
        running_mode=vision.RunningMode.VIDEO,
        num_hands=1,
    )
    return vision.HandLandmarker.create_from_options(options)


def _detect(detector, frame, timestamp):
    import cv2
    import mediapipe as mp

    rgb = cv2.cvtColor(cv2.flip(frame, 1), cv2.COLOR_BGR2RGB)
    # Keep the full preview, but use a smaller copy for normalized landmarks.
    height, width = rgb.shape[:2]
    sample = rgb
    if width > settings.DETECTION_WIDTH:
        size = (settings.DETECTION_WIDTH, round(height * settings.DETECTION_WIDTH / width))
        sample = cv2.resize(rgb, size, interpolation=cv2.INTER_AREA)
    image = mp.Image(image_format=mp.ImageFormat.SRGB, data=sample)
    result = detector.detect_for_video(image, timestamp)
    hand = result.hand_landmarks[0] if result.hand_landmarks else None
    return hand, rgb


@dataclass(frozen=True)
class CameraFrame:
    timestamp_ms: int
    size: tuple[int, int]
    rgb: bytes = field(repr=False)
    joints: tuple[tuple[float, float], ...]

    @classmethod
    def from_detection(cls, rgb, hand, timestamp):
        import cv2

        height, width = rgb.shape[:2]
        left, top, w, h = camera_crop(width, height)
        # Resize once on the camera worker, outside the 60 Hz drawing loop.
        crop = rgb[top:top+h, left:left+w]
        pixels = cv2.resize(crop, settings.RENDER_SIZE, interpolation=cv2.INTER_LINEAR).tobytes()
        joints = tuple(project(point, width, height) for point in hand) if hand else ()
        return cls(timestamp, settings.RENDER_SIZE, pixels, joints)


def _frames(index, backend, interrupted):
    """Try a single camera/backend pair and release it before switching."""
    import cv2

    capture = cv2.VideoCapture()
    try:
        if not capture.open(index, backend):
            return
        for width, height in settings.CAMERA_SIZES:
            if interrupted.is_set():
                return
            try:
                capture.set(cv2.CAP_PROP_FRAME_WIDTH, width)
                capture.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
                capture.set(cv2.CAP_PROP_FPS, settings.CAMERA_FPS)
                ok, frame = capture.read()
            except cv2.error:
                continue
            if ok and frame is not None and not interrupted.is_set():
                yield frame
                break
        else:
            return
        while not interrupted.is_set():
            ok, frame = capture.read()
            if not ok or frame is None or interrupted.is_set():
                return
            yield frame
    except cv2.error:
        # Some drivers raise instead of returning a failed read.
        return
    finally:
        capture.release()


@dataclass(frozen=True)
class CameraStatus:
    index: int | None = None
    size: tuple[int, int] | None = None
    error: str = ""
    can_switch: bool = True


class HandTracker:
    def __init__(self, camera: int | None = None):
        self.camera = camera
        self._lock = Lock()
        self._state = PointerState(0, 0, False, False, 0)
        self._status = CameraStatus()
        self._frame = None
        self._stop = Event()
        self._switch = Event()
        self._thread = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._switch.clear()
        self._publish(CameraStatus())
        self._thread = Thread(target=self._run, name="hand-tracker", daemon=True)
        self._thread.start()

    def _publish(self, status: CameraStatus, state: PointerState | None = None,
                 frame: CameraFrame | None = None):
        with self._lock:
            self._status = status
            self._state = state or PointerState(0, 0, False, False, _now_ms())
            self._frame = None if self._switch.is_set() else frame

    def read(self) -> PointerState:
        return self.snapshot()[0]

    def snapshot(self) -> tuple[PointerState, CameraStatus, CameraFrame | None]:
        with self._lock:
            state, status, frame = self._state, self._status, self._frame
        # Also expire stale input if the driver stops returning frames.
        now = _now_ms()
        if state.visible and now - state.timestamp_ms >= settings.HAND_LOST_MS:
            state = replace(state, visible=False, curled=False, palm_open=False, timestamp_ms=now)
        if frame is not None and now - frame.timestamp_ms >= settings.HAND_LOST_MS:
            frame = None
        return state, status, frame

    @property
    def status(self) -> CameraStatus:
        with self._lock:
            return self._status

    def next_camera(self) -> None:
        self._switch.set()
        with self._lock:
            self._frame = None

    def request_stop(self) -> None:
        self._stop.set()
        self._switch.set()
        with self._lock:
            self._frame = None

    def stop(self) -> None:
        self.request_stop()
        if self._thread:
            self._thread.join(timeout=settings.CAMERA_STOP_TIMEOUT)

    def _run(self):
        if not settings.MODEL_PATH.is_file():
            self._publish(CameraStatus(can_switch=False, error=(
                f"Hand model missing\n{settings.MODEL_PATH}\n{settings.MODEL_URL}"
            )))
            return
        try:
            with _landmarker() as detector:
                self._track(detector)
        except Exception as exc:
            self._publish(CameraStatus(can_switch=False, error=f"Hand tracking failed: {exc}"))

    def _track(self, detector):
        import cv2

        indices = settings.CAMERA_INDICES
        backends = (cv2.CAP_DSHOW, cv2.CAP_ANY) if sys.platform == "win32" else (cv2.CAP_ANY,)
        candidates = indices if self.camera is None else (self.camera,)
        last_ms = -1
        while not self._stop.is_set():
            for index in candidates:
                self._publish(CameraStatus(index))
                for backend in backends:
                    if self._switch.is_set():
                        break
                    gestures = Gestures()
                    with closing(_frames(index, backend, self._switch)) as frames:
                        for frame in frames:
                            height, width = frame.shape[:2]
                            last_ms = max(last_ms + 1, _now_ms())
                            hand, rgb = _detect(detector, frame, last_ms)
                            state = gestures.update(hand, width, height, last_ms)
                            view = CameraFrame.from_detection(rgb, hand, last_ms)
                            self._publish(CameraStatus(index, (width, height)), state, view)
                if self._switch.is_set():
                    break
            if self._stop.is_set():
                return
            if not self._switch.is_set():
                self._publish(CameraStatus(error=(
                    "Camera unavailable. Check camera permissions or close other camera apps."
                )))
                self._switch.wait()
            self._switch.clear()
            # Start after the last selected camera, wrapping back to it if needed.
            start = indices.index(index) + 1
            candidates = indices[start:] + indices[:start]
