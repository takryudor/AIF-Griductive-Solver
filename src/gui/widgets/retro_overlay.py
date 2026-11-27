"""The home screen's cached VHS backdrop, grain and timecode."""
from contextlib import contextmanager
from datetime import datetime
from functools import cache
from random import Random

from PySide6.QtCore import QElapsedTimer, QPointF, QRect, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics, QImage, QPainter, QPixmap, QRadialGradient
from PySide6.QtWidgets import QWidget

from ..theme.theme import META_TEXT, SPACING, THEME, ui_font

GRAIN_INTERVAL_MS = 100
TRACKING_INTERVAL_MS = (8000, 15000)
TRACKING_DURATION_MS = 150


@cache
def _make_texture_tiles() -> tuple[QPixmap, ...]:
    scanline = QPixmap(128, 4)
    scanline.fill(Qt.GlobalColor.transparent)
    painter = QPainter(scanline)
    stroke = QColor(Qt.GlobalColor.black)
    stroke.setAlphaF(0.05)
    painter.fillRect(0, 0, scanline.width(), 1, stroke)
    painter.end()

    random = Random(14003)
    size = 128
    shade_table = bytes([0] * 128 + [255] * 128)
    alpha_table = bytes(7 + (value & 127) % 6 for value in range(256))
    grain = []
    for _ in range(4):
        noise = random.randbytes(size * size)
        shades = noise.translate(shade_table)
        pixels = bytearray(size * size * 4)
        pixels[0::4] = pixels[1::4] = pixels[2::4] = shades
        pixels[3::4] = noise.translate(alpha_table)
        image = QImage(bytes(pixels), size, size, size * 4, QImage.Format.Format_RGBA8888)
        tile = QPixmap.fromImage(image)
        painter = QPainter(tile)
        painter.drawTiledPixmap(tile.rect(), scanline)
        painter.end()
        grain.append(tile)
    return tuple(grain)


