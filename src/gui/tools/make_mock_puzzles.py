"""Regenerate shipped fixtures: python -m src.gui.tools.make_mock_puzzles."""
from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

from ..mock.puzzle_factory import generate
from ..services.resources import resource_path


def main(argv: list[str] | None = None) -> int:
    """Write stable JSON fixtures; imports never modify files."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=resource_path("mock/puzzles"))
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args.output.mkdir(parents=True, exist_ok=True)
    for size, difficulty in ((3, "easy"), (4, "medium"), (5, "hard")):
        path = args.output / f"mock_{size}x{size}.json"
        puzzle = generate(size, args.seed, difficulty)
        path.write_text(json.dumps(puzzle.to_dict(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        logging.getLogger(__name__).info("Wrote %s", path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
