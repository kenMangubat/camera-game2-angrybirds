"""Buttons pressed by holding the pointer over them."""

from game import settings


class Dwell:
    """Trigger once each time the pointer is held over a control."""

    def __init__(self):
        self.hover = None
        self.started = 0
        self.used = False
        self.progress = 0
        self.waiting = False

    def wait_for_exit(self) -> None:
        """Ignore a control that appears under a pointer that is already resting."""
        self.hover = None
        self.progress = 0
        self.waiting = True

    def select(self, hover, timestamp_ms: int):
        if self.hover != hover:
            self.hover = hover
            self.started = timestamp_ms
            self.progress = 0
            self.used = self.waiting and hover is not None
        self.waiting = False
        if hover is None or self.used:
            return None
        self.progress = (timestamp_ms - self.started) / settings.RETRY_HOLD_MS
        if self.progress >= 1:
            self.used = True
            self.progress = 0
            return hover
        return None
