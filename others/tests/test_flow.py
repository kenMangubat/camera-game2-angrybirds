"""Play the whole game by finger, and check stars, saving and unlocking."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import pygame

from game import settings
from game.levels.loader import ABILITY_YARD, FIRST_LEVEL, TOWER, campaign_path, next_level
from game.levels.progress import Progress
from game.levels.session import Result
from game.ui import assets
from game.ui.flow import Game
from game.vision.pointer import PointerState


class FlowTests(unittest.TestCase):
    def setUp(self):
        pygame.font.init()
        self.addCleanup(pygame.font.quit)
        self.path = Path(self.enterContext(TemporaryDirectory())) / "Fingerfling" / "save.json"
        self.game = Game(Progress(self.path))
        self.ms = 0
        self.scenery = pygame.Surface(settings.RENDER_SIZE)
        self.screen = pygame.Surface(settings.WINDOW_SIZE, pygame.SRCALPHA)
        self.overlay = pygame.Surface(settings.RENDER_SIZE, pygame.SRCALPHA)

    def point(self, x, y, seconds, curled=False):
        for _ in range(round(seconds * 60)):
            self.ms += 1000 / 60
            self.game.update(PointerState(x, y, True, curled, self.ms), 1/60)

    def press(self, point):
        self.point(640, 20, .1)  # Leave the previous control first.
        self.point(*point, 1.1)
        self.game.draw(self.scenery, self.screen)
        self.game.draw_hud(self.overlay)

    def fire(self, x, y):
        self.point(*settings.SLING_ORIGIN, .6)
        self.point(x, y, .3)
        self.point(x, y, 4, curled=True)

    def test_whole_game_by_finger(self):
        game = self.game
        self.press(game.menu.help.center)
        self.assertIs(game.scene, game.help)
        self.press(settings.PAUSE_CENTER)
        self.assertIs(game.scene, game.menu)
        self.press(game.menu.play.center)
        self.assertIs(game.scene, game.select)
        self.press(game.select.cards[1].center)  # Level 2 cannot be opened yet.
        self.assertIs(game.scene, game.select)
        self.press(game.select.cards[0].center)
        self.assertIs(game.scene, game.play)
        self.assertEqual(game.play.key, "level_01")
        self.fire(90, 560)
        self.assertEqual(game.play.session.result, Result.WON)
        self.assertEqual(game.progress.stars("level_01"), 3)
        self.press(game.play.hud.retry.center)
        self.assertEqual(game.play.session.result, Result.PLAYING)
        self.press(settings.PAUSE_CENTER)
        self.assertTrue(game.play.hud.paused)
        self.press(game.play.hud.levels.center)
        self.assertIs(game.scene, game.select)
        for path, _, rect in game.select.practice:
            self.press(rect.center)
            self.assertEqual(game.play.key, path.stem)
            self.assertFalse(game.play.hud.paused)
            self.press(settings.PAUSE_CENTER)
            self.press(game.play.hud.levels.center)
        self.press(settings.PAUSE_CENTER)
        self.assertFalse(game.quit)
        self.press(game.menu.quit.center)
        self.assertTrue(game.quit)
        self.assertEqual(Progress(self.path).stars("level_01"), 3)

    def test_resting_finger_does_not_press_the_next_screen(self):
        self.point(*self.game.menu.play.center, 1.1)
        self.assertIs(self.game.scene, self.game.select)
        self.point(*self.game.select.cards[2].center, .1)
        self.game._show(self.game.menu)
        self.point(*self.game.menu.quit.center, 3)
        self.assertFalse(self.game.quit)

    def test_next_level_keeps_the_first_fling_birds(self):
        game = self.game
        game._open(FIRST_LEVEL)
        game.draw(self.scenery, self.screen)
        # The loaded bird and the first two reserves occupy the same positions.
        lineup = self.screen.subsurface((99, 480, 160, 170))
        original = pygame.image.tobytes(lineup, "RGBA")
        self.fire(90, 560)
        self.press(game.play.hud.primary.center)
        self.assertEqual(game.play.key, "level_02")
        self.assertEqual(pygame.image.tobytes(lineup, "RGBA"), original)

    def test_every_level_uses_the_same_sprite_sheet(self):
        atlas = assets.characters()
        paths = [campaign_path(i) for i in range(1, settings.CAMPAIGN_LEVELS + 1)]
        for path in [*paths, TOWER, ABILITY_YARD]:
            with self.subTest(level=path.stem):
                self.game._open(path)
                self.game.draw(self.scenery, self.screen)
                play = self.game.play
                for i, pig in enumerate(play.level.clunkers):
                    size = round(pig.radius * 2)
                    expected = pygame.transform.smoothscale(atlas[3 + i % 3], (size, size))
                    rect = expected.get_rect(center=(pig.x, pig.y))
                    actual = self.screen.subsurface(rect)
                    self.assertEqual(pygame.image.tobytes(actual, "RGBA"),
                                     pygame.image.tobytes(expected, "RGBA"), f"pig {i}")
                for i, critter in enumerate(play.level.critters):
                    width = round((44, 46, 39)[i % 3] * critter.radius / settings.EMBER_RADIUS)
                    expected = assets.fit(atlas[i % 3], width)
                    self.screen.fill((0, 0, 0, 0))
                    play._bird(self.screen, i, (500, 300))
                    actual = self.screen.subsurface(self.screen.get_bounding_rect())
                    expected = expected.subsurface(expected.get_bounding_rect())
                    self.assertEqual(pygame.image.tobytes(actual, "RGBA"),
                                     pygame.image.tobytes(expected, "RGBA"), f"bird {i}")

    def test_win_is_saved_when_left_early(self):
        self.game._open(FIRST_LEVEL)
        self.point(*settings.SLING_ORIGIN, .6)
        self.point(90, 560, .3)
        while self.game.play.session.result == Result.PLAYING:
            self.point(90, 560, 1/60, curled=True)
        self.assertFalse(self.game.play.session.finished)
        self.game.restart()
        self.assertEqual(self.game.progress.stars("level_01"), 3)

    def test_stars_follow_critters_left(self):
        self.game._open(FIRST_LEVEL)
        session = self.game.play.session
        self.assertEqual(session.stars, 0)
        session.result = Result.WON
        for left, stars in ((2, 3), (1, 2), (0, 1)):
            while len(session.critters) > left:
                session.critters.pop()
            self.assertEqual(session.stars, stars)


class ProgressTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / "new folder" / "save.json"

    def test_keeps_best_values_and_unlocks_in_order(self):
        progress = Progress(self.path)
        self.assertTrue(progress.unlocked(1))
        self.assertFalse(progress.unlocked(2))
        self.assertTrue(progress.record("level_01", 2, 1500))
        self.assertFalse(progress.record("level_01", 3, 900))
        loaded = Progress(self.path)
        self.assertEqual(loaded.levels, {"level_01": {"stars": 3, "score": 1500}})
        self.assertTrue(loaded.unlocked(2))
        self.assertFalse(loaded.unlocked(3))

    def test_damaged_saves_start_fresh_and_are_kept(self):
        self.path.parent.mkdir()
        for content in ("{broken", "[]", '{"levels": 4}', '{"levels": {"level_01": 7}}'):
            with self.subTest(content=content):
                self.path.write_text(content, encoding="utf-8")
                messages = []
                self.assertEqual(Progress(self.path, messages.append).levels, {})
                self.assertEqual(len(messages), 1)
                copy = self.path.with_suffix(".damaged.json")
                self.assertEqual(copy.read_text(encoding="utf-8"), content)
        self.path.write_text(json.dumps({"levels": {
            "level_01": {"stars": 9, "score": 5}, "level_02": {"stars": 1, "score": 5}}}))
        self.assertEqual(list(Progress(self.path).levels), ["level_02"])

    def test_unwritable_save_does_not_stop_the_game(self):
        messages = []
        progress = Progress(self.path, messages.append)
        with patch("game.levels.progress.os.replace", side_effect=PermissionError("denied")):
            progress.record("level_01", 1, 10)
        self.assertEqual(progress.stars("level_01"), 1)
        self.assertIn("denied", messages[0])

    def test_only_existing_campaign_levels_follow(self):
        self.assertIsNone(next_level(TOWER))
        following = next_level(FIRST_LEVEL)
        self.assertEqual(following, campaign_path(2) if campaign_path(2).is_file() else None)
