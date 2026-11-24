"""Rules, clue glossary, and keyboard-readable instructions."""
from PySide6.QtWidgets import QFrame, QHBoxLayout, QTextBrowser, QVBoxLayout

from .common import AppPage, make_label, panel
from ..core.strings import UI
from ..theme.theme import PANEL_DEPTH, SPACING, ui_font
from ..widgets.status_banner import StatusBanner


class HowToPlay(AppPage):
    def __init__(self, parent=None, *, settings=None) -> None:
        super().__init__(UI.how_to, parent, settings=settings)
        row = QHBoxLayout()
        row.setSpacing(SPACING[3])
        reading_frame = panel()
        reading_layout = QVBoxLayout(reading_frame)
        reading_layout.setContentsMargins(SPACING[2], SPACING[2], SPACING[2], SPACING[2] + PANEL_DEPTH)
        self.browser = QTextBrowser(reading_frame)
        self.browser.setObjectName("readingPane")
        self.browser.setFrameShape(QFrame.Shape.NoFrame)
        self.browser.setOpenExternalLinks(False)
        reading_layout.addWidget(self.browser)
        row.addWidget(reading_frame, 2)
        row.addWidget(self._outcomes(), 1)
        self.body.addLayout(row, 1)
        self.apply_theme()

    def _outcomes(self):
        frame = panel()
        frame.setMaximumWidth(352)
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(SPACING[3], SPACING[3], SPACING[3], SPACING[3] + PANEL_DEPTH)
        layout.setSpacing(SPACING[2])
        layout.addWidget(make_label(UI.verdict_outcomes, "eyebrow"))
        for outcome, explanation in (
            ("ACCEPTED", UI.accepted_explanation),
            ("NOT_PROVABLE", UI.not_provable_explanation),
            ("CONTRADICTED", UI.contradicted_explanation),
            ("INCONSISTENT", UI.inconsistent_message),
        ):
            banner = StatusBanner(frame, settings={"reduced_motion": True}, depth=0)
            banner.show_status(outcome, explanation)
            layout.addWidget(banner)
        layout.addStretch()
        return frame

    def apply_theme(self) -> None:
        super().apply_theme()
        document = self.browser.document()
        document.setDocumentMargin(SPACING[3])
        serif = ui_font("serif").family()
        document.setDefaultStyleSheet(f"h2, h3 {{font-family:'{serif}'; font-weight:normal;}}")
        position = self.browser.verticalScrollBar().value()
        self.browser.setHtml(UI.help_text)
        self.browser.verticalScrollBar().setValue(position)
        for banner in self.findChildren(StatusBanner):
            banner.update_theme()