class RetroOverlay(QWidget):
    tracking_changed = Signal(bool)

    def __init__(self, parent: QWidget, *, full_vhs: bool = True) -> None:
        super().__init__(parent)
        self._full_vhs = full_vhs
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.hide()

        self._font = ui_font("mono", META_TEXT)
        self._line_height = QFontMetrics(self._font).height()
        self._vignette = QPixmap()
        self._vignette_key: tuple[int, int, float, str] | None = None
        self._grain = ()
        self._frame = self._elapsed_ms = 0
        self.capture_suppressed = False
        self._clock = QElapsedTimer()
        self._second = -1
        self._counter = self._timestamp = ""
        self._random = Random()
        self._tracking = False
        self._tick = QTimer(self, interval=GRAIN_INTERVAL_MS)
        self._tick.timeout.connect(self._advance)
        self._next_tracking = QTimer(self, singleShot=True, timerType=Qt.TimerType.PreciseTimer)
        self._next_tracking.timeout.connect(self._start_tracking)
        self._end_tracking = QTimer(self, singleShot=True, interval=TRACKING_DURATION_MS,
                                   timerType=Qt.TimerType.PreciseTimer)
        self._end_tracking.timeout.connect(self._stop_tracking)

    def set_state(self, *, page_visible: bool, enabled: bool) -> None:
        if not self._full_vhs:
            self.setVisible(page_visible and enabled)
            return

        if page_visible and not self._clock.isValid():
            self._clock.start()
        elif not page_visible and self._clock.isValid():
            self._elapsed_ms += self._clock.elapsed()
            self._clock.invalidate()

        running = page_visible and enabled
        if running == self._tick.isActive():
            return
        if running:
            if not self._grain:
                self._grain = _make_texture_tiles()
            self._refresh_clock()
            self._rebuild_vignette()
            self.show()
            self.raise_()
            self._tick.start()
            self._schedule_tracking()
        else:
            self._tick.stop()
            self._next_tracking.stop()
            self._end_tracking.stop()
            self._set_tracking(False)
            self.hide()
        self.parentWidget().update()

    def reset(self) -> None:
        self.set_state(page_visible=False, enabled=False)
        self._elapsed_ms = self._frame = 0
        self._second = -1
        self._vignette = QPixmap()
        self._vignette_key = None

    @contextmanager
    def clean_capture(self):
        visible = self.isVisible()
        if visible:
            self.capture_suppressed = True
            self.hide()
            if self._tracking:
                self.tracking_changed.emit(False)
        try:
            yield
        finally:
            if visible:
                self.capture_suppressed = False
                self.show()
                if self._tracking:
                    self.tracking_changed.emit(True)

    def _refresh_clock(self) -> None:
        second = (self._elapsed_ms + self._clock.elapsed()) // 1000
        if second != self._second:
            self._second = second
            hours, remainder = divmod(second, 3600)
            minutes, seconds = divmod(remainder, 60)
            self._counter = f"REC  {hours:02}:{minutes:02}:{seconds:02}"
            self._timestamp = datetime.now().strftime("%Y-%m-%d  %H:%M:%S")

    def _advance(self) -> None:
        self._frame = (self._frame + 1) % len(self._grain)
        self._refresh_clock()
        self.update()

    def _schedule_tracking(self) -> None:
        self._next_tracking.start(self._random.randint(*TRACKING_INTERVAL_MS))

    def _start_tracking(self) -> None:
        self._set_tracking(True)
        self._end_tracking.start()

    def _stop_tracking(self) -> None:
        self._set_tracking(False)
        self._schedule_tracking()

    def _set_tracking(self, tracking: bool) -> None:
        if self._tracking != tracking:
            self._tracking = tracking
            self.tracking_changed.emit(tracking)

    def _rebuild_vignette(self) -> None:
        width, height = self.width(), self.height()
        if width <= 0 or height <= 0:
            self._vignette = QPixmap()
            self._vignette_key = None
            return
        dpr = max(1.0, float(self.devicePixelRatioF()))
        key = (width, height, dpr, THEME.bg)
        if self._vignette_key == key and not self._vignette.isNull():
            return
        pixmap = QPixmap(round(width * dpr), round(height * dpr))
        if pixmap.isNull():
            self._vignette = QPixmap()
            self._vignette_key = None
            return
        pixmap.setDevicePixelRatio(dpr)
        pixmap.fill(QColor(THEME.bg))
        painter = QPainter(pixmap)
        painter.scale(width, height)
        gradient = QRadialGradient(QPointF(0.5, 0.5), 0.71)
        gradient.setColorAt(0.50, Qt.GlobalColor.transparent)
        edge = QColor(Qt.GlobalColor.black)
        edge.setAlphaF(0.22)
        gradient.setColorAt(1.0, edge)
        painter.fillRect(0, 0, 1, 1, gradient)
        painter.resetTransform()
        painter.end()
        self._vignette = pixmap
        self._vignette_key = key

    def paint_backdrop(self, painter: QPainter) -> bool:
        self._rebuild_vignette()
        if self._vignette.isNull():
            return False
        painter.drawPixmap(0, 0, self._vignette)
        return True

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self._full_vhs and not self.isHidden():
            self._rebuild_vignette()

    def paintEvent(self, event) -> None:
        if not self._full_vhs:
            return
        painter = QPainter(self)
        painter.drawTiledPixmap(self.rect(), self._grain[self._frame])
        painter.setFont(self._font)
        painter.setPen(QColor(THEME.text_muted))
        left = SPACING[5]
        top = SPACING[4] + 36
        height = self._line_height
        counter = QRect(left + 15, top, self.width() - left - 15, height)
        timestamp = QRect(left, self.height() - SPACING[4] - height, self.width() - 2 * left, height)
        painter.drawText(counter, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self._counter)
        painter.drawText(timestamp, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, self._timestamp)
        if self._second % 2 == 0:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(THEME.criminal_border))
            painter.drawEllipse(left, top + (height - 7) // 2, 7, 7)
