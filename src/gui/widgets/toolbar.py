"""Investigation header, vertical tool rail, and segmented stats panel."""
from __future__ import annotations

from typing import Any

from PySide6.QtCore import QEvent, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics, QPaintEvent, QPainter, QPen
from PySide6.QtWidgets import (
    QBoxLayout, QFrame, QHBoxLayout, QLabel, QSizePolicy, QSlider, QSpinBox, QVBoxLayout, QWidget,
)

from src.gui.core.models import PublicState
from src.gui.core.strings import UI
from src.gui.theme.theme import PANEL_DEPTH, SPACING, THEME, ui_font
from .line_icons import line_icon
from .panel_header import PanelHeader
from .raised_surface import RaisedButton, RaisedPanel


class _PuzzleTitle(QLabel):
    """Elide using the actual label width, including after a font change."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.full_text = ""
        self.setObjectName("gameTitle")
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setMinimumWidth(80)

    def set_title(self, value: str) -> None:
        self.full_text = value
        self.setAccessibleName(value)
        self._elide()

    def _elide(self) -> None:
        text = QFontMetrics(self.font()).elidedText(
            self.full_text, Qt.TextElideMode.ElideRight, self.contentsRect().width()
        )
        self.setText(text)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._elide()

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.FontChange:
            self._elide()


class SegmentedProgressBar(QWidget):
    """N-segment progress bar where each cell on the board owns one discrete tile."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._minimum = 0
        self._maximum = 9
        self._value = 0
        self.setMinimumSize(64, 12)
        self.setMaximumHeight(12)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def setRange(self, minimum: int, maximum: int) -> None:
        self._minimum = minimum
        self._maximum = max(minimum, maximum)
        self._value = max(self._minimum, min(self._value, self._maximum))
        self.update()

    def setValue(self, value: int) -> None:
        clamped = max(self._minimum, min(int(value), self._maximum))
        if clamped != self._value:
            self._value = clamped
            self.update()

    def value(self) -> int:
        return self._value

    def maximum(self) -> int:
        return self._maximum

    def segment_count(self) -> int:
        return max(1, self._maximum - self._minimum)

    def segment_rects(self) -> list[QRectF]:
        count = self.segment_count()
        width = max(1.0, float(self.width()) - 1.0)
        height = max(2.0, float(self.height()) - 2.0)
        gap = 3.0 if count <= 16 else (2.0 if count <= 25 else 1.0)
        total_gap = gap * (count - 1)
        if width <= total_gap + count:
            gap = 0.5
            total_gap = gap * (count - 1)
        seg_w = max(1.0, (width - total_gap) / count)
        return [
            QRectF(0.5 + index * (seg_w + gap), 1.0, seg_w, height)
            for index in range(count)
        ]

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        filled = max(0, self._value - self._minimum)
        filled_brush = QColor(THEME.progress_fill)
        empty_brush = QColor(THEME.progress_track)
        empty_pen = QPen(QColor(THEME.border_subtle), 1.0)
        for index, rect in enumerate(self.segment_rects()):
            radius = min(2.5, rect.width() / 2.0, rect.height() / 2.0)
            if index < filled:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(filled_brush)
            else:
                painter.setPen(empty_pen)
                painter.setBrush(empty_brush)
            painter.drawRoundedRect(rect, radius, radius)


