"""Export public trace entries as human-readable text or structured JSON."""
import json
from pathlib import Path
from typing import Any

def export_trace(entries: list[dict[str, Any]], path: str | Path) -> Path:
    path = Path(path)
    if path.suffix.lower() == ".json":
        text = json.dumps(entries, indent=2, ensure_ascii=False)
    else:
        text = "\n".join(f"{entry.get('step', index + 1):03d}  {entry.get('timestamp', '')}  {entry.get('message', entry.get('text', ''))}"
                         for index, entry in enumerate(entries))
    path.write_text(text + "\n", encoding="utf-8")
    return path
