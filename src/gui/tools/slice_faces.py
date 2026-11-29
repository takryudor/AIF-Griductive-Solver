"""Slice a face sheet with Qt only: a uniform grid or automatic projections.

Run ``python -m src.gui.tools.slice_faces --help`` for reproducible options.
Foreground projections ignore low-contrast marks; image colors remain untouched.
"""
from __future__ import annotations

import argparse
from collections import Counter, deque
import json
import logging
import math
import os
from pathlib import Path
import sys
from typing import Sequence

from PySide6.QtCore import QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter, QPen, QPolygonF

from src.gui.services.resources import resource_path
from src.gui.theme import THEME

LOGGER = logging.getLogger(__name__)
Margin = int | tuple[int, int, int, int]


def _application() -> QGuiApplication:
    """Allow the command line tool to render text on machines without a display."""
    if QGuiApplication.instance() is None and not (os.getenv("DISPLAY") or os.getenv("WAYLAND_DISPLAY")):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    return QGuiApplication.instance() or QGuiApplication([])


def _background(image: QImage) -> tuple[int, int, int]:
    """Estimate the solid background from the most common image corner color."""
    points = ((0, 0), (image.width() - 1, 0), (0, image.height() - 1),
              (image.width() - 1, image.height() - 1))
    colors = [image.pixelColor(x, y).getRgb()[:3] for x, y in points]
    return Counter(colors).most_common(1)[0][0]


def _trim_frame(image: QImage, background: tuple[int, int, int]) -> QImage:
    """Exclude near-constant scanner-edge lines without modifying the source file."""
    bounds = image.rect()
    for _ in range(4):
        previous = QRect(bounds)
        edges = (
            [(bounds.left(), y) for y in range(bounds.top(), bounds.bottom() + 1)],
            [(bounds.right(), y) for y in range(bounds.top(), bounds.bottom() + 1)],
            [(x, bounds.top()) for x in range(bounds.left(), bounds.right() + 1)],
            [(x, bounds.bottom()) for x in range(bounds.left(), bounds.right() + 1)])
        for side, points in enumerate(edges):
            colors = [image.pixelColor(*point).getRgb() for point in points]
            common = Counter(colors).most_common(1)[0][0]
            if any(max(abs(color[c] - background[c]) for c in range(3)) < 80 for color in colors):
                continue
            similar = sum(max(abs(color[c] - common[c]) for c in range(4)) <= 8 for color in colors)
            if similar >= len(colors) * 0.9:
                if side == 0:
                    bounds.adjust(1, 0, 0, 0)
                elif side == 1:
                    bounds.adjust(0, 0, -1, 0)
                elif side == 2:
                    bounds.adjust(0, 1, 0, 0)
                else:
                    bounds.adjust(0, 0, 0, -1)
        if bounds == previous or bounds.width() < 2 or bounds.height() < 2:
            break
    return image.copy(bounds)


def _foreground(image: QImage, background: tuple[int, int, int]) -> bytearray:
    """Detect substantial ink without selecting faint compression or watermarks."""
    pixels = bytes(image.constBits())
    mask = bytearray(image.width() * image.height())
    for index in range(len(mask)):
        offset = index * 4
        mask[index] = pixels[offset + 3] > 32 and max(
            abs(pixels[offset + channel] - background[channel]) for channel in range(3)) >= 80
    return mask


def _runs(values: Sequence[int], minimum: int = 1, min_length: int = 3,
          max_gap: int = 2) -> list[tuple[int, int]]:
    """Find occupied intervals, joining only tiny internal projection gaps."""
    occupied = [index for index, value in enumerate(values) if value >= minimum]
    intervals: list[tuple[int, int]] = []
    if not occupied:
        return intervals
    start = previous = occupied[0]
    for index in occupied[1:]:
        if index - previous > max_gap + 1:
            if previous - start + 1 >= min_length:
                intervals.append((start, previous))
            start = index
        previous = index
    if previous - start + 1 >= min_length:
        intervals.append((start, previous))
    return intervals


def _margins(margin: Margin) -> tuple[int, int, int, int]:
    """Normalize one margin or left, top, right, bottom margins."""
    result = (margin,) * 4 if isinstance(margin, int) else tuple(margin)
    if len(result) != 4 or min(result) < 0:
        raise ValueError("Margin must be nonnegative: M or left,top,right,bottom.")
    return result


