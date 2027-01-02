import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from game import settings
from game.entities.critters import Bird, CRITTERS
from game.entities.slingshot import Phase, aim
from game.levels.loader import FIRST_LEVEL, TOWER, Level, load_level
from game.levels.session import Result, Session
from game.physics.damage import impact_damage
from game.physics.world import World
from game.vision.pointer import PointerState
from pygame.math import Vector2


class LevelTests(unittest.TestCase):
    def setUp(self):
        self.level = load_level()

    def test_bad_fields_name_file_and_item(self):
        folder = self.enterContext(TemporaryDirectory())
        path = Path(folder) / "broken level.json"
        for key, value, field in [
            ("critters", ["unknown"], "critters[0]"),
            ("blocks", [{"material": "foam"}], "blocks[0].material"),
            ("clunkers", [{"type": "normal", "x": 0, "y": 0, "radius": -1}], "clunkers[0].radius"),
            ("joints", [{"type": "unknown"}], "joints[0].type"),
        ]:
            with self.subTest(field=field):
                data = json.loads(FIRST_LEVEL.read_text(encoding="utf-8"))
                data[key] = value
                path.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaises(ValueError) as error:
                    load_level(path)
                self.assertIn(path.name, str(error.exception))
                self.assertIn(field, str(error.exception))

    def test_hut_stands_for_five_seconds(self):
        world = World(self.level)
        for _ in range(600):
            world.step()
        self.assertTrue(world.still)
        poses = list(world.poses())
        self.assertEqual(len(poses), 4)
        for item, (x, y), angle, health in poses:
            self.assertAlmostEqual(x, item.x, delta=0.2)
            self.assertAlmostEqual(y, item.y, delta=0.2)
            self.assertAlmostEqual(angle, 0, delta=0.2)
            self.assertEqual(health, item.health)

    def test_tower_stands_for_five_seconds_and_can_be_lost(self):
        session = Session(load_level(TOWER))
        for _ in range(600):
            session.world.step()
        self.assertTrue(session.world.still)
        self.assertEqual(session.score, 0)
        for item, pos, angle, health in session.world.poses():
            self.assertLess(Vector2(pos).distance_to((item.x, item.y)), 2)
            self.assertEqual(health, item.health)
        for _ in range(3):
            self.fire(session, 360, 520)
        self.assertEqual(session.result, Result.LOST)
        self.assertEqual(session.score, 0)

    def test_damage_threshold_and_grace_period(self):
        self.assertEqual(impact_damage(125), 0)
        self.assertEqual(impact_damage(250), 0)
        self.assertEqual(impact_damage(750), 50)
        for delay in (0, settings.DAMAGE_DELAY_STEPS):
            world = World(self.level)
            for _ in range(delay):
                world.step()
            world.launch(self.level.critters[0], aim(Vector2(90, 560)))
            for _ in range(110):
                world.step()
            self.assertTrue(world.impacted)
            if not delay:
                self.assertEqual(len(world.targets), 4)
                self.assertTrue(all(h == item.health for item, _, _, h in world.poses()))
            else:
                self.assertFalse(world.has_clunkers)
                self.assertLess(len(world.targets), 3)
            self.assertFalse(world.damage.pending)

    def test_preview_tracks_free_flight_and_stops_before_left_beam(self):
        world = World(self.level)
        shot = aim(Vector2(90, 560))
        points = list(world.trajectory(shot))
        self.assertGreater(points[-1][0], 780)
        self.assertLess(points[-1][0], 822)
        world.launch(self.level.critters[0], shot)
        for point in points:
            for _ in range(settings.PREVIEW_INTERVAL):
                world.step()
            self.assertLess(Vector2(point).distance_to(world.ember_position), 1e-6)

    def test_ground_stops_roll_for_every_bird_and_size(self):
        for bird in Bird:
            for profile in CRITTERS.values():
                with self.subTest(bird=bird, profile=profile.name):
                    critter = profile()
                    world = World(Level(1, "Open ground", (critter,), (), ()))
                    world.launch(critter, aim(Vector2(80, 520), critter.radius), bird)
                    if bird == Bird.YELLOW:
                        self.assertTrue(world.use_ability())
                    for _ in range(settings.PHYSICS_HZ):
                        world.step()
                        if world.impacted:
                            break
                    self.assertEqual(world.landing_age, 0)
                    body = world.flyers[0].body
                    x = body.position.x
                    peak = 0
                    for age in range(settings.PHYSICS_HZ):
                        self.assertEqual(world.landing_age, age)
                        self.assertAlmostEqual(body.position.x, x)
                        self.assertAlmostEqual(body.angular_velocity, 0)
                        peak = max(peak, settings.GROUND_Y - body.position.y - critter.radius)
                        world.step()
                    self.assertTrue(world.still)
                    if bird == Bird.BLACK:
                        self.assertEqual(peak, 0)
                        self.assertTrue(world.bomb_pending)
                    else:
                        self.assertGreater(peak, 0)
                        self.assertLess(peak, critter.radius)
                        self.assertFalse(world.effects_pending)

    def test_tower_impact_does_not_count_as_landing(self):
        world = World(self.level)
        world.launch(self.level.critters[0], aim(Vector2(90, 560)), Bird.BLACK)
        for _ in range(settings.PHYSICS_HZ):
            world.step()
            if world.impacted:
                break
        self.assertTrue(world.impacted)
        self.assertIsNone(world.landing_age)
        self.assertFalse(world.effects_pending)

    def test_frame_catch_up_and_launch_boundary(self):
        session = Session(self.level)
        self.assertEqual(session.world.steps_due(4), 12)
        for ms, x, curled in [(0, 220, False), (500, 220, False),
                              (600, 125, False), (750, 125, True)]:
            session.update(PointerState(x, 520, True, curled, ms), 0)
        self.assertIsNone(session.world.ember_position)
        self.assertEqual(len(session.critters), 3)
        state = PointerState(125, 520, True, True, 760)
        session.update(state, 1/240)
        self.assertEqual(session.world.steps, 0)
        session.update(state, 1/240)
        self.assertEqual(session.world.steps, 1)
        self.assertEqual(len(session.critters), 2)
        self.assertIsNotNone(session.world.ember_position)

    def fire(self, session, x, y, fps=60):
        # Script only pointer samples, including the complete grab and aim.
        start = session.world.steps * 1000 / settings.PHYSICS_HZ
        for frame in range(fps * 10):
            ms = frame * 1000 / fps
            point = settings.SLING_ORIGIN if ms <= 500 else (x, y)
            state = PointerState(*point, True, ms >= 800, start + ms)
            session.update(state, 1 / fps)
            if ms >= 800 and (session.result != Result.PLAYING or session.sling.phase == Phase.IDLE):
                return
        self.fail("Shot did not finish")

    def test_first_fling_same_win_at_30_and_60_fps(self):
        results = []
        for fps in (30, 60):
            session = Session(self.level)
            self.fire(session, 90, 560, fps)
            self.assertEqual(session.result, Result.WON)
            self.assertEqual(len(session.critters), 2)
            results.append((session.world.steps, list(session.world.poses())))
        self.assertEqual(*results)

    def test_last_ember_can_win_or_lose(self):
        for last_shot, expected in [((90, 560), Result.WON), ((220, 620), Result.LOST)]:
            session = Session(self.level)
            for _ in range(2):
                self.fire(session, 220, 620)
                self.assertEqual(session.result, Result.PLAYING)
            self.fire(session, *last_shot)
            self.assertFalse(session.critters)
            self.assertEqual(session.result, expected)

    def test_leaving_world_spends_one_ember_and_reloads(self):
        session = Session(self.level)
        self.fire(session, 360, 520)
        self.assertEqual(session.result, Result.PLAYING)
        self.assertEqual(len(session.critters), 2)
        self.assertIsNone(session.world.ember_position)
        self.assertEqual(session.sling.phase, Phase.IDLE)
