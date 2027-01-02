"""Check that every campaign level stands, can be won, and uses joints correctly."""

from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pygame.math import Vector2

from game import settings
from game.entities.slingshot import Phase
from game.levels.loader import campaign_path, load_level, next_level
from game.levels.session import Result, Session
from game.physics.world import World
from game.vision.pointer import PointerState

# Winning shots use a pull position and an optional time to open the palm (ms).
PLANS = {
    2: [(85, 559, None), (90, 572, None)],
    3: [(90, 572, None), (82, 544, None)],
    4: [(85, 559, None), (82, 544, 1350), (90, 560, None)],
    5: [(132, 594, None), (104, 598, None)],
    6: [(80, 530, None), (90, 572, None), (80, 541, 1570)],
    7: [(105, 528, None), (80, 530, 1150)],
    8: [(123, 621, None), (90, 572, None)],
    9: [(90, 572, None), (90, 560, 1100)],
    10: [(85, 559, None), (85, 559, 1600), (82, 544, 1450)],
}


def fire(session, x, y, ability_ms):
    # Match integer camera timestamps so an exact 500 ms grab never rounds down.
    start = round(session.world.steps * 1000 / settings.PHYSICS_HZ)
    for frame in range(600):
        ms = frame * 1000 / 60
        point = settings.SLING_ORIGIN if ms <= 500 else (x, y)
        session.update(PointerState(*point, True, 800 <= ms < 900, start + round(ms),
                                    palm_open=ability_ms is not None and ms >= ability_ms), 1/60)
        if ms >= 800 and (session.result != Result.PLAYING or session.sling.phase == Phase.IDLE):
            return


class CampaignTests(unittest.TestCase):
    def test_ten_levels_in_order(self):
        names = set()
        for number in range(1, settings.CAMPAIGN_LEVELS + 1):
            level = load_level(campaign_path(number))
            self.assertEqual(level.id, number)
            names.add(level.name)
            last = number == settings.CAMPAIGN_LEVELS
            self.assertEqual(next_level(campaign_path(number)),
                             None if last else campaign_path(number + 1))
        self.assertEqual(len(names), settings.CAMPAIGN_LEVELS)

    def test_levels_stand_for_five_seconds(self):
        for number in PLANS:
            with self.subTest(level=number):
                world = World(load_level(campaign_path(number)))
                count = len(world.targets)
                for _ in range(600):
                    world.step()
                self.assertTrue(world.still)
                self.assertEqual(len(world.targets), count)
                for item, pos, _, health in world.poses():
                    self.assertLess(Vector2(pos).distance_to((item.x, item.y)), 1)
                    self.assertEqual(health, item.health)

    def test_levels_can_be_won(self):
        for number, plan in PLANS.items():
            with self.subTest(level=number):
                session = Session(load_level(campaign_path(number)))
                for shot in plan:
                    self.assertEqual(session.result, Result.PLAYING)
                    fire(session, *shot)
                self.assertEqual(session.result, Result.WON)


class JointTests(unittest.TestCase):
    def test_breaking_a_block_cuts_its_ropes_and_drops_the_load(self):
        world = World(load_level(campaign_path(7)))
        for _ in range(settings.DAMAGE_DELAY_STEPS):
            world.step()
        self.assertEqual(len(list(world.links())), 5)
        beam, platform = list(world.targets)[2:4]
        before = platform.body.position.y
        world.damage.hurt(beam, 1000)
        for _ in range(30):
            world.step()
        self.assertFalse(list(world.links()))
        self.assertGreater(platform.body.position.y, before + 10)

    def test_seesaw_turns_around_its_pivot(self):
        world = World(load_level(campaign_path(4)))
        for _ in range(settings.DAMAGE_DELAY_STEPS):
            world.step()
        beam, left_post = list(world.targets)[1:3]
        beam.body.activate()
        world.damage.hurt(left_post, 1000)
        beam.body.apply_impulse_at_local_point((0, 600), (-170, 0))
        for _ in range(40):
            world.step()
        self.assertGreater(abs(beam.body.angle), .05)
        self.assertLess(Vector2(beam.body.position).distance_to((900, 541)), 3)

    def test_bad_joints_name_the_field(self):
        good = json.loads(campaign_path(7).read_text(encoding="utf-8"))
        path = Path(self.enterContext(TemporaryDirectory())) / "bad.json"
        for key, value, field in [("type", "spring", "type"), ("a", 99, "a"), ("a", True, "a"),
                                  ("anchor_b", [1], "anchor_b"), ("b", 2, "b")]:
            with self.subTest(key=key, value=value):
                data = deepcopy(good)
                data["joints"][0][key] = value
                path.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, rf"joints\[0\]\.{field} must be"):
                    load_level(path)
