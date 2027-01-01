import unittest

from pygame.math import Vector2

from game import settings
from game.entities.slingshot import Phase, Slingshot, aim
from game.vision.pointer import PointerState


def sample(ms, x=220, y=520, curled=False, visible=True):
    return PointerState(x, y, visible, curled, ms)


class SlingshotTests(unittest.TestCase):
    def grab(self):
        sling = Slingshot()
        sling.read(sample(0))
        sling.read(sample(499))
        self.assertEqual(sling.phase, Phase.HOVERING)
        sling.read(sample(500))
        self.assertEqual(sling.phase, Phase.PULLING)
        return sling

    def test_hover_must_be_continuous_and_straight(self):
        sling = Slingshot()
        sling.read(sample(0, curled=True))
        self.assertEqual(sling.phase, Phase.IDLE)
        sling.read(sample(20))
        sling.read(sample(490, x=240))
        self.assertEqual(sling.phase, Phase.IDLE)
        sling.read(sample(500))
        sling.read(sample(600))
        self.assertEqual(sling.phase, Phase.HOVERING)
        sling.read(sample(700, curled=True))
        self.assertEqual(sling.phase, Phase.IDLE)

    def test_cancel_on_lost_pointer_or_short_pull(self):
        for cancel in [sample(850, visible=False), sample(850, curled=True)]:
            sling = self.grab()
            sling.read(sample(700, x=201))
            self.assertIsNone(sling.read(cancel))
            self.assertEqual(sling.phase, Phase.IDLE)
            self.assertEqual(sling.shot.position, settings.SLING_ORIGIN)

    def test_aim_correction_interpolates_and_ignores_curl_motion(self):
        sling = self.grab()
        sling.read(sample(600, 120, 550))
        sling.read(sample(700, 100, 570))
        shot = sling.read(sample(800, 210, 400, curled=True))
        self.assertEqual(shot.position, (110, 560))
        self.assertEqual(sling.phase, Phase.FLYING)
        self.assertIsNone(sling.read(sample(900, curled=True)))
        sling.after_step(False, True)
        self.assertEqual(sling.phase, Phase.FLYING)
        sling.after_step(True, False)
        self.assertEqual(sling.phase, Phase.SETTLING)
        sling.after_step(True, True)
        self.assertEqual(sling.phase, Phase.IDLE)

    def test_minimum_launch_and_six_second_timeout(self):
        sling = self.grab()
        sling.read(sample(650, x=200))
        shot = sling.read(sample(800, x=200, curled=True))
        self.assertAlmostEqual(shot.velocity.x, 20/140*1100)
        sling.after_step(True, False)
        for _ in range(719):
            sling.after_step(True, False)
        self.assertEqual(sling.phase, Phase.SETTLING)
        sling.after_step(True, False)
        self.assertEqual(sling.phase, Phase.IDLE)

    def test_launch_direction_power_and_limits(self):
        self.assertEqual(aim(Vector2(150, 520)).velocity, (550, 0))
        full = aim(Vector2(0, 520))
        self.assertEqual(full.position, (80, 520))
        self.assertEqual(full.velocity, (1100, 0))
        self.assertLess(aim(Vector2(220, 580)).velocity.y, 0)
        self.assertEqual(aim(Vector2(220, 719)).position.y, 622)
