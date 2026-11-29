"""Launch with python -m src.gui.app from the repository root."""
from __future__ import annotations
import sys
from PySide6.QtWidgets import QApplication
from .main_window import MainWindow
from .services.logging_setup import configure_logging, install_exception_hook
from .theme.theme import ui_font

class GriductiveApp(MainWindow):
    """Public application window; inject a GameBackend for Phase 2 integration."""

def main() -> int:
    configure_logging()
    args = list(sys.argv)
    puzzle_path = None
    if "--real-puzzle" in args:
        index = args.index("--real-puzzle")
        if index + 1 >= len(args):
            raise SystemExit("--real-puzzle requires a JSON path")
        puzzle_path = args[index + 1]
        del args[index:index + 2]
    application = QApplication.instance() or QApplication(args)
    application.setApplicationName("Griductive Solver")
    application.setOrganizationName("CSC14003")
    application.setStyle("Fusion")
    application.setFont(ui_font())
    install_exception_hook()
    window = GriductiveApp()
    window.show()
    if puzzle_path is not None:
        window.load_puzzle(puzzle_path)
    return application.exec()

if __name__ == "__main__":
    raise SystemExit(main())
