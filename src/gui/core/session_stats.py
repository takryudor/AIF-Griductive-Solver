"""A pausable monotonic session clock and independent interaction counters."""
from __future__ import annotations
import time
from PySide6.QtCore import QObject, QTimer, Signal

class SessionStats(QObject):
    changed = Signal(dict)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.moves = self.rejected = self.hints = 0
        self._elapsed = 0.0
        self._started: float | None = None
        self._timer = QTimer(self)
        self._timer.setInterval(250)
        self._timer.timeout.connect(self.publish)

    @property
    def elapsed(self) -> float:
        return self._elapsed + (time.monotonic() - self._started if self._started is not None else 0)

    @property
    def paused(self) -> bool:
        return self._started is None

    def start(self) -> None:
        self.moves = self.rejected = self.hints = 0
        self._elapsed = 0.0
        self._started = time.monotonic()
        self._timer.start()
        self.publish()

    def pause(self) -> None:
        if self._started is not None:
            self._elapsed += time.monotonic() - self._started
            self._started = None
        self._timer.stop()
        self.publish()

    def resume(self) -> None:
        if self._started is None:
            self._started = time.monotonic()
        self._timer.start()
        self.publish()

    def verdict(self, accepted: bool) -> None:
        self.moves += 1
        self.rejected += int(not accepted)
        self.publish()

    def hint(self) -> None:
        self.hints += 1
        self.publish()

    def snapshot(self) -> dict[str, object]:
        elapsed = self.elapsed
        seconds = int(elapsed)
        return {"moves": self.moves, "rejected": self.rejected, "hints": self.hints,
                "elapsed": elapsed, "time": f"{seconds // 60:02d}:{seconds % 60:02d}"}

    def publish(self) -> None:
        self.changed.emit(self.snapshot())
