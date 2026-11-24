"""Home navigation and a strip of supplied character portraits."""
import random

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QVBoxLayout, QWidget

from .common import editorial_rule, make_button, make_label, panel
from ..core.strings import UI
from ..mock.roster import ROSTER
from ..services.face_repository import FaceRepository
from ..theme.theme import SPACING, THEME
from ..widgets.home_hero import HomeHero
from ..widgets.line_icons import line_icon


class MainMenu(QWidget):
    navigate = Signal(str)

    def __init__(self, faces: FaceRepository, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("homePage")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.faces = faces
        self._people = random.Random().sample(list(ROSTER), 6)
        self._face_labels = []
        self.buttons = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(*(SPACING[5],) * 4)
        layout.setSpacing(SPACING[3])

        masthead = QHBoxLayout()
        masthead.addWidget(make_label(UI.course, "eyebrow"))
        masthead.addStretch()
        layout.addLayout(masthead)
        layout.addWidget(editorial_rule())
        layout.addStretch()

        center = QHBoxLayout()
        center.setSpacing(SPACING[4])
        center.addLayout(self._identity(), 5)
        self.hero = HomeHero(self)
        center.addWidget(self.hero, 4, Qt.AlignmentFlag.AlignVCenter)
        center.addWidget(self._actions(), 4, Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(center)
        masthead.addWidget(self._button("theme", UI.toggle_theme))
        layout.addStretch()

        layout.addWidget(editorial_rule())
        layout.addWidget(make_label(UI.license, "muted"))
        self.apply_theme()
        faces.reloaded.connect(self.reload_faces)

    def _identity(self) -> QVBoxLayout:
        identity = QVBoxLayout()
        identity.setSpacing(SPACING[2])
        identity.addStretch()
        identity.addWidget(make_label(UI.phase, "eyebrow"))
        identity.addWidget(make_label(UI.title.replace(" ", "\n", 1), "heroTitle"))
        identity.addWidget(make_label(UI.tagline, "sectionTitle"))
        identity.addSpacing(SPACING[1])
        strip = QHBoxLayout()
        strip.setSpacing(SPACING[1])
        for person in self._people:
            portrait = make_label("")
            portrait.setToolTip(f"{person.name} · {person.profession}")
            self._face_labels.append(portrait)
            strip.addWidget(portrait)
        strip.addStretch()
        identity.addLayout(strip)
        identity.addStretch()
        return identity

    def _button(self, key: str, title: str):
        button = make_button(title, "primary" if key == "play" else "secondary")
        button.clicked.connect(lambda checked=False: self.navigate.emit(key))
        self.buttons[key] = button
        return button

    def _actions(self):
        frame = panel()
        grid = QGridLayout(frame)
        grid.setContentsMargins(*(SPACING[4],) * 4)
        grid.setSpacing(SPACING[2])
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)

        grid.addWidget(self._button("play", UI.play), 0, 0, 1, 2)
        grid.addWidget(self._button("continue", UI.continue_game), 1, 0, 1, 2)
        grid.addWidget(self._button("load", UI.load_puzzle), 2, 0, 1, 2)
        grid.addWidget(self._button("watch", UI.watch_auto), 3, 0, 1, 2)
        grid.addWidget(editorial_rule(), 4, 0, 1, 2)
        grid.addWidget(self._button("howto", UI.how_to), 5, 0)
        grid.addWidget(self._button("settings", UI.settings), 5, 1)
        grid.addWidget(self._button("about", UI.about), 6, 0)
        grid.addWidget(self._button("quit", UI.quit), 6, 1)
        self.buttons["continue"].hide()
        return frame

    def set_continue(self, enabled: bool) -> None:
        self.buttons["continue"].setVisible(enabled)

    def reload_faces(self) -> None:
        for label, person in zip(self._face_labels, self._people):
            label.setPixmap(self.faces.pixmap(person.face_id, person.name, 56, "hidden"))

    def apply_theme(self) -> None:
        self.buttons["play"].setIcon(line_icon("play", accent_button=True))
        self.buttons["load"].setIcon(line_icon("load"))
        self.buttons["theme"].setIcon(line_icon("sun" if THEME.is_dark else "moon"))
        self.hero.update()
        self.reload_faces()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.hero.setVisible(self.width() >= 1120)
