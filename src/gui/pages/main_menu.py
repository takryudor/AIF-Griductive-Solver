"""Centered title, text navigation and a strip of character portraits."""
import random

from PySide6.QtCore import QRect, Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from .common import MenuPage, make_button, make_label
from ..core.strings import UI
from ..mock.roster import ROSTER
from ..services.face_repository import FaceRepository
from ..theme.theme import FONT_SCALES, MENU_ITEM_TEXT, MENU_TITLE_RANGE, SPACING, THEME
from ..widgets.line_icons import line_icon
from ..widgets.raised_surface import RaisedPanel
from ..widgets.title_menu import MenuItem, MenuTitle


class _MenuColumn(QVBoxLayout):
    """Position the decorative frame behind the existing navigation widgets."""

    def __init__(self, frame: RaisedPanel, stage: QVBoxLayout) -> None:
        super().__init__()
        self.frame = frame
        self.stage = stage
        self.title: MenuTitle | None = None

    def setGeometry(self, rect: QRect) -> None:
        super().setGeometry(rect)
        title_width = round(self.title.text_width) if self.title is not None else 0
        bounds = self.stage.contentsRect()
        width = min(bounds.width(), round(max(540, title_width + 80) * 1.3))
        # Extend behind the spacer rows while keeping the masthead and footer clear.
        expansion = min(round(rect.height() * 0.15), rect.top() - bounds.top(), bounds.bottom() - rect.bottom())
        self.frame.setGeometry(rect.x() + (rect.width() - width) // 2, rect.y() - expansion,
                               width, rect.height() + 2 * expansion)


class MainMenu(MenuPage):
    navigate = Signal(str)

    def __init__(self, faces: FaceRepository, parent: QWidget | None = None, *, settings=None) -> None:
        super().__init__(parent, settings=settings, full_vhs=True)
        self.setObjectName("homePage")
        self.faces = faces
        self.settings = settings
        self._people = random.Random(0).sample(list(ROSTER), 6)
        self._face_labels = []
        self.buttons = {}
        self._items = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACING[5], SPACING[4], SPACING[5], SPACING[4])
        layout.setSpacing(0)

        masthead = QHBoxLayout()
        masthead.addWidget(make_label(UI.course, "eyebrow"))
        masthead.addStretch()
        layout.addLayout(masthead)
        stage = QVBoxLayout()
        stage.setSpacing(0)
        stage.addStretch(2)
        layout.addLayout(stage, 1)

        self.menu_frame = RaisedPanel(self)
        self.menu_frame.setObjectName("homeMenuFrame")
        self.menu_frame.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.menu_frame.lower()
        self._center = center = _MenuColumn(self.menu_frame, stage)
        center.setSpacing(0)
        centered = Qt.AlignmentFlag.AlignHCenter
        center.addWidget(make_label(UI.phase, "eyebrow"), alignment=centered)
        center.addSpacing(SPACING[1])
        self.title = MenuTitle(UI.title, MENU_TITLE_RANGE[0])
        center.title = self.title
        center.addWidget(self.title)
        center.addSpacing(SPACING[1])
        center.addWidget(make_label(UI.tagline, "sectionTitle"), alignment=centered)
        center.addSpacing(SPACING[4])

        for key, title in (("play", UI.play), ("continue", UI.continue_game), ("load", UI.load_puzzle),
                           ("watch", UI.watch_auto), ("howto", UI.how_to), ("settings", UI.settings),
                           ("about", UI.about), ("quit", UI.quit)):
            item = MenuItem(title, primary=(key == "play"))
            item.clicked.connect(lambda checked=False, key=key: self.navigate.emit(key))
            item.move_requested.connect(lambda step, item=item: self._move_focus(item, step))
            item.selection_changed.connect(self._update_selection)
            self.buttons[key] = item
            self._items.append(item)
            center.addWidget(item, alignment=centered)
        self.buttons["continue"].hide()

        center.addSpacing(SPACING[3])
        strip = QHBoxLayout()
        strip.setSpacing(SPACING[2])
        strip.addStretch()
        for person in self._people:
            portrait = make_label("")
            portrait.setToolTip(f"{person.name} · {UI.profession(person.profession)}")
            self._face_labels.append(portrait)
            strip.addWidget(portrait)
        strip.addStretch()
        center.addLayout(strip)
        stage.addLayout(center)

        theme_button = make_button(UI.toggle_theme, "secondary")
        theme_button.clicked.connect(lambda: self.navigate.emit("theme"))
        self.buttons["theme"] = theme_button
        masthead.addWidget(theme_button)
        stage.addStretch(3)
        layout.addWidget(make_label(UI.license, "muted"))
        self.retro_overlay.tracking_changed.connect(self.title.set_tracking)
        self.apply_theme()
        faces.reloaded.connect(self.reload_faces)
        self._update_selection()

    def _move_focus(self, item: MenuItem, step: int) -> None:
        available = [item for item in self._items if not item.isHidden() and item.isEnabled()]
        if item in available:
            target = available[(available.index(item) + step) % len(available)]
            target.setFocus(Qt.FocusReason.TabFocusReason)

    def _update_selection(self) -> None:
        available = [item for item in self._items if not item.isHidden() and item.isEnabled()]
        focused = next((item for item in available if item.hasFocus()), None)
        theme_button = self.buttons.get("theme")
        selected = focused
        if selected is None and (theme_button is None or not theme_button.hasFocus()):
            selected = next(iter(available), None)
        for item in self._items:
            item.selected = item is selected
            item.update()

    def set_continue(self, enabled: bool) -> None:
        self.buttons["continue"].setVisible(enabled)
        self._update_selection()

    def reload_faces(self) -> None:
        for label, person in zip(self._face_labels, self._people):
            label.setPixmap(self.faces.pixmap(person.face_id, person.name, 44, "hidden"))

    def apply_theme(self) -> None:
        framed = THEME.surface_style == "cute"
        self.menu_frame.setVisible(framed)
        pad = SPACING[3] if framed else 0
        self._center.setContentsMargins(pad, pad, pad, pad + self.menu_frame.depth)
        self._fit_typography()
        self.buttons["theme"].setIcon(line_icon("sun" if THEME.is_dark else "moon"))
        self.reload_faces()
        self.title.update()
        self._update_selection()
        self.sync_retro()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._fit_typography()

    def _fit_typography(self) -> None:
        font_scale = self.settings.get("font_scale", "normal") if self.settings is not None else "normal"
        scale = FONT_SCALES.get(str(font_scale), 1.0)
        low, high = MENU_TITLE_RANGE
        title_size = round(min(self.width() * 0.07, self.height() * 0.10) * scale)
        if THEME.surface_style == "cute":
            title_size = min(title_size, max(low, (self.height() - 590) // 2 + 48))
        self.title.fit(max(low, min(high, title_size)), max(1, self.width() - 2 * (SPACING[5] + SPACING[4])))
        self._center.invalidate()
        growth = max(0.0, min(1.0, (self.height() - 660) / 750))
        for item in self._items:
            item.set_typography(round((MENU_ITEM_TEXT + 6 * growth) * scale), round(40 + 12 * growth))
