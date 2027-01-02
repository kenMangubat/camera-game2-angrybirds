"""Check critter abilities, materials and the boss without a camera or window."""

import unittest

from pygame.math import Vector2

from game import settings
from game.entities.blocks import Glass, Metal, Wood
from game.entities.clunkers import Boss, Clunker
from game.entities.critters import Bird, CRITTERS
from game.entities.slingshot import Phase, aim
from game.levels.loader import ABILITY_YARD, TOWER, Level, campaign_path, load_level
from game.levels.session import Result, Session
from game.physics.world import World
from game.vision.pointer import PointerState


def level(*names, blocks=(), clunkers=(Clunker(1200, 620, 20),)):
    return Level(1, "Test", tuple(CRITTERS[name]() for name in names), tuple(blocks), clunkers)


class AbilityTests(unittest.TestCase):
    def launch(self, bird, name):
        """Use the actual queue position and the same grab and curl as the game."""
        session = Session(level(*(["ember"] * int(bird)), name))
        for _ in range(bird):
            session.critters.popleft()
        for ms, point, curled in [(0, settings.SLING_ORIGIN, False),
                                  (500, settings.SLING_ORIGIN, False),
                                  (600, (100, 590), False), (800, (100, 590), True)]:
            session.update(PointerState(*point, True, curled, ms), 1/60)
        self.assertEqual(session.sling.phase, Phase.FLYING)
        return session

    def pointer(self, session, ms, curled, visible=True, palm_open=False):
        session.update(PointerState(100, 590, visible, curled, ms, palm_open), 1/60)

    def test_powers_follow_color_for_every_profile(self):
        for name in CRITTERS:
            for bird in Bird:
                with self.subTest(profile=name, bird=bird):
                    session = self.launch(bird, name)
                    world = session.world
                    self.assertEqual(world.bird, bird)
                    self.assertEqual(world.critter.name, name)
                    for ms in (820, 840, 860):
                        self.pointer(session, ms, True)
                    self.pointer(session, 900, False)
                    self.pointer(session, 950, True)
                    self.assertEqual(world.ability_ready, bird != Bird.RED)
                    self.assertFalse(world.abilities)
                    before = world.flyers[0].body.velocity
                    self.pointer(session, 1000, False, palm_open=True)
                    self.assertFalse(world.ability_ready)
                    self.pointer(session, 1100, False)
                    self.pointer(session, 1200, False, palm_open=True)
                    self.assertFalse(world.use_ability())
                    if bird == Bird.BLACK:
                        self.assertEqual(world.abilities, ["nova"])
                        self.assertEqual(len(world.blasts), 1)
                        self.assertFalse(world.flyers)
                    else:
                        self.assertEqual(len(world.flyers), 1)
                        self.assertFalse(world.blasts)
                        boost = settings.DASH_BOOST if bird == Bird.YELLOW else 1
                        self.assertAlmostEqual(world.flyers[0].body.velocity.x, before.x * boost)
                        self.assertEqual(world.abilities, ["dash"] if bird == Bird.YELLOW else [])

    def test_a_lost_hand_cannot_trigger(self):
        session = self.launch(Bird.YELLOW, "trio")
        self.pointer(session, 900, False)
        self.pointer(session, 950, False, visible=False, palm_open=True)
        self.pointer(session, 1000, True)
        self.assertTrue(session.world.ability_ready)

    def test_ability_is_lost_after_ground_contact_even_if_lifted_again(self):
        world = World(level("nova"))
        world.launch(CRITTERS["nova"](), aim(Vector2(200, 520)), Bird.YELLOW)
        self.assertTrue(world.ability_ready)
        while not world.impacted:
            world.step()
        self.assertFalse(world.use_ability())
        world.flyers[0].body.position = (220, 400)
        world.step()
        self.assertFalse(world.ability_ready)
        self.assertFalse(world.use_ability())

    def test_black_bird_fuse_is_three_seconds_from_first_ground_contact(self):
        for name in CRITTERS:
            with self.subTest(name=name):
                world = World(level(name))
                world.launch(CRITTERS[name](), aim(Vector2(180, 520)), Bird.BLACK)
                for _ in range(settings.PHYSICS_HZ):
                    if world.impacted:
                        break
                    self.assertFalse(world.bomb_pending)
                    world.step()
                landing = world.steps
                self.assertTrue(world.bomb_pending)
                self.assertFalse(world.use_ability())
                for _ in range(3 * settings.PHYSICS_HZ - 1):
                    world.step()
                self.assertFalse(world.blasts)
                self.assertFalse(world.use_ability())
                world.step()
                self.assertFalse(world.flyers)
                self.assertEqual(world.blasts[0][0] - landing, 3 * settings.PHYSICS_HZ)
                for _ in range(settings.PHYSICS_HZ):
                    world.step()
                self.assertEqual(world.abilities, ["nova"])
                self.assertFalse(world.bomb_pending)

    def test_palm_detonation_spends_black_bird_once(self):
        for name in ("ember", "nova"):
            session = Session(level("ember", "dash", name))
            session.critters.popleft()
            session.critters.popleft()
            session.pending = aim(Vector2(180, 520))
            session.sling.phase = Phase.FLYING
            self.pointer(session, 800, True)
            self.assertEqual(session.world.bird, Bird.BLACK)
            self.pointer(session, 950, False, palm_open=True)
            self.assertFalse(session.world.flyers)
            self.assertEqual(len(session.world.blasts), 1)
            for tick in range(240):
                self.pointer(session, 1000 + tick*17, False, palm_open=True)
            self.assertEqual(session.result, Result.LOST)
            self.assertEqual(session.world.abilities, ["nova"])

    def test_all_campaign_and_practice_shots_follow_the_visible_sequence(self):
        paths = [campaign_path(n) for n in range(1, settings.CAMPAIGN_LEVELS + 1)]
        for path in [*paths, TOWER, ABILITY_YARD]:
            layout = load_level(path)
            for index in range(len(layout.critters)):
                with self.subTest(level=path.stem, shot=index+1):
                    session = Session(layout)
                    for _ in range(index):
                        session.critters.popleft()
                    session.pending = aim(Vector2(180, 520))
                    session.sling.phase = Phase.FLYING
                    self.pointer(session, 800, True)
                    self.pointer(session, 950, False, palm_open=True)
                    self.assertEqual(session.world.bird, (Bird.RED, Bird.YELLOW, Bird.BLACK)[index % 3])
                    self.assertEqual(session.world.abilities, ([], ["dash"], ["nova"])[index % 3])

    def test_automatic_blast_can_win_on_last_shot_without_hand_input(self):
        session = Session(level("ember", "ember", "ember", clunkers=(Clunker(425, 620, 20),)))
        session.critters.popleft()
        session.critters.popleft()
        session.pending = aim(Vector2(180, 520))
        session.sling.phase = Phase.FLYING
        for tick in range(300):
            self.pointer(session, tick*17, False, visible=False)
            if session.result != Result.PLAYING:
                break
        self.assertEqual(session.result, Result.WON)
        self.assertEqual(session.stars, 1)
        self.assertEqual(len(session.world.blasts), 1)

    def test_clear_flyers_disarms_the_shot(self):
        world = World(level("trio"))
        world.launch(CRITTERS["trio"](), aim(Vector2(90, 560)), Bird.YELLOW)
        self.assertTrue(world.ability_ready)
        world.clear_flyers()
        self.assertFalse(world.use_ability())
        self.assertEqual(len(world.space.bodies), 1)

    def test_shockwave_fades_with_distance(self):
        blocks = [Metal(x, 620, 20, 40, 0, "metal") for x in (300, 400, 600)]
        world = World(level("nova", blocks=blocks))
        for _ in range(settings.DAMAGE_DELAY_STEPS):
            world.step()
        world.launch(CRITTERS["nova"](), aim(Vector2(settings.SLING_ORIGIN)), Bird.BLACK)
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
        for x, y in [(90, 560), (90, 572), (80, 520)]:
            start = session.world.steps * 1000 / settings.PHYSICS_HZ
            for frame in range(600):
                ms = frame * 1000 / 60
                point = settings.SLING_ORIGIN if ms <= 500 else (x, y)
                session.update(PointerState(*point, True, 800 <= ms < 900, start + ms), 1/60)
                if ms >= 800 and (session.result != Result.PLAYING or session.sling.phase == Phase.IDLE):
                    break
        self.assertEqual(session.result, Result.WON)
        self.assertEqual(session.world.abilities, ["nova"])
