"""Optional sound effects played through Pygame's mixer, safe when muted or headless."""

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
    "dash": 0.85,
    "trio": 0.80,
    "boulder": 0.85,
    "nova": 0.90,
    "impact": 0.60,
    "wood": 0.68,
    "glass": 0.62,
    "metal": 0.68,
    "pig": 0.82,
    "win": 0.90,
    "lose": 0.82,
}


def _now_ms() -> int:
    return monotonic_ns() // 1_000_000


class Audio:
    """Load bundled WAV effects when Pygame's mixer is active and throttle rapid repeats."""

    def __init__(self, directory: Path = settings.SOUNDS_DIR, log=lambda message: None,
                 clock=_now_ms):
        self.directory = directory
        self.log = log
        self._clock = clock
        self.muted = False
        self._sounds: dict[str, pygame.mixer.Sound] = {}
        self._loaded = False
        self._last_ms: dict[str, int] = {}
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

    def toggle_mute(self) -> bool:
        self.muted = not self.muted
        if self.muted and pygame.mixer.get_init():
            try:
                pygame.mixer.stop()
            except pygame.error:
                pass
        return self.muted