def _grid_rects(image: QImage, rows: int, cols: int, margin: Margin,
                gutter: int) -> list[QRect]:
    """Divide the usable sheet into exact uniform cells without stretching it."""
    left, top, right, bottom = _margins(margin)
    width = (image.width() - left - right - gutter * (cols - 1)) / cols
    height = (image.height() - top - bottom - gutter * (rows - 1)) / rows
    if min(width, height) <= 0:
        raise ValueError("Margins and gutters leave no usable grid cells.")
    result: list[QRect] = []
    for row in range(rows):
        for col in range(cols):
            x, y = left + col * (width + gutter), top + row * (height + gutter)
            result.append(QRect(round(x), round(y), round(x + width) - round(x),
                                round(y + height) - round(y)))
    return result


def _column_cuts(counts: Sequence[int], columns: list[tuple[int, int]]) -> list[int]:
    """Choose local whitespace valleys so wide sleeves remain with their figure."""
    cuts = [0]
    centers = [(start + end) / 2 for start, end in columns]
    for index in range(len(columns) - 1):
        middle = (centers[index] + centers[index + 1]) / 2
        radius = (centers[index + 1] - centers[index]) * 0.24
        candidates = range(max(cuts[-1] + 1, math.ceil(middle - radius)),
                           min(len(counts), math.floor(middle + radius) + 1))
        cuts.append(min(candidates, key=lambda x: (counts[x], abs(x - middle))))
    cuts.append(len(counts))
    return cuts


