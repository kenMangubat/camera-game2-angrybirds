"""Exercise the complete gesture path with pixel-accurate synthetic fingers."""

from math import cos, radians, sin
from types import SimpleNamespace
import unittest

from game.entities.slingshot import Phase
from game.levels.loader import load_level
from game.levels.session import Result, Session
from game.vision.gestures import Gestures, OneEuro, finger_angle


def finger(x=220, y=520, angle=180, width=640, height=480):
    # Specify the tip in game coordinates, then construct the bones in pixels.
    # A 640 x 480 camera shows the middle 448 x 252 pixels on the 16:9 stage.
    scale = .7 * min(width / 1280, height / 720)
    tip_x = width/2 + (x-640)*scale
    tip_y = height/2 + (y-360)*scale
    joint_x = tip_x - 40*cos(radians(angle))
    joint_y = tip_y - 40*sin(radians(angle))
    hand = [None] * 21
    for i, px, py in [(5, joint_x+25, joint_y), (6, joint_x, joint_y), (8, tip_x, tip_y)]:
        hand[i] = SimpleNamespace(x=px/width, y=py/height)
    return hand


class GestureTests(unittest.TestCase):
    def test_middle_seventy_percent_and_clamping(self):
        for x, y, expected in [(640, 360, (640, 360)), (0, 0, (0, 0)),
                               (-150, 802, (0, 720)), (1300, -10, (1280, 0))]:
            point = Gestures().update(finger(x, y), 640, 480, 0)
            self.assertAlmostEqual(point.x, expected[0])
            self.assertAlmostEqual(point.y, expected[1])

    def test_angle_is_independent_of_aspect_ratio(self):
        for width, height in [(640, 480), (1920, 1080)]:
            hand = finger(angle=106, width=width, height=height)
            self.assertAlmostEqual(finger_angle(hand, width, height), 106)
            hand[8] = hand[6]
            self.assertIsNone(finger_angle(hand, width, height))

    def test_hysteresis_requires_continuous_time_in_both_directions(self):
        gestures = Gestures()
        for ms, angle, expected in [
            (0, 180, False), (10, 90, False), (40, 90, False), (75, 130, False),
            (100, 90, False), (199, 90, False), (200, 90, True), (220, 125, True),
            (240, 160, True), (339, 160, True), (340, 160, False),
        ]:
            state = gestures.update(finger(angle=angle), 640, 480, ms)
            self.assertEqual(state.curled, expected, ms)

    def test_filter_suppresses_jitter_and_follows_fast_motion(self):
        axis = OneEuro()
        self.assertEqual(axis.update(100, 0), 100)
        self.assertLess(axis.update(102, 33), 101)
        self.assertGreater(axis.update(700, 66), 600)

    def test_lost_hand_cancels_pull_and_resets_filter(self):
        session = Session(load_level())
        gestures = Gestures()
        for ms in range(0, 801, 40):
            hand = finger() if ms <= 520 else finger(90, 560)
            state = gestures.update(hand, 640, 480, ms)
            session.update(state, .04)
        self.assertEqual(session.sling.phase, Phase.PULLING)
        self.assertEqual(gestures.update([], 640, 480, 999), state)
        lost = gestures.update([], 640, 480, 1000)
        self.assertFalse(lost.visible)
        session.update(lost, .04)
        self.assertEqual(session.sling.phase, Phase.IDLE)
        self.assertEqual(len(session.critters), 3)
        self.assertAlmostEqual(gestures.update(finger(), 640, 480, 1050).x, 220)

    def test_level_one_won_by_finger_at_multiple_camera_rates(self):
        for fps in (15, 30, 60):
            with self.subTest(fps=fps):
                session = Session(load_level())
                gestures = Gestures()
                for tick in range(240):
                    if tick % (60 // fps) == 0:
                        if tick < 40:
                            hand = finger()
                        elif tick < 90:
                            hand = finger(90, 560)
                        else:
                            # Curl moves the tip. The shot must use the earlier aim.
                            hand = finger(200, 480, 70)
                        state = gestures.update(hand, 640, 480, round(tick*1000/60))
                    session.update(state, 1/60)
                self.assertEqual(session.result, Result.WON)
                self.assertEqual(len(session.critters), 2)
