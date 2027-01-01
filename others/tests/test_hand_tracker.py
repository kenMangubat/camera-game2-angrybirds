"""Tracker integration without access to a physical camera."""

from pathlib import Path
import sys
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

from game import settings
from game.vision import hand_tracker as tracker
from game.vision.pointer import PointerState


class TrackerTests(unittest.TestCase):
    def test_missing_model_reports_exact_location_before_opening_camera(self):
        source = tracker.HandTracker()
        path = Path("missing model.task")
        with patch.object(settings, "MODEL_PATH", path):
            source.start()
            source.stop()
        self.assertIn(str(path), source.status.error)
        self.assertIn(settings.MODEL_URL, source.status.error)
        self.assertFalse(source.read().visible)

    def test_stalled_camera_expires_without_waiting_on_a_read(self):
        source = tracker.HandTracker()
        source._publish(tracker.CameraStatus(), PointerState(80, 120, True, True, 100))
        with patch.object(tracker, "_now_ms", side_effect=[299, 300]):
            self.assertTrue(source.read().visible)
            self.assertFalse(source.read().visible)

    def test_backend_fallback_and_camera_switch_release_every_capture(self):
        api = MagicMock(CAP_DSHOW=700, CAP_ANY=0, error=RuntimeError)
        detector = MagicMock()
        source = tracker.HandTracker()
        reached = Event()
        opened = []
        timestamps = []
        frame = MagicMock()
        frame.shape = (540, 960, 3)

        def camera():
            cap = MagicMock()
            def connect(index, backend):
                opened.append((index, backend))
                return backend == 0 and index in (1, 2)
            cap.open.side_effect = connect
            cap.read.return_value = (True, frame)
            captures.append(cap)
            return cap

        def detect(model, image, ms):
            timestamps.append(ms)
            if len(timestamps) == 2:
                source.next_camera()
            elif len(timestamps) == 4:
                source.request_stop()
                reached.set()
            return None, frame

        captures = []
        api.VideoCapture.side_effect = camera
        with (
            patch.dict(sys.modules, cv2=api),
            patch.object(sys, "platform", "win32"),
            patch.object(tracker, "_landmarker", return_value=detector),
            patch.object(tracker, "_detect", side_effect=detect),
            patch.object(tracker, "_now_ms", return_value=100),
        ):
            source.start()
            try:
                self.assertTrue(reached.wait(2), source.status)
            finally:
                source.stop()
        self.assertEqual(opened, [(0, 700), (0, 0), (1, 700), (1, 0), (2, 700), (2, 0)])
        self.assertEqual(timestamps, [100, 101, 102, 103])
        self.assertEqual(source.status.size, (960, 540))
        for cap in captures:
            cap.release.assert_called_once()
        detector.__exit__.assert_called_once()

    def test_mirror_and_rgb_conversion(self):
        api = MagicMock()
        mp = MagicMock()
        detector = MagicMock()
        detector.detect_for_video.return_value.hand_landmarks = [["first"], ["second"]]
        with patch.dict(sys.modules, cv2=api, mediapipe=mp):
            hand, rgb = tracker._detect(detector, "frame", 42)
            self.assertEqual(hand, ["first"])
            self.assertIs(rgb, api.cvtColor.return_value)
        api.flip.assert_called_once_with("frame", 1)
        api.cvtColor.assert_called_once_with(api.flip.return_value, api.COLOR_BGR2RGB)
        mp.Image.assert_called_once_with(image_format=mp.ImageFormat.SRGB, data=api.cvtColor.return_value)
        detector.detect_for_video.assert_called_once_with(mp.Image.return_value, 42)