def _automatic_rects(image: QImage, mask: bytearray) -> tuple[list[QRect], str]:
    """Infer separated rows and consensus columns, then refine each row locally."""
    width, height = image.width(), image.height()
    row_counts = [sum(mask[y * width:(y + 1) * width]) for y in range(height)]
    rows = _runs(row_counts, minimum=2, min_length=max(4, height // 50), max_gap=3)
    if not rows:
        return [], "automatic: no foreground rows"
    counts = [[sum(mask[y * width + x] for y in range(top, bottom + 1))
               for x in range(width)] for top, bottom in rows]
    votes = [sum(row[x] >= 2 for row in counts) for x in range(width)]
    columns = _runs(votes, minimum=max(1, (len(rows) + 1) // 2),
                    min_length=max(3, width // 80), max_gap=2)
    if not columns:
        return [], "automatic: no foreground columns"
    rectangles: list[QRect] = []
    for (top, bottom), projection in zip(rows, counts):
        cuts = _column_cuts(projection, columns)
        for left, right in zip(cuts, cuts[1:]):
            rectangles.append(QRect(left, max(0, top - 4), right - left,
                                    min(height, bottom + 5) - max(0, top - 4)))
    return rectangles, f"automatic projection: {len(rows)} rows × {len(columns)} columns"


def _ink_bounds(mask: bytearray, width: int, rect: QRect) -> QRect | None:
    """Return the tight substantial-ink bounds within a candidate cell."""
    xs: list[int] = []
    ys: list[int] = []
    for y in range(rect.top(), rect.bottom() + 1):
        for x in range(rect.left(), rect.right() + 1):
            if mask[y * width + x]:
                xs.append(x)
                ys.append(y)
    if len(xs) < 8:
        return None
    return QRect(min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1)


def _remove_background(image: QImage, background: tuple[int, int, int]) -> QImage:
    """Flood only edge-connected near-background pixels, keeping enclosed whites."""
    image = image.convertToFormat(QImage.Format.Format_RGBA8888)
    width, height = image.width(), image.height()
    pixels = bytearray(image.constBits())
    seen = bytearray(width * height)
    queue = deque([x for x in range(width)] + [(height - 1) * width + x for x in range(width)])
    queue.extend(y * width + x for y in range(height) for x in (0, width - 1))
    while queue:
        index = queue.popleft()
        if seen[index]:
            continue
        seen[index] = 1
        offset = index * 4
        if pixels[offset + 3] and max(abs(pixels[offset + c] - background[c]) for c in range(3)) > 32:
            continue
        pixels[offset + 3] = 0
        x, y = index % width, index // width
        if x:
            queue.append(index - 1)
        if x + 1 < width:
            queue.append(index + 1)
        if y:
            queue.append(index - width)
        if y + 1 < height:
            queue.append(index + width)
    return QImage(pixels, width, height, image.bytesPerLine(), QImage.Format.Format_RGBA8888).copy()


def _portrait(image: QImage, bounds: QRect, cell: QRect, background: tuple[int, int, int],
              remove_bg: bool, size: int) -> QImage:
    """Center a complete bust in a padded square, preserving the aspect ratio."""
    crop = image.copy(bounds.adjusted(-4, -4, 4, 4).intersected(cell).intersected(image.rect()))
    if remove_bg:
        crop = _remove_background(crop, background)
    side = math.ceil(max(crop.width(), crop.height()) * 1.12)
    square = QImage(side, side, QImage.Format.Format_RGBA8888)
    square.fill(Qt.GlobalColor.transparent if remove_bg else QColor(*background))
    painter = QPainter(square)
    painter.drawImage((side - crop.width()) // 2, (side - crop.height()) // 2, crop)
    painter.end()
    return square.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio,
                         Qt.TransformationMode.SmoothTransformation).convertToFormat(QImage.Format.Format_RGBA8888)


def _roster(count: int, names: Sequence[str] | None) -> list[tuple[str, str]]:
    """Use the immutable roster in source order or explicit replacement names."""
    if names is not None:
        if len(names) != count:
            raise ValueError("The character-name count must match the face count.")
        return [(name, "—") for name in names]
    from src.gui.mock.roster import ROSTER

    if len(ROSTER) == count:
        return [(character.name, character.profession) for character in ROSTER]
    return [(f"Face {index:02}", "—") for index in range(1, count + 1)]


def _contact_sheet(paths: Sequence[Path], roster: list[tuple[str, str]]) -> None:
    """Write a readable labeled contact sheet for visual inspection."""
    columns, tile_width, tile_height = min(8, len(paths)), 144, 168
    sheet = QImage(columns * tile_width, math.ceil(len(paths) / columns) * tile_height,
                   QImage.Format.Format_RGBA8888)
    sheet.fill(QColor(THEME.panel))
    painter = QPainter(sheet)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    font = QFont(QGuiApplication.font())
    font.setPixelSize(12)
    painter.setFont(font)
    painter.setPen(QColor(THEME.text))
    for index, (path, (name, _)) in enumerate(zip(paths, roster)):
        x, y = index % columns * tile_width, index // columns * tile_height
        painter.drawImage(QRect(x + 8, y + 4, 128, 128), QImage(str(path)))
        painter.drawText(QRect(x, y + 132, tile_width, 30), Qt.AlignmentFlag.AlignCenter,
                         f"{path.stem}\n{name}")
    painter.end()
    if not sheet.save(str(paths[0].parent / "_contact_sheet.png")):
        raise OSError("Could not save the face contact sheet.")


def _documentation(output: Path, roster: list[tuple[str, str]], layout: str,
                   remove_bg: bool, size: int) -> None:
    """Write the mapping and asset replacement instructions beside the images."""
    rows = [f"| face_{i:02} | face_{i:02}.png | {name} | {profession} |"
            for i, (name, profession) in enumerate(roster, 1)]
    text = ("# Face assets\n\n"
            f"Detected layout: **{layout}**, numbered left-to-right, top-to-bottom. "
            f"Every portrait is {size} × {size} RGBA, with 12% square framing padding and no distortion. "
            "The supplied sheet already cuts a few outer sleeves at its left/right edges; the portraits preserve its artwork.\n\n"
            "The untouched original is `source/faces_sheet.jpg` (901 × 1200). "
            "Its SHA-256 is `1d92742fa3359dd58048c39883304417f43b4a9c864f133df7188a5bda8691d9`. "
            "The seven ink bands are approximately y=73–192, 224–348, 377–503, 529–660, "
            "696–817, 844–973, and 1002–1129. Horizontal pitch is approximately 116 px; "
            "automatic mode refines separators per row to retain wide sleeves. "
            "A constant 1 px gray scanner line at x=900 is trimmed from the working copy only. "
            "The pale bottom watermark is excluded by the foreground contrast threshold.\n\n"
            f"Background removal: **{'on' if remove_bg else 'off'}**. "
            "The source has a solid white background. Flooding removes only edge-connected pixels "
            "within 32 RGB levels of that background; enclosed white facial and clothing details remain opaque. "
            "Foreground detection requires an 80-level background difference and does not recolor retained pixels.\n\n"
            "## Rebuild\n\n```bash\npython -m src.gui.tools.slice_faces "
            "--input src/gui/assets/faces/source/faces_sheet.jpg --mode auto "
            "--remove-bg --size 256 --expected 56\n```\n\n"
            "The command is idempotent and writes all portraits, `manifest.json`, this README, "
            "and `_contact_sheet.png`. View the contact sheet after replacing a source. "
            "An unexpected detected count aborts before writing output; no faces are padded or discarded.\n\n"
            "For a truly uniform replacement sheet, use `--rows R --cols C --margin M --gutter G`; "
            "`--margin left,top,right,bottom` supports asymmetric borders. Grid mode validates nonempty cells. "
            "Automatic mode uses background projections, consensus columns, and local whitespace valleys. "
            "Tiny isolated marks shorter than 2% of the image height are treated as noise.\n\n"
            "## Replace or remap\n\n"
            "1. For one portrait, replace its PNG below with a 256 × 256 RGBA square, keeping the filename.\n"
            "2. To remap artwork, edit only an entry's `file` in `manifest.json`, keeping `id` stable. "
            "Set `character` to the intended roster name for documentation. Paths stay inside this folder.\n"
            "3. To change character identity, edit `src/gui/mock/roster.py` and keep `face_id` stable. "
            "Rebuild the sheet to regenerate the manifest and this table in roster order.\n"
            "4. Choose **View → Reload Faces** (`Ctrl+Shift+R`) to invalidate the runtime caches. "
            "Missing/corrupt files show deterministic initial placeholders and one aggregate log warning.\n\n"
            "## Mapping\n\n| Face id | File | Character | Profession |\n| --- | --- | --- | --- |\n")
    (output / "README.md").write_text(text + "\n".join(rows) + "\n", encoding="utf-8")


def slice_faces(input_path: Path | str, output_dir: Path | str | None = None, *,
                rows: int | None = None, cols: int | None = None, margin: Margin = 0,
                gutter: int = 0, remove_bg: bool = False, size: int = 256,
                expected: int = 56, names: Sequence[str] | None = None,
                mode: str = "auto") -> list[Path]:
    """Validate an exact face count, then emit reproducible Qt RGBA portraits."""
    application = _application()
    image = QImage(str(input_path)).convertToFormat(QImage.Format.Format_RGBA8888)
    if image.isNull():
        raise ValueError(f"Could not read the source image: {input_path}")
    if size < 1 or expected < 1 or gutter < 0 or mode not in ("auto", "grid"):
        raise ValueError("Size/expected must be positive, gutter nonnegative, and mode auto or grid.")
    if (rows is None) != (cols is None) or (mode == "grid" and rows is None):
        raise ValueError("Uniform grid mode needs both --rows and --cols.")
    if rows is not None and (rows < 1 or cols < 1):
        raise ValueError("Rows and columns must be positive.")
    background = _background(image)
    image = _trim_frame(image, background)
    mask = _foreground(image, background)
    if rows is not None:
        rects = _grid_rects(image, rows, cols, margin, gutter)
        layout = f"uniform grid: {rows} rows × {cols} columns"
    else:
        rects, layout = _automatic_rects(image, mask)
    pairs = [(rect, _ink_bounds(mask, image.width(), rect)) for rect in rects]
    figures = [(rect, bounds) for rect, bounds in pairs if bounds is not None]
    if len(figures) != expected:
        raise ValueError(f"Found {len(figures)} faces; expected {expected}. No output was written.")
    roster = _roster(expected, names)
    output = Path(output_dir) if output_dir is not None else resource_path("assets/faces")
    output.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for index, (cell, bounds) in enumerate(figures, 1):
        path = output / f"face_{index:02}.png"
        if not _portrait(image, bounds, cell, background, remove_bg, size).save(str(path)):
            raise OSError(f"Could not write portrait: {path}")
        paths.append(path)
    manifest = [{"id": path.stem, "file": path.name, "character": roster[i][0]}
                for i, path in enumerate(paths)]
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    _contact_sheet(paths, roster)
    _documentation(output, roster, layout, remove_bg, size)
    LOGGER.info("Found and wrote %s faces (%s) to %s", len(paths), layout, output)
    return paths


def _draw_icon(kind: str, size: int = 128) -> QImage:
    """Draw recognizable small application symbols using semantic theme colors."""
    image = QImage(size, size, QImage.Format.Format_RGBA8888)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(size / 128, size / 128)
    color = {"criminal": THEME.criminal_border, "innocent": THEME.innocent_border,
             "hint": THEME.hint, "pause": THEME.auto}.get(kind, THEME.primary)
    painter.setPen(QPen(QColor(color), 8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.setBrush(QColor(THEME.panel))
    if kind == "app":
        painter.drawRoundedRect(QRectF(8, 8, 112, 112), 24, 24)
        for index in range(4):
            painter.setBrush(QColor(THEME.innocent if index % 2 else THEME.criminal))
            painter.drawRoundedRect(QRectF(26 + index % 2 * 42, 26 + index // 2 * 42, 34, 34), 7, 7)
    elif kind in ("criminal", "innocent"):
        painter.setBrush(QColor(color))
        painter.drawPolygon(QPolygonF([QPointF(20, 22), QPointF(64, 8), QPointF(108, 22),
                                      QPointF(100, 82), QPointF(64, 118), QPointF(28, 82)]))
        painter.setPen(QPen(QColor(THEME.panel), 10, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        if kind == "innocent":
            painter.drawPolyline(QPolygonF([QPointF(39, 62), QPointF(57, 80), QPointF(89, 44)]))
        else:
            painter.drawLine(64, 36, 64, 68)
            painter.drawPoint(64, 88)
    elif kind == "hint":
        painter.setBrush(QColor(THEME.not_provable))
        painter.drawEllipse(QRectF(30, 12, 68, 68))
        painter.drawLine(46, 77, 48, 100)
        painter.drawLine(82, 77, 80, 100)
        painter.drawLine(48, 100, 80, 100)
        painter.drawLine(54, 114, 74, 114)
    else:
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(color))
        painter.drawRoundedRect(QRectF(28, 18, 24, 92), 8, 8)
        painter.drawRoundedRect(QRectF(76, 18, 24, 92), 8, 8)
    painter.end()
    return image


def generate_icons(output_dir: Path | None = None) -> None:
    """Generate all shipped icons without a third-party imaging dependency."""
    application = _application()
    output = output_dir or resource_path("assets/icons")
    output.mkdir(parents=True, exist_ok=True)
    for kind in ("app", "criminal", "innocent", "hint", "pause"):
        if not _draw_icon(kind).save(str(output / f"{kind}.png")):
            raise OSError(f"Could not save {kind} icon.")


def _parse_margin(value: str) -> Margin:
    """Parse a shared margin or explicit left,top,right,bottom values."""
    try:
        parts = tuple(int(part) for part in value.split(","))
        margin: Margin = parts[0] if len(parts) == 1 else parts
        _margins(margin)
        return margin
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from error


def main(argv: Sequence[str] | None = None) -> int:
    """Run the asset workflow and return a nonzero exit code on any mismatch."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--mode", choices=("auto", "grid"), default="auto")
    parser.add_argument("--rows", type=int)
    parser.add_argument("--cols", type=int)
    parser.add_argument("--margin", type=_parse_margin, default=0, help="M or left,top,right,bottom")
    parser.add_argument("--gutter", type=int, default=0)
    parser.add_argument("--remove-bg", action="store_true")
    parser.add_argument("--size", type=int, default=256)
    parser.add_argument("--expected", type=int, default=56)
    options = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    try:
        slice_faces(options.input, options.output, rows=options.rows, cols=options.cols,
                    margin=options.margin, gutter=options.gutter, remove_bg=options.remove_bg,
                    size=options.size, expected=options.expected, mode=options.mode)
        generate_icons()
    except (OSError, ValueError) as error:
        LOGGER.error("Face slicing stopped: %s", error)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
