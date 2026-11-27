"""Typed, persisted GUI preferences with bounded values."""
from __future__ import annotations
from pathlib import Path
from types import MappingProxyType
from PySide6.QtCore import QByteArray, QObject, QSettings, Signal

DEFAULTS = MappingProxyType({"animation_ms": 250, "auto_delay": 250, "reduced_motion": False,
    "language": "en", "font_scale": "normal", "tooltips": True, "confirm_before_verdict": False,
    "presentation_default": False, "default_size": 3, "default_difficulty": "easy",
    "seed": "42", "latency_ms": 0, "theme": "system", "retro_effect": True})
BOUNDS = MappingProxyType({"animation_ms": (80, 1000), "auto_delay": (100, 2000),
                          "default_size": (3, 5), "latency_ms": (0, 30000)})

class SettingsStore(QObject):
    changed = Signal(str, object)

    def __init__(self, path: Path | None = None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._store = QSettings(str(path), QSettings.Format.IniFormat) if path else QSettings("CSC14003", "GriductiveSolver")

    def get(self, key: str, default: object = None) -> object:
        fallback = DEFAULTS.get(key, default)
        value = self._store.value(key, fallback)
        if isinstance(fallback, bool):
            return str(value).lower() in ("true", "1", "yes")
        if isinstance(fallback, int):
            try:
                number = int(value)
            except (ValueError, TypeError):
                number = fallback
            low, high = BOUNDS.get(key, (0, 2**31 - 1))
            return max(low, min(high, number))
        choices = {
            "language": ("en", "vi"),
            "font_scale": ("small", "normal", "large"),
            "default_difficulty": ("easy", "medium", "hard"),
            "theme": ("system", "light", "dark", "System", "Light", "Dark"),
        }
        if key in choices and value not in choices[key]:
            return fallback
        return value

    def set(self, key: str, value: object) -> None:
        self._store.setValue(key, value)
        normalized = self.get(key)
        self._store.setValue(key, normalized)
        self._store.sync()
        self.changed.emit(key, normalized)

    def reset(self) -> None:
        for key, value in DEFAULTS.items():
            self._store.setValue(key, value)
        self._store.sync()
        self.changed.emit("reset", None)

    def geometry(self) -> QByteArray:
        value = self._store.value("window/geometry", QByteArray())
        return value if isinstance(value, QByteArray) else QByteArray()

    def save_geometry(self, geometry: QByteArray) -> None:
        self._store.setValue("window/geometry", geometry)
        self._store.sync()

    def best_time(self, size: int) -> float | None:
        try:
            value = float(self._store.value(f"best/{size}", -1))
        except (ValueError, TypeError):
            return None
        return value if value >= 0 else None

    def record_best(self, size: int, seconds: float) -> None:
        previous = self.best_time(size)
        if previous is None or seconds < previous:
            self._store.setValue(f"best/{size}", seconds)
            self._store.sync()
