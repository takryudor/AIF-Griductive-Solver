"""Rules, clue glossary, and keyboard-readable instructions."""
from PySide6.QtWidgets import QHBoxLayout, QTextBrowser
from .common import AppPage
from ..core.strings import UI
from ..widgets.status_banner import StatusBanner

class HowToPlay(AppPage):
    def __init__(self, parent=None) -> None:
        super().__init__(UI.how_to, parent)
        outcomes = QHBoxLayout()
        for outcome, explanation in (("ACCEPTED", UI.accepted_explanation),
                                      ("NOT_PROVABLE", UI.not_provable_explanation),
                                      ("CONTRADICTED", UI.contradicted_explanation)):
            banner = StatusBanner()
            banner.show_status(outcome, explanation)
            outcomes.addWidget(banner)
        self.body.addLayout(outcomes)
        browser = QTextBrowser()
        browser.setOpenExternalLinks(False)
        browser.setHtml(UI.help_text)
        self.body.addWidget(browser, 1)
