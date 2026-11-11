"""Editable course/team credits and runtime-license notice."""
from .common import AppPage, make_label, panel
from PySide6.QtWidgets import QVBoxLayout
from ..core.strings import UI

class AboutPage(AppPage):
    def __init__(self, parent=None) -> None:
        super().__init__(UI.about, parent)
        frame = panel()
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(30, 24, 30, 24)
        for value, role in ((UI.title, "pageTitle"), (UI.course, "sectionTitle"), (UI.version, "muted"),
                            (UI.team, "sectionTitle"), (UI.license, "muted")):
            label = make_label(value, role)
            label.setWordWrap(True)
            layout.addWidget(label)
            layout.addSpacing(12)
        self.body.addStretch()
        self.body.addWidget(frame)
        self.body.addStretch()