class ToolbarWidget(RaisedPanel):
    """Expose action buttons without coupling commands to a controller."""

    speed_changed = Signal(int)

    def __init__(self, settings: Any, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.settings = settings
        self.buttons: dict[str, RaisedButton] = {}
        self._terminal = False
        self._busy = False
        self._running = False
        self._vertical_rail = True
        self.setObjectName("gameToolbar")
        self.rail_panel = RaisedPanel(parent or self)
        self.rail_panel.setObjectName("toolRail")
        self.actions_panel = RaisedPanel(parent or self)
        self.actions_panel.setObjectName("gameActions")
        self._build_header()
        self._build_rail()
        self._build_stats_panel()
        self.apply_settings()
        self.update_stats({})

    def _metadata(self, title: str = "", role: str = "metaLabel", parent: QWidget | None = None) -> QLabel:
        label = QLabel(title.upper(), parent or self)
        label.setObjectName(role)
        label.setFont(ui_font("mono", 11))
        return label

    def _button(
        self,
        key: str,
        title: str,
        *,
        primary: bool = False,
        icon_only: bool = False,
        parent: QWidget | None = None,
    ) -> RaisedButton:
        button = RaisedButton("" if icon_only else title, parent or self, settings=self.settings)
        button.setAccessibleName(title)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setIconSize(QSize(16, 16))
        button.setProperty("role", "primary" if primary else "secondary")
        if icon_only:
            button.setProperty("compact", True)
        self.buttons[key] = button
        return button

    def _build_header(self) -> None:
        row = QHBoxLayout(self)
        row.setContentsMargins(SPACING[3], SPACING[1], SPACING[3], SPACING[1] + PANEL_DEPTH)
        row.setSpacing(SPACING[1])
        row.addWidget(self._button("menu", UI.menu))
        row.addSpacing(SPACING[1])
        self.puzzle_label = _PuzzleTitle(self)
        self.size_badge = self._metadata()
        self.timer_label = self._metadata("00:00", "gameTimer")
        self.timer_label.setAccessibleName(UI.elapsed_time)
        row.addWidget(self.puzzle_label, 1)
        row.addWidget(self.size_badge)
        row.addSpacing(SPACING[3])
        row.addWidget(self.timer_label)
        row.addSpacing(SPACING[3])
        row.addWidget(self._button("load", UI.load_puzzle, icon_only=True))
        self.theme_button = self._button("theme", UI.toggle_theme, icon_only=True)
        row.addWidget(self.theme_button)

    def _build_rail(self) -> None:
        self._rail_layout = QBoxLayout(QBoxLayout.Direction.TopToBottom, self.rail_panel)
        self._rail_layout.setContentsMargins(SPACING[1], SPACING[2], SPACING[1], SPACING[2] + PANEL_DEPTH)
        self._rail_layout.setSpacing(SPACING[1])

        hint = self._button("hint", UI.hint, primary=True, icon_only=True, parent=self.rail_panel)
        step = self._button("step", UI.step, icon_only=True, parent=self.rail_panel)
        self.auto_button = self._button("auto", UI.auto_solve, icon_only=True, parent=self.rail_panel)
        self.auto_button.setCheckable(True)
        self.auto_button.setProperty("role", "auto")
        restart = self._button("restart", UI.restart, icon_only=True, parent=self.rail_panel)

        self._rail_divider = QFrame(self.rail_panel)
        self._rail_divider.setObjectName("panelDivider")
        self._rail_divider.setFixedSize(26, 1)
        self.rail_panel.setFixedWidth(60)
        self.rail_panel.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)

        for button in (hint, step, self.auto_button, restart):
            button.setFixedSize(44, 40)

        self._rail_layout.addWidget(hint, alignment=Qt.AlignmentFlag.AlignCenter)
        self._rail_layout.addWidget(step, alignment=Qt.AlignmentFlag.AlignCenter)
        self._rail_layout.addWidget(self.auto_button, alignment=Qt.AlignmentFlag.AlignCenter)
        self._rail_layout.addWidget(self._rail_divider, alignment=Qt.AlignmentFlag.AlignCenter)
        self._rail_layout.addWidget(restart, alignment=Qt.AlignmentFlag.AlignCenter)
        self._rail_layout.addStretch(1)

    def _build_stats_panel(self) -> None:
        layout = QVBoxLayout(self.actions_panel)
        layout.setContentsMargins(SPACING[2], SPACING[1], SPACING[2], SPACING[1] + PANEL_DEPTH)
        layout.setSpacing(SPACING[1])

        self.stats_header = PanelHeader("Investigation Stats", self.actions_panel)
        self._inline_rail = QHBoxLayout()
        self._inline_rail.setContentsMargins(0, 0, 0, 0)
        self._inline_rail.setSpacing(SPACING[0])
        # Insert inline compact rail container at the left of the stats header row.
        header_row = self.stats_header.layout().itemAt(0).layout()
        header_row.insertLayout(0, self._inline_rail)
        self._build_delay(self.stats_header)
        layout.addWidget(self.stats_header)

        status = QHBoxLayout()
        status.setSpacing(SPACING[1])
        self.solved_label = self._metadata(UI.solved.format(count=0, total=0), parent=self.actions_panel)
        self.progress = SegmentedProgressBar(self.actions_panel)
        self.progress.setAccessibleName(UI.solved_cards)

        self.stat_chips: dict[str, QLabel] = {}
        for key, label in (("moves", "MOVES 0"), ("rejected", "REJECTED 0"), ("hints", "HINTS 0")):
            chip = QLabel(label, self.actions_panel)
            chip.setObjectName("statChip")
            chip.setFont(ui_font("mono", 11))
            chip.setTextFormat(Qt.TextFormat.PlainText)
            self.stat_chips[key] = chip

        # Keep counters_label synchronized for accessibility/introspection callers.
        self.counters_label = self._metadata(parent=self.actions_panel)
        self.counters_label.hide()

        status.addWidget(self.solved_label)
        status.addWidget(self.progress, 1)
        status.addSpacing(SPACING[1])
        for chip in self.stat_chips.values():
            status.addWidget(chip)
        layout.addLayout(status)
        self.set_rail_orientation(True)

    def set_rail_orientation(self, vertical: bool) -> None:
        self._vertical_rail = vertical
        rail_keys = ("hint", "step", "auto", "restart")
        for key in rail_keys:
            btn = self.buttons[key]
            self._rail_layout.removeWidget(btn)
            self._inline_rail.removeWidget(btn)
        self._rail_layout.removeWidget(self._rail_divider)
        self._inline_rail.removeWidget(self._rail_divider)

        if vertical:
            self.rail_panel.show()
            self.stats_header.title_label.show()
            self._rail_divider.setFixedSize(26, 1)
            for key in rail_keys:
                self.buttons[key].setFixedSize(44, 40)
            self._rail_layout.insertWidget(0, self.buttons["hint"], 0, Qt.AlignmentFlag.AlignCenter)
            self._rail_layout.insertWidget(1, self.buttons["step"], 0, Qt.AlignmentFlag.AlignCenter)
            self._rail_layout.insertWidget(2, self.buttons["auto"], 0, Qt.AlignmentFlag.AlignCenter)
            self._rail_layout.insertWidget(3, self._rail_divider, 0, Qt.AlignmentFlag.AlignCenter)
            self._rail_layout.insertWidget(4, self.buttons["restart"], 0, Qt.AlignmentFlag.AlignCenter)
        else:
            self.rail_panel.hide()
            self.stats_header.title_label.hide()
            self._rail_divider.setFixedSize(1, 20)
            for key in rail_keys:
                self.buttons[key].setFixedSize(38, 34)
            self._inline_rail.addWidget(self.buttons["hint"])
            self._inline_rail.addWidget(self.buttons["step"])
            self._inline_rail.addWidget(self.buttons["auto"])
            self._inline_rail.addWidget(self._rail_divider)
            self._inline_rail.addWidget(self.buttons["restart"])

    def _build_delay(self, header: PanelHeader) -> None:
        delay = int(self.settings.get("auto_delay", 600))
        self.delay_label = self._metadata(UI.delay, parent=self.actions_panel)
        self.speed_slider = QSlider(Qt.Orientation.Horizontal, self.actions_panel)
        self.speed_slider.setRange(100, 2000)
        self.speed_slider.setSingleStep(100)
        self.speed_slider.setValue(delay)
        self.speed_slider.hide()

        self.speed_spin = QSpinBox(self.actions_panel)
        self.speed_spin.setRange(self.speed_slider.minimum(), self.speed_slider.maximum())
        self.speed_spin.setSingleStep(self.speed_slider.singleStep())
        self.speed_spin.setSuffix(" ms")
        self.speed_spin.setValue(self.speed_slider.value())
        self.speed_spin.setAccessibleName(UI.auto_delay)
        self.delay_label.setBuddy(self.speed_spin)
        self.speed_slider.valueChanged.connect(self.speed_spin.setValue)
        self.speed_spin.valueChanged.connect(self.speed_slider.setValue)
        self.speed_slider.valueChanged.connect(self.speed_changed)
        header.add_action(self.delay_label)
        header.add_action(self.speed_spin)

    def update_state(self, state: PublicState) -> None:
        self.puzzle_label.set_title(state.puzzle_name)
        self.puzzle_label.setToolTip(state.puzzle_name if self.settings.get("tooltips", True) else "")
        self.size_badge.setText(f"{state.size}×{state.size}")
        self.solved_label.setText(UI.solved.format(count=state.solved_count, total=state.total).upper())
        self.progress.setRange(0, state.total)
        self.progress.setValue(state.solved_count)
        self._terminal = bool(state.terminal)
        self.set_busy(self._busy)

    def update_stats(self, stats: dict[str, Any]) -> None:
        moves = stats.get("moves", 0)
        rejected = stats.get("rejected", 0)
        hints = stats.get("hints", 0)
        self.stat_chips["moves"].setText(f"MOVES {moves}")
        self.stat_chips["rejected"].setText(f"REJECTED {rejected}")
        self.stat_chips["hints"].setText(f"HINTS {hints}")
        self.counters_label.setText(UI.counters.format(
            moves=moves, rejected=rejected, hints=hints
        ).upper())
        seconds = int(stats.get("elapsed", 0))
        self.timer_label.setText(str(stats.get("time", f"{seconds // 60:02d}:{seconds % 60:02d}")))

    def set_auto(self, running: bool) -> None:
        self._running = running
        self.auto_button.setChecked(running)
        title = UI.pause if running else UI.auto_solve
        self.auto_button.setAccessibleName(title)
        self.auto_button.setIcon(line_icon("pause" if running else "play", accent_button=running, checked=running))
        tip = f"{UI.pause} (Space)" if running else f"{UI.auto_solve}"
        self.auto_button.setToolTip(tip if self.settings.get("tooltips", True) else "")

    def set_busy(self, busy: bool) -> None:
        self._busy = busy
        for key, button in self.buttons.items():
            button.setEnabled(not busy and (key not in ("hint", "step", "auto") or not self._terminal))

    def apply_settings(self) -> None:
        tooltips = self.settings.get("tooltips", True)
        shortcut_tips = {
            "menu": f"{UI.menu} (Esc / Ctrl+M)",
            "load": f"{UI.load_puzzle} (Ctrl+O)",
            "restart": f"{UI.restart} (Ctrl+R)",
            "hint": f"{UI.hint} (Ctrl+H)",
            "step": f"{UI.step} (Space)",
            "theme": f"{UI.toggle_theme} (Ctrl+Shift+D)",
        }
        for key, button in self.buttons.items():
            if key != "auto":
                symbol = ("sun" if THEME.is_dark else "moon") if key == "theme" else key
                button.setIcon(line_icon(symbol, accent_button=key == "hint"))
                button.setToolTip(shortcut_tips.get(key, button.accessibleName()) if tooltips else "")
        self.set_auto(self._running)
        self.puzzle_label.setToolTip(self.puzzle_label.full_text if tooltips else "")
        self.progress.update()

    def set_presentation(self, enabled: bool) -> None:
        for key in ("load", "restart"):
            self.buttons[key].setVisible(not enabled)
        self._rail_divider.setVisible(not enabled)
        self.delay_label.setVisible(not enabled)
        self.speed_spin.setVisible(not enabled)
