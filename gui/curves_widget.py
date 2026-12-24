# Nebulastretch — Interactive VeraLux Curves Widget (PySide6)
# Derived from VeraLux Curves v1.0.1 by Riccardo Paterniti (GPL-3.0-or-later)

from __future__ import annotations
from typing import List, Optional
import numpy as np
from PySide6.QtCore import Qt, QPointF, Signal
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget

from utils.i18n import t
from core.veralux_engines import CurvesCore


class CurveEditorWidget(QWidget):
    curveChanged = Signal(float, float)  # (black_clip_pct, white_clip_pct)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(280, 260)
        self.setMouseTracking(True)

        self.points: List[List[float]] = [[0.0, 0.0], [1.0, 1.0]]
        self.lut_preview: Optional[np.ndarray] = None
        self.histogram_pdf: Optional[np.ndarray] = None
        self.histogram_display: Optional[np.ndarray] = None
        self.pipette_val: Optional[float] = None

        self.line_color = QColor(255, 255, 255)
        self.fill_color = QColor(255, 255, 255, 45)
        self.mode_type = "Standard"
        self.drag_idx = -1
        self.hover_idx = -1

        self.range_enabled = False
        self.range_min = 0.0
        self.range_max = 1.0

        self.setToolTip(t(
            "Linksklick: Punkt setzen / ziehen\n"
            "Rechtsklick: Punkt löschen\n"
            "Klick ins Vorschaubild: Pipette zeigt exakten Tonwert"
        ))
        self._recalc_lut()

    def set_config(self, color: QColor, mode: str = "Standard") -> None:
        self.line_color = color
        self.fill_color = QColor(color)
        self.fill_color.setAlpha(45)
        self.mode_type = mode
        self.update()

    def load_points(self, points: List[List[float]]) -> None:
        self.points = [list(p) for p in points]
        self._recalc_lut()

    def set_histogram(self, pdf: Optional[np.ndarray]) -> None:
        self.histogram_pdf = pdf
        self._recalc_lut()

    def set_pipette(self, val: Optional[float]) -> None:
        self.pipette_val = val
        self.update()

    def set_range(self, enabled: bool, mn: float, mx: float) -> None:
        self.range_enabled = enabled
        self.range_min = mn
        self.range_max = mx
        self.update()

    def _recalc_lut(self) -> None:
        self.lut_preview = CurvesCore.generate_lut(self.points, size=256)
        b_clip, w_clip = 0.0, 0.0
        if self.histogram_pdf is not None and np.sum(self.histogram_pdf) > 0:
            n_bins = len(self.histogram_pdf)
            idx = np.clip((self.lut_preview * (n_bins - 1)).astype(int), 0, n_bins - 1)
            disp = np.zeros(n_bins, dtype=np.float32)
            np.add.at(disp, idx, self.histogram_pdf)
            x = np.linspace(-7, 7, 15)
            ker = np.exp(-0.5 * (x / 2.5) ** 2)
            ker /= ker.sum()
            disp = np.convolve(disp, ker, mode="same")
            mx = float(np.max(disp))
            self.histogram_display = disp / mx if mx > 0 else disp
            b_clip = float(np.sum(self.histogram_pdf[self.lut_preview <= 1e-3]) * 100.0)
            w_clip = float(np.sum(self.histogram_pdf[self.lut_preview >= 1.0 - 1e-3]) * 100.0)
        else:
            self.histogram_display = None
        self.curveChanged.emit(max(0.0, min(100.0, b_clip)), max(0.0, min(100.0, w_clip)))
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()

        if self.mode_type in ("Saturation", "Chrominance"):
            grad = QLinearGradient(0, h, 0, 0)
            grad.setColorAt(0.0, QColor(24, 24, 28))
            grad.setColorAt(1.0, QColor(45, 30, 70) if self.mode_type == "Saturation" else QColor(70, 42, 28))
            p.fillRect(0, 0, w, h, QBrush(grad))
        else:
            p.fillRect(0, 0, w, h, QColor(24, 24, 28))

        # Grid
        p.setPen(QPen(QColor(60, 60, 65), 1, Qt.DotLine))
        for i in range(1, 4):
            p.drawLine(int(i * 0.25 * w), 0, int(i * 0.25 * w), h)
            p.drawLine(0, int(i * 0.25 * h), w, int(i * 0.25 * h))
        p.setPen(QPen(QColor(80, 80, 88), 1))
        p.drawLine(0, h, w, 0)

        # Excluded Luminance Zones
        if self.range_enabled:
            dim = QColor(18, 18, 22, 175)
            if self.range_min > 0.0:
                p.fillRect(0, 0, int(self.range_min * w), h, dim)
            if self.range_max < 1.0:
                mx_x = int(self.range_max * w)
                p.fillRect(mx_x, 0, w - mx_x, h, dim)
            p.setPen(QPen(QColor(255, 170, 0, 170), 2, Qt.DashLine))
            if self.range_min > 0.0:
                p.drawLine(int(self.range_min * w), 0, int(self.range_min * w), h)
            if self.range_max < 1.0:
                p.drawLine(int(self.range_max * w), 0, int(self.range_max * w), h)

        # Histogram
        if self.histogram_display is not None:
            step = w / len(self.histogram_display)
            path = QPainterPath()
            path.moveTo(0, h)
            for i, val in enumerate(self.histogram_display):
                path.lineTo(i * step, h - val * h * 0.88)
            path.lineTo(w, h)
            path.closeSubpath()
            p.setBrush(self.fill_color)
            p.setPen(Qt.NoPen)
            p.drawPath(path)

        # Curve
        if self.lut_preview is not None:
            path = QPainterPath()
            path.moveTo(0, h - self.lut_preview[0] * h)
            for i, val in enumerate(self.lut_preview):
                path.lineTo((i / 255.0) * w, h - val * h)
            p.setPen(QPen(self.line_color, 2))
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)

        # Control Points
        for i, (nx, ny) in enumerate(self.points):
            sx, sy = nx * w, h - ny * h
            active = (i == self.hover_idx or i == self.drag_idx)
            r = 6 if active else 4
            if active:
                g = QRadialGradient(sx, sy, r + 4)
                g.setColorAt(0, self.line_color)
                g.setColorAt(1, Qt.transparent)
                p.setBrush(g)
                p.setPen(Qt.NoPen)
                p.drawEllipse(QPointF(sx, sy), r + 4, r + 4)
            p.setBrush(QColor(20, 20, 20))
            p.setPen(QPen(self.line_color, 2))
            p.drawEllipse(QPointF(sx, sy), r, r)

        # Pipette
        if self.pipette_val is not None and self.lut_preview is not None:
            px = self.pipette_val * w
            p.setPen(QPen(QColor(255, 255, 255, 180), 1, Qt.DashLine))
            p.drawLine(int(px), 0, int(px), h)
            idx = max(0, min(255, int(self.pipette_val * 255)))
            p.setBrush(self.line_color)
            p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(px, h - self.lut_preview[idx] * h), 4, 4)

    def mousePressEvent(self, event) -> None:
        w, h = self.width(), self.height()
        nx = max(0.0, min(1.0, event.position().x() / max(1, w)))
        ny = max(0.0, min(1.0, 1.0 - event.position().y() / max(1, h)))
        clicked = next((i for i, (px, py) in enumerate(self.points) if abs(px - nx) < 0.05 and abs(py - ny) < 0.05), -1)

        if event.button() == Qt.LeftButton:
            if clicked != -1:
                self.drag_idx = clicked
            else:
                self.points.append([nx, ny])
                self.points.sort(key=lambda pt: pt[0])
                self.drag_idx = next((i for i, pt in enumerate(self.points) if pt[0] == nx), -1)
            self._recalc_lut()
        elif event.button() == Qt.RightButton:
            if 0 < clicked < len(self.points) - 1:
                self.points.pop(clicked)
                self.hover_idx = -1
                self._recalc_lut()

    def mouseMoveEvent(self, event) -> None:
        w, h = self.width(), self.height()
        nx = max(0.0, min(1.0, event.position().x() / max(1, w)))
        ny = max(0.0, min(1.0, 1.0 - event.position().y() / max(1, h)))
        if self.drag_idx != -1:
            idx = self.drag_idx
            min_x = 0.0 if idx == 0 else self.points[idx - 1][0] + 0.005
            max_x = 1.0 if idx == len(self.points) - 1 else self.points[idx + 1][0] - 0.005
            self.points[idx] = [max(min_x, min(max_x, nx)), ny]
            self._recalc_lut()
        else:
            self.hover_idx = next((i for i, (px, py) in enumerate(self.points) if abs(px - nx) < 0.05 and abs(py - ny) < 0.05), -1)
            self.update()

    def mouseReleaseEvent(self, event) -> None:
        self.drag_idx = -1
        self.update()