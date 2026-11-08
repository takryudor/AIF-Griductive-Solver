"""A single resource boundary for source checkouts and PyInstaller bundles."""
from pathlib import Path
import sys

def resource_path(relative: str | Path) -> Path:
    """Resolve a path below src/gui; never use the process working directory."""
    base = Path(sys._MEIPASS) / "src/gui" if hasattr(sys, "_MEIPASS") else Path(__file__).resolve().parents[1]
    result = (base / relative).resolve()
    if not result.is_relative_to(base.resolve()):
        raise ValueError("Resource paths must remain inside src/gui.")
    return result
