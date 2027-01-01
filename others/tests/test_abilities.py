"""Check critter abilities, materials and the boss without a camera or window."""

import unittest

from pygame.math import Vector2

from game import settings
from game.entities.blocks import Glass, Metal, Wood
from game.entities.clunkers import Boss, Clunker
from game.entities.critters import CRITTERS
from game.entities.slingshot import Phase, aim
from game.levels.loader import ABILITY_YARD, Level, load_level
from game.levels.session import Result, Session
from game.physics.world import World
from game.vision.pointer import PointerState


def level(*names, blocks=(), clunkers=(Clunker(1200, 620, 20),)):
    return Level(1, "Test", tuple(CRITTERS[name]() for name in names), tuple(blocks), clunkers)


class AbilityTests(unittest.TestCase):
    def launch(self, name, **kwargs):
        """Grab, pull and curl through the same path that hand tracking uses."""
        session = Session(level(name, **kwargs))
        for ms, point, curled in [(0, settings.SLING_ORIGIN, False),
                                  (500, settings.SLING_ORIGIN, False),
                                  (600, (100, 590), False), (800, (100, 590), True)]:
            session.update(PointerState(*point, True, curled, ms), 1/60)
        self.assertEqual(session.sling.phase, Phase.FLYING)
        return session

    def pointer(self, session, ms, curled, visible=True):
        session.update(PointerState(100, 590, visible, curled, ms), 1/60)

    def test_each_ability_needs_a_new_curl_and_works_once(self):
        for name in ("dash", "trio", "boulder", "nova"):
            with self.subTest(name=name):
                session = self.launch(name)
                world = session.world
                for ms in (820, 840, 860):  # Still holding the launching curl.
                    self.pointer(session, ms, True)
                self.assertTrue(world.ability_ready)
                self.pointer(session, 900, False)
                before = world.flyers[0].body.velocity
                self.pointer(session, 1000, True)
                self.assertFalse(world.ability_ready)
                after = world.flyers[0].body.velocity
                if name == "dash":
                    self.assertAlmostEqual(after.x, before.x * settings.DASH_BOOST)
                elif name == "trio":
                    self.assertEqual(len(world.flyers), 3)
                elif name == "boulder":
                    self.assertAlmostEqual(after.x, 0)
                    self.assertGreaterEqual(after.y, settings.BOULDER_DROP_SPEED)
                else:
                    self.assertEqual(len(world.blasts), 1)
                self.pointer(session, 1100, False)
                self.pointer(session, 1200, True)
                self.assertFalse(world.use_ability())
                self.assertEqual(len(world.flyers), 3 if name == "trio" else 1)
                self.assertEqual(len(world.blasts), int(name == "nova"))
                self.assertAlmostEqual(world.flyers[0].body.velocity.x, after.x)

    def test_ember_has_none_and_a_lost_hand_cannot_trigger(self):
        session = self.launch("ember")
        self.pointer(session, 900, False)
        self.pointer(session, 1000, True)
        self.assertFalse(session.world.use_ability())
        session = self.launch("dash")
        self.pointer(session, 900, False)
        self.pointer(session, 950, False, visible=False)
        self.pointer(session, 1000, True)
        self.assertTrue(session.world.ability_ready)

    def test_ability_is_lost_after_impact(self):
        world = World(level("nova"))
        world.launch(CRITTERS["nova"](), aim(Vector2(200, 520)))
        while not world.impacted:
            world.step()
        self.assertFalse(world.use_ability())

    def test_split_critters_keep_speed_and_all_clear(self):
        world = World(level("trio"))
        world.launch(CRITTERS["trio"](), aim(Vector2(90, 560)))
        speed = world.flyers[0].body.velocity.length
        self.assertTrue(world.use_ability())
        for shape in world.flyers:
            self.assertAlmostEqual(shape.body.velocity.length, speed)
        world.clear_flyers()
        self.assertEqual(len(world.space.bodies), 1)

    def test_shockwave_fades_with_distance(self):
        blocks = [Metal(x, 620, 20, 40, 0, "metal") for x in (300, 400, 600)]
        world = World(level("nova", blocks=blocks))
        for _ in range(settings.DAMAGE_DELAY_STEPS):
            world.step()
        world.launch(CRITTERS["nova"](), aim(Vector2(settings.SLING_ORIGIN)))
        world.flyers[0].body.position = 250, 600
        self.assertTrue(world.use_ability())
        near, middle, far = [140 - health for item, _, _, health in world.poses()
                             if isinstance(item, Metal)]
        self.assertGreater(near, middle)
        self.assertGreater(middle, 0)
        self.assertEqual(far, 0)

    def test_materials_and_boss_break_in_order(self):
        self.assertLess(Glass.health, Wood.health)
        self.assertLess(Wood.health, Metal.health)
        self.assertLess(Clunker.health, Boss.health)

    def test_yard_stands_and_can_be_won(self):
        yard = load_level(ABILITY_YARD)
        self.assertEqual({c.name for c in yard.critters}, set(CRITTERS))
        world = World(yard)
        for _ in range(600):
            world.step()
        self.assertTrue(world.still)
        for item, pos, _, health in world.poses():
            self.assertLess(Vector2(pos).distance_to((item.x, item.y)), 1)
            self.assertEqual(health, item.health)

        session = Session(yard)
        for x, y, ability_ms in [(90, 560, 1350), (80, 560, 1100)]:
            start = session.world.steps * 1000 / settings.PHYSICS_HZ
            for frame in range(600):
                ms = frame * 1000 / 60
                point = settings.SLING_ORIGIN if ms <= 500 else (x, y)
                curled = ms >= 800 and not 900 <= ms < ability_ms
                session.update(PointerState(*point, True, curled, start + ms), 1/60)
                if ms > ability_ms and (session.result != Result.PLAYING
                                        or session.sling.phase == Phase.IDLE):
                    break
        self.assertEqual(session.result, Result.WON)
