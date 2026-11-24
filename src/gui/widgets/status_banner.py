"""Show controller-provided outcomes with text and semantic borders."""
from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from src.gui.core.strings import UI
from src.gui.theme.theme import FAST_MS, INPUT_RADIUS, PANEL_DEPTH, THEME, ui_font

from .motion import SurfaceFade
from .raised_surface import RaisedPanel


class StatusBanner(RaisedPanel):
    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        settings: Any = None,
        depth: int = PANEL_DEPTH,
    ) -> None:
        super().__init__(parent, depth=depth, radius=INPUT_RADIUS)
        self.setObjectName("statusBanner")
        self._fade = SurfaceFade(self, settings, FAST_MS)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8 + depth)
        layout.setSpacing(4)
        self.title_label = QLabel(self)
        self.title_label.setObjectName("bannerTitle")
        self.title_label.setFont(ui_font("mono", 11, True))
        self.message_label = QLabel(self)
        self.message_label.setWordWrap(True)
        layout.addWidget(self.title_label)
        layout.addWidget(self.message_label)
        self.outcome = "info"
        self.show_status("info", UI.ready)

    def show_status(self, outcome: str, message: str) -> None:
        changed = (self.outcome, self.message_label.text()) != (outcome, message)
        self.outcome = outcome
        self.title_label.setText(UI.investigation.upper() if outcome.lower() == "info" else outcome)
        self.message_label.setText(message)
        self.message_label.setToolTip(message)
        self.update_theme()
        if changed:
            self._fade.show(.7)

    def update_theme(self) -> None:
        self._fade.finish()
        _, text = THEME.banner(self.outcome)
        self.setStyleSheet(
            f"QLabel {{color:{text};}}"
            "QLabel#bannerTitle {font-size:11px;font-weight:700;}"
        )
        self.update()

    def surface_colors(self) -> tuple[str, str]:
        fill, _ = THEME.banner(self.outcome)
        return fill, THEME.banner_border(self.outcome)

    def hideEvent(self, event) -> None:
        self._fade.finish()
        super().hideEvent(event)
