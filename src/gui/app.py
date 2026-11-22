"""Launch with python -m src.gui.app from the repository root."""
from __future__ import annotations
import sys
from PySide6.QtGui import QColor, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication
from .main_window import MainWindow
from .services.logging_setup import configure_logging, install_exception_hook
from .theme import THEME

class GriductiveApp(MainWindow):
    """Public application window; inject a GameBackend for Phase 2 integration."""

def main() -> int:
    configure_logging()
    args = list(sys.argv)
    backend = None
    if "--real-puzzle" in args:
        index = args.index("--real-puzzle")
        if index + 1 >= len(args):
            raise SystemExit("--real-puzzle requires a JSON path")
        from src.agent.gui_backend import AgentBackend
        backend = AgentBackend(args[index + 1])
        del args[index:index + 2]
    application = QApplication.instance() or QApplication(args)
    application.setApplicationName("Griductive Solver")
    application.setOrganizationName("CSC14003")
    application.setStyle("Fusion")
    application.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.GeneralFont))
    palette = application.palette()
    roles = ((QPalette.ColorRole.Window, THEME.background), (QPalette.ColorRole.WindowText, THEME.text),
             (QPalette.ColorRole.Base, THEME.panel), (QPalette.ColorRole.Text, THEME.text),
             (QPalette.ColorRole.Button, THEME.primary), (QPalette.ColorRole.ButtonText, THEME.panel),
             (QPalette.ColorRole.Highlight, THEME.innocent), (QPalette.ColorRole.HighlightedText, THEME.text))
    for role, value in roles:
        palette.setColor(role, QColor(value))
    application.setPalette(palette)
    install_exception_hook()
    window = GriductiveApp(backend=backend)
    window.show()
    return application.exec()

if __name__ == "__main__":
    raise SystemExit(main())
