"""Console and bounded rotating-file logs plus a friendly uncaught-error hook."""
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import sys
from PySide6.QtWidgets import QApplication, QMessageBox
from ..core.strings import UI

def configure_logging(directory: Path | None = None) -> None:
    directory = directory or Path.cwd() / "logs"
    directory.mkdir(parents=True, exist_ok=True)
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    for name, handler in (("griductive-console", logging.StreamHandler()),
                          ("griductive-file", RotatingFileHandler(directory / "gui.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8"))):
        if any(old.name == name for old in root.handlers):
            handler.close()
            continue
        handler.name = name
        handler.setFormatter(formatter)
        root.addHandler(handler)

def exception_hook(kind, value, traceback) -> None:
    logging.getLogger(__name__).critical("Unhandled GUI exception", exc_info=(kind, value, traceback))
    if QApplication.instance() is not None:
        QMessageBox.critical(None, UI.error, f"{value}\n\n{UI.keep_state}")

def install_exception_hook() -> None:
    sys.excepthook = exception_hook
