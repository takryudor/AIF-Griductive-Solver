"""Course and team credits and the runtime-license notice."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QVBoxLayout

from .common import AppPage, editorial_rule, make_label, panel
from ..core.strings import UI
from ..theme.theme import PANEL_DEPTH, SPACING


class AboutPage(AppPage):
    def __init__(self, parent=None, *, settings=None) -> None:
        super().__init__(UI.about, parent, settings=settings)
        frame = panel()
        frame.setMinimumWidth(580)
        layout = QVBoxLayout(frame)
        margin = SPACING[5]
        layout.setContentsMargins(margin, margin, margin, margin + PANEL_DEPTH)
        layout.setSpacing(SPACING[2])

        layout.addWidget(make_label(UI.title, "sectionTitle"))
        layout.addWidget(make_label(UI.version, "muted"))
        layout.addWidget(editorial_rule())
        layout.addWidget(make_label(UI.team, "eyebrow"))
        members = QGridLayout()
        members.setHorizontalSpacing(SPACING[4])
        members.setVerticalSpacing(SPACING[3])
        members.setColumnStretch(2, 1)
        for row, (name, student_id, responsibility) in enumerate(UI.team_members):
            members.addWidget(make_label(name), row, 0)
            members.addWidget(make_label(student_id, "metaLabel"), row, 1)
            members.addWidget(make_label(responsibility, "muted"), row, 2)
        layout.addLayout(members)
        layout.addWidget(editorial_rule())
        layout.addWidget(make_label(UI.license, "muted"))
        self.body.addStretch()
        self.body.addWidget(frame, alignment=Qt.AlignmentFlag.AlignHCenter)
        self.body.addStretch()
