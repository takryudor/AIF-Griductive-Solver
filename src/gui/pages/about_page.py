"""Course and team credits and the runtime-license notice."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QVBoxLayout

from .common import AppPage, editorial_rule, make_label, panel
from ..core.strings import UI
from ..theme.theme import SPACING


class AboutPage(AppPage):
    def __init__(self, parent=None) -> None:
        super().__init__(UI.about, parent)
        frame = panel()
        frame.setMinimumWidth(420)
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(*(SPACING[5],) * 4)
        layout.setSpacing(SPACING[2])

        layout.addWidget(make_label(UI.course, "eyebrow"))
        layout.addWidget(make_label(UI.title, "pageTitle"))
        layout.addWidget(make_label(UI.version, "muted"))
        layout.addWidget(editorial_rule())
        layout.addWidget(make_label(UI.team))
        layout.addWidget(editorial_rule())
        layout.addWidget(make_label(UI.license, "muted"))
        self.body.addStretch()
        self.body.addWidget(frame, alignment=Qt.AlignmentFlag.AlignHCenter)
        self.body.addStretch()
