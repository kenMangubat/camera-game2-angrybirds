"""Check Milestone 7 sound assets, audio playback, mute/cooldown, and icon specs."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import wave

from PIL import Image
import pygame

from game import app, settings
from game.audio import LEVELS, Audio
from game.entities.blocks import Glass, Metal
from game.entities.clunkers import Clunker
from game.entities.critters import CRITTERS
from game.entities.slingshot import Phase
from game.levels.loader import ABILITY_YARD, FIRST_LEVEL, Level
from game.levels.progress import Progress
from game.levels.session import Result, Session
from game.ui.flow import Game
from game.ui.scenes import PlayScene
from game.vision.hand_tracker import CameraStatus, HandTracker
from game.vision.pointer import PointerState


class SpyAudio(Audio):
    """Record sound triggers without touching an audio device."""

    def __init__(self):
        self.events: list[str] = []
        self.muted = False
        self.music_active = False

    def play(self, name: str) -> bool:
        if self.muted:
            return False
        self.events.append(name)
        return True

    def start_music(self) -> bool:
        self.music_active = True
        return True

    def stop_music(self) -> None:
        self.music_active = False


class FakeTracker(HandTracker):
    def start(self):
        pass

    def snapshot(self):
        return PointerState(0, 0, False, False, 0), CameraStatus(0, (1920, 1080)), None


class AudioUnitTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy"))

    def _with_mixer(self):
        pygame.mixer.init()
        self.addCleanup(pygame.mixer.quit)

    def test_all_sound_files_exist_and_load_with_dummy_mixer(self):
        self._with_mixer()
        audio = Audio()
        self.assertTrue(audio.available)
        for name in LEVELS:
            path = settings.SOUNDS_DIR / f"{name}.wav"
            self.assertTrue(path.is_file(), f"Missing {path}")
            with wave.open(str(path), "rb") as wav:
                self.assertEqual(wav.getnchannels(), 1)
                self.assertEqual(wav.getsampwidth(), 2)
                self.assertEqual(wav.getframerate(), 44100)
                self.assertGreater(wav.getnframes(), 0)
            self.assertTrue(audio.play(name), f"Failed to play {name}")

    def test_cooldown_throttles_rapid_repeats_and_mute_silences(self):
        self._with_mixer()
        now = [1000]
        audio = Audio(clock=lambda: now[0])
        self.assertTrue(audio.play("wood"))
        now[0] += settings.SOUND_COOLDOWN_MS - 1
        self.assertFalse(audio.play("wood"))
        self.assertTrue(audio.play("glass"))
        now[0] += 1
        self.assertTrue(audio.play("wood"))

        with patch.object(pygame.mixer, "stop") as stop:
            self.assertTrue(audio.toggle_mute())
            stop.assert_called_once_with()
        now[0] += 1000
        self.assertFalse(audio.play("pig"))
        self.assertFalse(audio.toggle_mute())
        self.assertTrue(audio.play("pig"))

    def test_headless_and_missing_files_degrade_silently(self):
        if pygame.mixer.get_init():
            pygame.mixer.quit()
        audio = Audio()
        self.assertFalse(audio.available)
        self.assertFalse(audio.play("launch"))

        self._with_mixer()
        messages = []
        empty = Path(self.enterContext(TemporaryDirectory()))
        missing = Audio(directory=empty, log=messages.append, menu_music=empty / "missing.mp3")
        self.assertFalse(missing.available)
        self.assertFalse(missing.play("launch"))
        self.assertFalse(missing.start_music())
        self.assertEqual(len(messages), len(LEVELS) + 1)

    def test_menu_music_plays_mutes_and_stops(self):
        self.assertTrue(settings.MENU_MUSIC_PATH.is_file())
        self._with_mixer()
        audio = Audio()
        self.assertTrue(audio.start_music())
        self.assertTrue(pygame.mixer.music.get_busy())
        with patch.object(pygame.mixer.music, "pause", wraps=pygame.mixer.music.pause) as pause, \
             patch.object(pygame.mixer.music, "unpause", wraps=pygame.mixer.music.unpause) as unpause:
            self.assertTrue(audio.toggle_mute())
            pause.assert_called_once_with()
            self.assertFalse(audio.toggle_mute())
            unpause.assert_called_once_with()
        audio.stop_music()
        self.assertFalse(pygame.mixer.music.get_busy())


class AudioIntegrationTests(unittest.TestCase):
    def setUp(self):
        pygame.font.init()
        self.addCleanup(pygame.font.quit)
        self.path = Path(self.enterContext(TemporaryDirectory())) / "save.json"

    def test_menu_grab_cancel_launch_break_and_win_sounds(self):
        audio = SpyAudio()
        game = Game(Progress(self.path), audio)
        ms = 0

        def point(x, y, seconds, curled=False):
            nonlocal ms
            for _ in range(round(seconds * 60)):
                ms += 1000 / 60
                game.update(PointerState(x, y, True, curled, ms), 1/60)

        # Navigate menu -> level select -> First Fling.
        self.assertTrue(audio.music_active)
        point(*game.menu.help.center, 1.1)
        self.assertFalse(audio.music_active)
        point(640, 20, .1)
        point(*settings.PAUSE_CENTER, 1.1)
        self.assertTrue(audio.music_active)
        point(640, 20, .1)
        point(*game.menu.play.center, 1.1)
        self.assertFalse(audio.music_active)
        point(640, 20, .1)
        point(*game.select.cards[0].center, 1.1)
        self.assertFalse(audio.music_active)
        self.assertEqual(audio.events.count("click"), 4)

        # Grab then lose hand -> cancel without launch.
        point(*settings.SLING_ORIGIN, .6)
        self.assertIn("grab", audio.events)
        ms += 1000 / 60
        game.update(PointerState(0, 0, False, False, ms), 1/60)
        self.assertIn("cancel", audio.events)
        self.assertNotIn("launch", audio.events)

        # Winning shot on First Fling.
        point(*settings.SLING_ORIGIN, .6)
        point(90, 560, .3)
        point(90, 560, 4.0, curled=True)
        self.assertEqual(game.play.session.result, Result.WON)
        self.assertEqual(audio.events.count("launch"), 1)
        self.assertIn("wood", audio.events)
        self.assertIn("pig", audio.events)
        self.assertEqual(audio.events.count("win"), 1)

    def test_impact_and_lose_sounds(self):
        audio = SpyAudio()
        scene = PlayScene(FIRST_LEVEL, Progress(self.path), audio)
        ms = 0
        for _ in range(3):
            for _ in range(40):
                ms += 1000 / 60
                scene.update(PointerState(*settings.SLING_ORIGIN, True, False, ms), 1/60)
            for _ in range(20):
                ms += 1000 / 60
                scene.update(PointerState(180, 520, True, False, ms), 1/60)
            for _ in range(480):
                ms += 1000 / 60
                scene.update(PointerState(180, 520, True, True, ms), 1/60)
                if scene.session.result != Result.PLAYING or scene.session.sling.phase == Phase.IDLE:
                    break
        self.assertEqual(scene.session.result, Result.LOST)
        self.assertEqual(audio.events.count("impact"), 3)
        self.assertEqual(audio.events.count("nova"), 1)
        self.assertLess(audio.events.index("nova"), audio.events.index("lose"))
        self.assertEqual(audio.events.count("lose"), 1)

    def test_power_sounds_follow_bird_colors_and_glass_metal_breaks_play(self):
        audio = SpyAudio()
        scene = PlayScene(ABILITY_YARD, Progress(self.path), audio)
        # Ability Yard repeats red, yellow, black over five different profiles.
        ms = 0
        for expected in ([], ["dash"], ["nova"], [], ["dash"]):
            audio.events.clear()
            for _ in range(36):
                ms += 1000 / 60
                scene.update(PointerState(*settings.SLING_ORIGIN, True, False, ms), 1/60)
            for _ in range(18):
                ms += 1000 / 60
                scene.update(PointerState(100, 560, True, False, ms), 1/60)
            for _ in range(6):
                ms += 1000 / 60
                scene.update(PointerState(100, 560, True, True, ms), 1/60)
            for _ in range(6):
                ms += 1000 / 60
                scene.update(PointerState(100, 560, True, False, ms), 1/60)
            for _ in range(3):
                ms += 1000 / 60
                scene.update(PointerState(100, 560, True, False, ms, palm_open=True), 1/60)
            powers = [e for e in audio.events if e in ("dash", "trio", "boulder", "nova")]
            self.assertEqual(powers, expected)
            # Clear flight cleanly to advance to the next critter.
            scene.session.world.clear_flyers()
            scene.session.sling._reset()

        # Verify glass and metal break sounds directly through PlayScene.update().
        level = Level(1, "Mats", (CRITTERS["ember"](),),
                      (Glass(600, 620, 20, 40, 0, "ice"), Metal(700, 620, 20, 40, 0, "metal")),
                      (Clunker(1100, 620, 20),))
        scene.level = level
        scene.session = Session(level)
        for _ in range(settings.DAMAGE_DELAY_STEPS):
            scene.session.world.step()
        for shape in list(scene.session.world.targets):
            if not isinstance(scene.session.world.targets[shape], Clunker):
                scene.session.world.damage.hurt(shape, 500)
        scene.update(PointerState(0, 0, False, False, 10000), 1/60)
        self.assertIn("glass", audio.events)
        self.assertIn("metal", audio.events)

    def test_app_m_key_toggles_mute_and_logs_audio(self):
        local = self.enterContext(TemporaryDirectory())
        log = Path(local) / "Fingerfling" / "game.log"
        events = [[pygame.event.Event(pygame.KEYDOWN, key=pygame.K_m)],
                  [pygame.event.Event(pygame.QUIT)]]
        with (
            patch.dict(os.environ, LOCALAPPDATA=local, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy"),
            patch.object(app.ctypes, "windll", create=True),
            patch.object(app.sys, "platform", "win32"),
            patch.object(pygame.event, "get", side_effect=events),
            patch.object(Audio, "toggle_mute", autospec=True, side_effect=Audio.toggle_mute) as mute,
        ):
            self.assertEqual(app.run(FakeTracker()), 0)
        mute.assert_called_once()
        self.assertIn("audio=on", log.read_text(encoding="utf-8"))

    def test_icon_assets_match_release_requirements(self):
        with Image.open(settings.ICON_PATH) as png:
            self.assertEqual(png.size, (256, 256))
            self.assertEqual(png.mode, "RGBA")
        with Image.open(settings.ICON_PATH.with_suffix(".ico")) as ico:
            required = {(s, s) for s in (16, 24, 32, 48, 64, 128, 256)}
            self.assertTrue(required.issubset(set(ico.info.get("sizes", ()))))
