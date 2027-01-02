"""Optional sound effects and menu music played through Pygame's mixer."""

from pathlib import Path
from time import monotonic_ns

import pygame

from game import settings

# Relative mix levels (scaled by settings.SOUND_VOLUME) so simultaneous breaks stay balanced.
LEVELS = {
    "click": 0.55,
    "grab": 0.60,
    "cancel": 0.50,
    "launch": 0.85,
    "bird_red": 0.80,
    "bird_chuck": 0.80,
    "bird_bomb": 0.80,
    "dash": 0.85,
    "trio": 0.80,
    "boulder": 0.85,
    "nova": 0.90,
    "impact": 0.60,
    "wood": 0.68,
    "glass": 0.62,
    "stone": 0.72,
    "metal": 0.68,
    "pig": 0.82,
    "win": 0.90,
    "lose": 0.82,
}


def _now_ms() -> int:
    return monotonic_ns() // 1_000_000


class Audio:
    """Load bundled WAV effects and loop main menu music safely when the mixer is active."""

    def __init__(self, directory: Path = settings.SOUNDS_DIR, log=lambda message: None,
                 clock=_now_ms, menu_music: Path = settings.MENU_MUSIC_PATH):
        self.directory = directory
        self.menu_music = menu_music
        self.log = log
        self._clock = clock
        self.muted = False
        self._sounds: dict[str, pygame.mixer.Sound] = {}
        self._loaded = False
        self._last_ms: dict[str, int] = {}
        self._music_wanted = False
        self._music_playing = False
        self._music_paused = False
        self._music_failed = False
        self._load_if_ready()

    @property
    def available(self) -> bool:
        self._load_if_ready()
        return bool(self._sounds)

    def _load_if_ready(self) -> None:
        if self._loaded or not pygame.mixer.get_init():
            return
        self._loaded = True
        try:
            if pygame.mixer.get_num_channels() < settings.SOUND_CHANNELS:
                pygame.mixer.set_num_channels(settings.SOUND_CHANNELS)
        except pygame.error:
            pass
        for name, gain in LEVELS.items():
            path = self.directory / f"{name}.wav"
            try:
                sound = pygame.mixer.Sound(str(path))
                sound.set_volume(max(0.0, min(1.0, gain * settings.SOUND_VOLUME)))
                self._sounds[name] = sound
            except (OSError, pygame.error) as error:
                self.log(f"Sound {name} could not be loaded: {error}")

    def play(self, name: str) -> bool:
        if self.muted or not pygame.mixer.get_init():
            return False
        self._load_if_ready()
        sound = self._sounds.get(name)
        if sound is None:
            return False
        now = self._clock()
        previous = self._last_ms.get(name)
        if previous is not None and now - previous < settings.SOUND_COOLDOWN_MS:
            return False
        self._last_ms[name] = now
        try:
            sound.play()
        except pygame.error as error:
            self.log(f"Sound {name} could not be played: {error}")
            return False
        return True

    def start_music(self) -> bool:
        self._music_wanted = True
        if self.muted or self._music_failed or not pygame.mixer.get_init():
            return False
        if self._music_playing and not self._music_paused and pygame.mixer.music.get_busy():
            return True
        if self._music_playing and self._music_paused:
            try:
                pygame.mixer.music.unpause()
                self._music_paused = False
                return True
            except pygame.error:
                self._music_playing = False
                self._music_paused = False
        try:
            pygame.mixer.music.load(str(self.menu_music))
            pygame.mixer.music.set_volume(max(0.0, min(1.0, settings.MENU_MUSIC_VOLUME)))
            pygame.mixer.music.play(-1)
        except (OSError, pygame.error) as error:
            self._music_failed = True
            self.log(f"Menu music could not be played: {error}")
            return False
        self._music_playing = True
        self._music_paused = False
        return True

    def stop_music(self) -> None:
        self._music_wanted = False
        self._music_playing = False
        self._music_paused = False
        if pygame.mixer.get_init():
            try:
                pygame.mixer.music.stop()
            except pygame.error:
                pass

    def pause_music(self) -> None:
        if self._music_playing and not self._music_paused and pygame.mixer.get_init():
            try:
                pygame.mixer.music.pause()
                self._music_paused = True
            except pygame.error:
                pass

    def resume_music(self) -> None:
        if self._music_wanted and not self.muted:
            self.start_music()

    def toggle_mute(self) -> bool:
        self.muted = not self.muted
        if self.muted:
            if pygame.mixer.get_init():
                try:
                    pygame.mixer.stop()
                except pygame.error:
                    pass
            self.pause_music()
        else:
            self.resume_music()
        return self.muted
