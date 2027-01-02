"""Move between the menu, level select and play scenes."""

from pathlib import Path

from game.audio import Audio
from game.levels.progress import Progress
from game.ui.menus import Help, LevelSelect, Menu
from game.ui.scenes import PlayScene


class Game:
    def __init__(self, progress: Progress | None = None, audio: Audio | None = None):
        self.progress = progress or Progress()
        self.audio = audio or Audio()
        self.play = PlayScene(progress=self.progress, audio=self.audio)
        self.menu = Menu()
        self.help = Help()
        self.select = LevelSelect(self.progress)
        self.scene = self.menu
        self.quit = False
        self.audio.start_music()

    def _wait_for_exit(self) -> None:
        # Do not press a button that appears under a resting finger.
        controls = self.play.hud if self.scene is self.play else self.scene.dwell
        controls.wait_for_exit()

    def _show(self, scene) -> None:
        self.scene = scene
        self._wait_for_exit()
        if scene is self.menu:
            self.audio.start_music()
        else:
            self.audio.stop_music()

    def _open(self, path: Path) -> None:
        self.play.open(path)
        self._show(self.play)

    def update(self, state, seconds: float) -> None:
        from_play = self.scene is self.play
        action = self.scene.update(state, seconds)
        if action is None:
            return
        if not from_play:
            self.audio.play("click")
        if isinstance(action, Path):
            self._open(action)
        elif action == "next":
            self._open(self.play.next_path)
        elif action in ("play", "levels"):
            self._show(self.select)
        elif action == "help":
            self._show(self.help)
        elif action == "back":
            self._show(self.menu)
        elif action == "quit":
            self.audio.stop_music()
            self.quit = True

    @property
    def modal(self) -> bool:
        return self.scene.modal

    def restart(self) -> None:
        if self.scene is self.play:
            self.play.restart()

    def pause(self) -> None:
        if self.scene is self.play:
            self.play.pause()
        self._wait_for_exit()

    def change_input(self) -> None:
        self.scene.change_input()

    def draw(self, scenery, screen, backdrop=None) -> None:
        if self.scene is self.play:
            self.play.draw(scenery, screen, backdrop)
        else:
            picture = self.scene.artwork or backdrop or self.play.background
            scenery.blit(picture, (0, 0))
            screen.fill((0, 0, 0, 0))

    def draw_hud(self, overlay) -> None:
        self.scene.draw_hud(overlay)
