"""Best stars and score per level, kept outside the application folder."""

import json
import os
from pathlib import Path

from game import settings


def default_path() -> Path | None:
    local = os.environ.get("LOCALAPPDATA")
    return Path(local) / "Fingerfling" / "save.json" if local else None


class Progress:
    """Without a path, progress lasts only until the game closes."""

    def __init__(self, path: Path | None = None, log=lambda message: None):
        self.path = path
        self.log = log
        self.levels: dict[str, dict[str, int]] = {}
        if path is not None:
            self._load()

    def _load(self) -> None:
        try:
            levels = json.loads(self.path.read_text(encoding="utf-8"))["levels"]
            for key, entry in levels.items():
                stars, score = entry["stars"], entry["score"]
                if type(stars) is int and 1 <= stars <= 3 and type(score) is int and score >= 0:
                    self.levels[key] = {"stars": stars, "score": score}
        except FileNotFoundError:
            pass
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            self.levels = {}
            self.log(f"Starting fresh because save.json could not be read: {error!r}")
            try:  # Keep the damaged file for recovery instead of overwriting it.
                os.replace(self.path, self.path.with_suffix(".damaged.json"))
            except OSError:
                pass

    def record(self, key: str, stars: int, score: int) -> bool:
        """Keep the best of each value. Return whether the score is a new best."""
        old = self.levels.get(key, {"stars": 0, "score": -1})
        new = {"stars": max(old["stars"], stars), "score": max(old["score"], score)}
        if new != old:
            self.levels[key] = new
            self._save()
        return score > old["score"]

    def _save(self) -> None:
        if self.path is None:
            return
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            # Replace in one step so a crash cannot leave half a file.
            temporary = self.path.with_suffix(".tmp")
            temporary.write_text(json.dumps({"version": 1, "levels": self.levels}, indent=2),
                                 encoding="utf-8")
            os.replace(temporary, self.path)
        except OSError as error:
            self.log(f"Progress could not be saved: {error}")

    def stars(self, key: str) -> int:
        return self.levels.get(key, {}).get("stars", 0)

    def best(self, key: str) -> int:
        return self.levels.get(key, {}).get("score", 0)

    def unlocked(self, number: int) -> bool:
        return number == 1 or (number <= settings.CAMPAIGN_LEVELS
                               and self.stars(f"level_{number-1:02}") > 0)
