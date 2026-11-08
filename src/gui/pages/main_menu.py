"""Home navigation and a decorative strip of the supplied character faces."""
import random
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QVBoxLayout, QWidget
from .common import make_button, make_label, panel
from ..core.strings import UI
from ..mock.roster import ROSTER
from ..services.face_repository import FaceRepository

class MainMenu(QWidget):
    navigate = Signal(str)

    def __init__(self, faces: FaceRepository, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("homePage")
        self.faces = faces
        self._people = random.Random().sample(list(ROSTER), 8)
        self._face_labels = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(56, 38, 56, 36)
        layout.addWidget(make_label(UI.course, "eyebrow"))
        layout.addStretch()
        center = QHBoxLayout()
        center.setSpacing(48)
        identity = QVBoxLayout()
        identity.addWidget(make_label(UI.phase, "eyebrow"))
        identity.addWidget(make_label(UI.title.replace(" ", "\n", 1), "heroTitle"))
        identity.addWidget(make_label(UI.tagline, "sectionTitle"))
        identity.addSpacing(24)
        strip = QHBoxLayout()
        for person in self._people:
            image = make_label("")
            image.setToolTip(f"{person.name} · {person.profession}")
            self._face_labels.append(image)
            strip.addWidget(image)
        identity.addLayout(strip)
        center.addLayout(identity, 3)
        center.addWidget(self._actions(), 2)
        layout.addLayout(center)
        layout.addStretch()
        layout.addWidget(make_label(UI.license, "muted"))
        self.reload_faces()
        faces.reloaded.connect(self.reload_faces)

    def _actions(self):
        frame = panel()
        grid = QGridLayout(frame)
        grid.setContentsMargins(24, 24, 24, 24)
        grid.setSpacing(10)
        items = (("play", UI.play), ("continue", UI.continue_game), ("load", UI.load_puzzle),
                 ("watch", UI.watch_auto), ("howto", UI.how_to), ("settings", UI.settings),
                 ("about", UI.about), ("theme", "Toggle Theme ☀️/🌙"), ("quit", UI.quit))
        self.buttons = {}
        for index, (key, title) in enumerate(items):
            button = make_button(title, "primary" if key == "play" else "secondary")
            button.setMinimumHeight(42)
            button.clicked.connect(lambda checked=False, value=key: self.navigate.emit(value))
            self.buttons[key] = button
            grid.addWidget(button, index, 0)
        self.buttons["continue"].hide()
        return frame

    def set_continue(self, enabled: bool) -> None:
        self.buttons["continue"].setVisible(enabled)

    def reload_faces(self) -> None:
        for label, person in zip(self._face_labels, self._people):
            label.setPixmap(self.faces.pixmap(person.face_id, person.name, 50, "innocent"))
