"""Show controller-provided outcomes with text and semantic borders."""
from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from src.gui.core.strings import UI
from src.gui.theme.theme import FAST_MS, FONT_SCALES, MIN_TEXT, THEME, ui_font

from .motion import SurfaceFade
from .raised_surface import RaisedPanel


class StatusBanner(RaisedPanel):
    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        settings: Any = None,
        depth: int | None = None,
    ) -> None:
        super().__init__(parent, level="flat" if depth == 0 else "panel", kind="input")
        self.settings = settings
        self.setObjectName("statusBanner")
        self._fade = SurfaceFade(self, settings, FAST_MS)
        layout = QVBoxLayout(self)
        self.set_face_margins(12, 8, 12, 8)
        layout.setSpacing(4)
        self.title_label = QLabel(self)
        self.title_label.setObjectName("bannerTitle")
        self.title_label.setFont(ui_font("mono", self._title_px(), True))
        self.message_label = QLabel(self)
        self.message_label.setWordWrap(True)
        layout.addWidget(self.title_label)
        layout.addWidget(self.message_label)
        self.outcome = "info"
        self.show_status("info", UI.ready)

    def show_status(self, outcome: str, message: str) -> None:
        if (self.outcome, self.message_label.text()) == (outcome, message):
            return
        self.outcome = outcome
        self.title_label.setText(UI.investigation.upper() if outcome.lower() == "info" else UI.outcome(outcome))
        self.message_label.setText(message)
        self.message_label.setToolTip(message)
        self.update_theme()
        self._fade.show(.7)

    def _title_px(self) -> int:
        key = str(self.settings.get("font_scale", "normal")).lower() if self.settings is not None else "normal"
        return round(MIN_TEXT * FONT_SCALES.get(key, 1.0))

    def update_theme(self) -> None:
        self._fade.finish()
        _, text = THEME.banner(self.outcome)
        px = self._title_px()
        self.title_label.setFont(ui_font("mono", px, True))
        self.setStyleSheet(
            f"QLabel {{color:{text};}}"
            f"QLabel#bannerTitle {{font-size:{px}px;font-weight:700;}}"
        )
        self.update()

    def surface_colors(self) -> tuple[str, str]:
        fill, _ = THEME.banner(self.outcome)
        return fill, THEME.banner_border(self.outcome)

    def hideEvent(self, event) -> None:
        self._fade.finish()
        super().hideEvent(event)
