"""Face slicing and runtime fallbacks use real Qt images and temporary files."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication


@pytest.fixture(scope="module", autouse=True)
def face_app() -> QApplication:
    """Keep one GUI application alive while rendering pixmaps and labels."""
    return QApplication.instance() or QApplication([])


def _sheet(path: Path) -> Path:
    """Create four distinct ring drawings with enclosed white interiors."""
    image = QImage(120, 100, QImage.Format.Format_RGBA8888)
    image.fill(Qt.GlobalColor.white)
    painter = QPainter(image)
    painter.setPen(Qt.GlobalColor.black)
    for x, y, color in ((10, 10, Qt.red), (70, 10, Qt.blue),
                         (10, 60, Qt.green), (70, 60, Qt.magenta)):
        painter.fillRect(x, y, 30, 30, color)
        painter.fillRect(x + 10, y + 10, 10, 10, Qt.white)
    painter.end()
    assert image.save(str(path))
    return path


def _slice(*args: object, **kwargs: object) -> list[Path]:
    """Import lazily so missing implementation produces an explicit red test."""
    from src.gui.tools.slice_faces import slice_faces

    return slice_faces(*args, **kwargs)


@pytest.mark.parametrize("grid", [True, False])
def test_slicing_finds_every_figure_and_keeps_enclosed_white(tmp_path: Path,
                                                           grid: bool) -> None:
    """Wrong grouping, alpha flooding, or stretching changes real image pixels."""
    source = _sheet(tmp_path / "sheet.png")
    options = {"rows": 2, "cols": 2} if grid else {}
    outputs = _slice(source, tmp_path / "out", expected=4, size=64,
                     remove_bg=True, **options)
    assert [path.name for path in outputs] == [f"face_{i:02}.png" for i in range(1, 5)]
    for output in outputs:
        image = QImage(str(output))
        assert (image.width(), image.height()) == (64, 64)
        assert image.hasAlphaChannel()
        assert image.pixelColor(0, 0).alpha() == 0
        assert image.pixelColor(32, 32) == QColor(Qt.GlobalColor.white)
    assert (tmp_path / "out" / "_contact_sheet.png").is_file()


def test_slicing_count_mismatch_writes_nothing(tmp_path: Path) -> None:
    """An incomplete sheet must never produce a plausible padded asset set."""
    source = _sheet(tmp_path / "sheet.png")
    output = tmp_path / "out"
    with pytest.raises(ValueError, match=r"[Ff]ound 4.*expected 5"):
        _slice(source, output, expected=5)
    assert not output.exists()


@pytest.mark.parametrize("grid", [True, False])
def test_empty_grid_cell_is_not_counted_as_a_face(tmp_path: Path, grid: bool) -> None:
    """A grid with an absent drawing reports the observed count, not slot count."""
    source = _sheet(tmp_path / "sheet.png")
    image = QImage(str(source))
    painter = QPainter(image)
    painter.fillRect(60, 50, 60, 50, Qt.GlobalColor.white)
    painter.end()
    image.save(str(source))
    options = {"rows": 2, "cols": 2} if grid else {}
    with pytest.raises(ValueError, match="Found 3.*expected 4"):
        _slice(source, tmp_path / "out", expected=4, **options)
    assert not (tmp_path / "out").exists()


def test_slicing_is_idempotent_and_preserves_source(tmp_path: Path) -> None:
    """Rerunning the exact command must preserve source and output bytes."""
    source = _sheet(tmp_path / "sheet.png")
    before = source.read_bytes()
    outputs = _slice(source, tmp_path / "out", expected=4, remove_bg=True)
    first = {path.name: path.read_bytes() for path in outputs}
    _slice(source, tmp_path / "out", expected=4, remove_bg=True)
    assert first == {path.name: path.read_bytes() for path in outputs}
    assert source.read_bytes() == before


def test_constant_scanner_border_is_excluded_from_portraits(tmp_path: Path) -> None:
    """A uniform scanner edge must not be duplicated as ink beside every face."""
    clean = _sheet(tmp_path / "clean.png")
    clean_outputs = _slice(clean, tmp_path / "clean", expected=4, remove_bg=True)
    bordered = QImage(str(clean))
    painter = QPainter(bordered)
    painter.fillRect(119, 0, 1, 100, Qt.GlobalColor.darkGray)
    for y in range(0, 100, 7):
        painter.setPen(QColor(130, 130, 130))
        painter.drawPoint(119, y)
    painter.end()
    bordered.save(str(tmp_path / "bordered.png"))
    outputs = _slice(tmp_path / "bordered.png", tmp_path / "bordered", expected=4,
                     remove_bg=True)
    assert [path.read_bytes() for path in outputs] == [path.read_bytes() for path in clean_outputs]


def test_shipped_manifest_has_56_unique_existing_rgba_images() -> None:
    """Broken roster mappings or absent shipped images make deployment fail."""
    from src.gui.services.resources import resource_path
    from src.gui.mock.roster import ROSTER

    root = resource_path("assets/faces")
    manifest = json.loads((root / "manifest.json").read_text())
    assert len(manifest) == len({entry["id"] for entry in manifest}) == 56
    assert len({entry["character"] for entry in manifest}) == 56
    assert len({entry["file"] for entry in manifest}) == 56
    assert [(entry["id"], entry["character"]) for entry in manifest] == [
        (character.face_id, character.name) for character in ROSTER]
    assert len({hashlib.sha256((root / entry["file"]).read_bytes()).digest()
                for entry in manifest}) == 56
    for entry in manifest:
        image = QImage(str(root / entry["file"]))
        assert image.size().width() == image.size().height() == 256
        assert image.hasAlphaChannel()
    assert hashlib.sha256((root / "source/faces_sheet.jpg").read_bytes()).hexdigest() == (
        "1d92742fa3359dd58048c39883304417f43b4a9c864f133df7188a5bda8691d9")


def _repository_root(path: Path) -> Path:
    """Build a small independent repository suitable for destructive file tests."""
    path.mkdir()
    image = QImage(32, 32, QImage.Format.Format_RGBA8888)
    image.fill(Qt.GlobalColor.red)
    assert image.save(str(path / "face_01.png"))
    (path / "manifest.json").write_text(json.dumps([
        {"id": "face_01", "file": "face_01.png", "character": "Arlo"},
        {"id": "face_02", "file": "missing.png", "character": "Bela"},
        {"id": "face_03", "file": "corrupt.png", "character": "Ciro"}]))
    (path / "corrupt.png").write_text("invalid image")
    return path


def test_missing_and_corrupt_faces_fall_back_without_warning_spam(
        tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    """Missing assets produce usable deterministic placeholders and one report."""
    from src.gui.services.face_repository import FaceRepository

    root = _repository_root(tmp_path / "faces")
    repository = FaceRepository(root)
    for face_id in ("face_02", "face_03", "unknown"):
        for _ in range(3):
            assert not repository.pixmap(face_id, "Bela", 64).isNull()
    assert len(caplog.records) == 1
    assert "missing.png" in caplog.text and "corrupt.png" in caplog.text
    (root / "face_01.png").unlink()
    repository.reload()
    assert not repository.pixmap("face_01", "Arlo", 64).isNull()
    assert len(caplog.records) == 2


def test_face_cache_respects_state_name_resize_and_reload(tmp_path: Path) -> None:
    """Cache reuse must not leak a different name, status, or old source image."""
    from src.gui.services.face_repository import FaceRepository

    root = _repository_root(tmp_path / "faces")
    repository = FaceRepository(root)
    first = repository.pixmap("face_01", "Arlo", 64, "criminal")
    assert repository.pixmap("face_01", "Arlo", 64, "criminal").cacheKey() == first.cacheKey()
    hidden = repository.pixmap("face_01", "Arlo", 64, "hidden").toImage()
    center = hidden.pixelColor(32, 32)
    assert center.red() == center.green() == center.blue()
    assert 105 <= center.alpha() <= 125
    assert repository.pixmap("missing", "Arlo", 64).cacheKey() != (
        repository.pixmap("missing", "Bela", 64).cacheKey())
    repository.clear_scaled()
    assert repository.pixmap("face_01", "Arlo", 64, "criminal").cacheKey() != first.cacheKey()
    replacement = QImage(32, 32, QImage.Format.Format_RGBA8888)
    replacement.fill(Qt.GlobalColor.blue)
    replacement.save(str(root / "face_01.png"))
    repository.reload()
    assert repository.pixmap("face_01", "Arlo", 64, "criminal").toImage().pixelColor(32, 32).blue() == 255


def test_scaled_cache_is_bounded(tmp_path: Path) -> None:
    """Repeated resize events must not retain unbounded platform pixmaps."""
    from src.gui.services.face_repository import FaceRepository

    repository = FaceRepository(_repository_root(tmp_path / "faces"))
    first = repository.pixmap("face_01", "Arlo", 32)
    for number in range(600):
        repository.pixmap("unknown", f"Name {number}", 32)
    assert repository.pixmap("face_01", "Arlo", 32).cacheKey() != first.cacheKey()
