# SmartStretch — Interactive ImageViewer with Resizable, Draggable & Rotatable Crop Frame
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations
import math
from typing import Optional, Tuple

from PySide6.QtCore import Qt, QPoint, QPointF, QRectF, Signal
from PySide6.QtGui import (
    QColor, QFont, QImage, QPainter, QPainterPath, QPen, QPixmap, QWheelEvent,
)
from PySide6.QtWidgets import (
    QGraphicsPixmapItem, QGraphicsRectItem, QGraphicsScene, QGraphicsView,
)


class CropOverlayItem(QGraphicsRectItem):
    """Zuschnittrahmen mit abgedunkeltem Außenbereich, Drittel-Raster, 8 Anfassern & Pixel/Winkel-Badge."""

    def __init__(self):
        super().__init__()
        self.full_w = self.full_h = 0
        self.scene_w = self.scene_h = 1
        self.angle_deg: float = 0.0

    def boundingRect(self) -> QRectF:
        # Größerer Zeichenbereich für die äußere Dimming-Maske & das Badge oberhalb
        return QRectF(0, 0, max(1, self.scene_w), max(1, self.scene_h)).adjusted(-60, -60, 60, 60)

    def paint(self, painter: QPainter, option, widget=None) -> None:
        r = self.rect().normalized()
        if r.width() < 2 or r.height() < 2:
            return

        # 1) Bereich außerhalb des Rahmens halbtransparent abdunkeln
        scene_box = QRectF(0.0, 0.0, float(self.scene_w), float(self.scene_h))
        shade = QPainterPath()
        shade.setFillRule(Qt.OddEvenFill)
        shade.addRect(scene_box)
        shade.addRect(r)
        painter.fillPath(shade, QColor(10, 12, 18, 145))

        # 2) Drittel-Raster
        grid_pen = QPen(QColor(255, 220, 100, 110), 1, Qt.DotLine)
        grid_pen.setCosmetic(True)
        painter.setPen(grid_pen)
        for k in (1.0 / 3.0, 2.0 / 3.0):
            painter.drawLine(QPointF(r.left() + r.width() * k, r.top()), QPointF(r.left() + r.width() * k, r.bottom()))
            painter.drawLine(QPointF(r.left(), r.top() + r.height() * k), QPointF(r.right(), r.top() + r.height() * k))

        # 3) Äußerer gelber Rahmen
        pen = QPen(QColor(255, 215, 0), 2, Qt.DashLine)
        pen.setCosmetic(True)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawRect(r)

        # 4) 8 Anfasser-Punkte (4 Ecken + 4 Kantenmitten) in Bildschirm-Pixeln zeichnen
        pts = [
            r.topLeft(), r.topRight(), r.bottomLeft(), r.bottomRight(),
            QPointF(r.center().x(), r.top()), QPointF(r.center().x(), r.bottom()),
            QPointF(r.left(), r.center().y()), QPointF(r.right(), r.center().y()),
        ]
        painter.save()
        wt = painter.worldTransform()
        painter.resetTransform()
        painter.setBrush(QColor(255, 215, 0))
        painter.setPen(QPen(QColor(20, 22, 30), 1.5))
        for pt in pts:
            sp = wt.map(pt)
            painter.drawRect(QRectF(sp.x() - 4.0, sp.y() - 4.0, 8.0, 8.0))

        # 5) Pixel- & Winkel-Badge oben links
        if self.full_w > 0 and self.scene_w > 0:
            pw = max(1, int(round(r.width() * self.full_w / self.scene_w)))
            ph = max(1, int(round(r.height() * self.full_h / self.scene_h)))
            ang = f" · {self.angle_deg:+.1f}°" if abs(self.angle_deg) >= 0.05 else ""
            txt = f"{pw} × {ph} px{ang}"
            tl = wt.map(r.topLeft())
            painter.setFont(QFont("Segoe UI", 9, QFont.Bold))
            fm = painter.fontMetrics()
            box = QRectF(tl.x(), max(4.0, tl.y() - fm.height() - 10), fm.horizontalAdvance(txt) + 14, fm.height() + 6)
            painter.fillRect(box, QColor(18, 20, 28, 225))
            painter.setPen(QColor(255, 215, 80))
            painter.drawText(box, Qt.AlignCenter, txt)
        painter.restore()


class ImageViewer(QGraphicsView):
    pixelClicked = Signal(int, int)
    cropDrawn = Signal(int, int, int, int)   # (left, top, right, bottom) in Original-Pixeln
    angleChanged = Signal(float)             # Live-Drehwinkel in Grad (-180..180)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self._pix_item = QGraphicsPixmapItem()
        self._pix_item.setTransformationMode(Qt.SmoothTransformation)
        self._scene.addItem(self._pix_item)

        self._crop_item = CropOverlayItem()
        self._crop_item.setVisible(False)
        self._crop_item.setZValue(10)
        self._scene.addItem(self._crop_item)

        self.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setBackgroundBrush(QColor(18, 19, 24))
        self.setFocusPolicy(Qt.NoFocus)
        self.setMouseTracking(True)
        self.viewport().setMouseTracking(True)

        self._is_fit = True
        self._img_shape: Optional[Tuple[int, int]] = None
        self._full_size: Optional[Tuple[int, int]] = None
        self._press_pos: Optional[QPoint] = None

        self._free_crop = False
        self._aspect_lock: Optional[float] = None
        self._angle_deg: float = 0.0

        # Interaktions-Zustand für Ecken/Kanten/Verschieben/Drehen
        self._drag_action: Optional[str] = None
        self._drag_origin: Optional[QPointF] = None
        self._drag_start_rect: Optional[QRectF] = None
        self._rot_start_mouse_ang: float = 0.0
        self._rot_start_deg: float = 0.0

    # --- Konfiguration ---

    def set_free_crop_mode(self, enabled: bool) -> None:
        self._free_crop = enabled
        self._drag_action = None
        if enabled:
            self.setDragMode(QGraphicsView.NoDrag)
            self.viewport().setCursor(Qt.CrossCursor)
        else:
            self.setDragMode(QGraphicsView.ScrollHandDrag)
            self.viewport().setCursor(Qt.OpenHandCursor)

    def set_aspect_lock(self, ratio: Optional[float]) -> None:
        """Sperrt Seitenverhältnis (width / height) oder None für frei."""
        self._aspect_lock = ratio
        if ratio is not None and self._crop_item.isVisible() and self._img_shape is not None:
            r = self._crop_item.rect().normalized()
            cx, cy = r.center().x(), r.center().y()
            w, h = r.width(), r.height()
            if w / max(1.0, h) > ratio:
                w = h * ratio
            else:
                h = w / ratio
            dw, dh = self._img_shape
            w = min(w, float(dw))
            h = min(h, float(dh))
            if w / max(1.0, h) > ratio:
                w = h * ratio
            else:
                h = w / ratio
            nx = max(0.0, min(dw - w, cx - w / 2.0))
            ny = max(0.0, min(dh - h, cy - h / 2.0))
            self._crop_item.setRect(QRectF(nx, ny, w, h))
            self._emit_crop_margins()
            self.viewport().update()

    def set_rotation_preview(self, angle_deg: float) -> None:
        """Dreht das Vorschaubild live um seinen Mittelpunkt (im Uhrzeigersinn, exakt passend zu warpAffine)."""
        self._angle_deg = float(angle_deg)
        self._crop_item.angle_deg = self._angle_deg
        if self._img_shape is not None:
            w, h = self._img_shape
            self._pix_item.setTransformOriginPoint(w / 2.0, h / 2.0)
            self._pix_item.setRotation(self._angle_deg)
        self._crop_item.update()
        self.viewport().update()

    def set_rgb8(self, rgb, full_size: Optional[Tuple[int, int]] = None, keep_view: bool = False) -> None:
        if rgb is None:
            self._pix_item.setPixmap(QPixmap())
            self._crop_item.setVisible(False)
            self._img_shape = None
            self.viewport().update()
            return
        h, w, _ = rgb.shape
        qimg = QImage(rgb.tobytes(), w, h, w * 3, QImage.Format_RGB888).copy()
        size_changed = self._img_shape != (w, h)
        self._img_shape = (w, h)
        self._full_size = full_size or (w, h)
        self._crop_item.scene_w, self._crop_item.scene_h = w, h
        self._crop_item.full_w, self._crop_item.full_h = self._full_size
        self._pix_item.setPixmap(QPixmap.fromImage(qimg))
        self._pix_item.setTransformOriginPoint(w / 2.0, h / 2.0)
        self._pix_item.setRotation(self._angle_deg)
        self._pix_item.update()
        self._scene.setSceneRect(0, 0, w, h)
        if not keep_view or size_changed or self._is_fit:
            self.fit_view()
        self.viewport().update()

    def set_crop_overlay(self, rect) -> None:
        if rect is None or rect.is_empty or not self._full_size or not self._img_shape:
            self._crop_item.setVisible(False)
            self.viewport().update()
            return
        fw, fh = self._full_size
        dw, dh = self._img_shape
        sx, sy = dw / max(1, fw), dh / max(1, fh)
        self._crop_item.setRect(QRectF(
            rect.left * sx, rect.top * sy,
            max(1.0, (fw - rect.left - rect.right) * sx),
            max(1.0, (fh - rect.top - rect.bottom) * sy),
        ))
        self._crop_item.setVisible(True)
        self.viewport().update()

    # --- Zoom ---

    def fit_view(self) -> None:
        if self._img_shape is None:
            return
        self._is_fit = True
        self.resetTransform()
        self.fitInView(QRectF(0, 0, self._img_shape[0], self._img_shape[1]), Qt.KeepAspectRatio)

    def zoom_1to1(self) -> None:
        if self._img_shape is None:
            return
        self._is_fit = False
        self.resetTransform()

    def zoom_by(self, factor: float) -> None:
        if self._img_shape is None:
            return
        self._is_fit = False
        self.scale(factor, factor)

    def wheelEvent(self, event: QWheelEvent) -> None:
        if self._img_shape is not None:
            self.zoom_by(1.2 if event.angleDelta().y() > 0 else 1.0 / 1.2)

    # --- Hit-Testing & Interaktive Crop-/Rotations-Steuerung ---

    def _hit_test(self, view_pt: QPoint) -> Optional[str]:
        """Erkennt Ecke, Kante, Innenbereich oder Außen-Drehzone des sichtbaren Crop-Rahmens."""
        if not self._crop_item.isVisible():
            return None
        r = self._crop_item.rect().normalized()
        if r.width() < 4 or r.height() < 4:
            return None

        tl = self.mapFromScene(r.topLeft())
        br = self.mapFromScene(r.bottomRight())
        vx, vy = float(view_pt.x()), float(view_pt.y())
        x0, y0, x1, y1 = float(tl.x()), float(tl.y()), float(br.x()), float(br.y())
        tol = 11.0

        near_l = abs(vx - x0) <= tol
        near_r = abs(vx - x1) <= tol
        near_t = abs(vy - y0) <= tol
        near_b = abs(vy - y1) <= tol
        in_x = (x0 - tol) <= vx <= (x1 + tol)
        in_y = (y0 - tol) <= vy <= (y1 + tol)

        if near_l and near_t:
            return "tl"
        if near_r and near_t:
            return "tr"
        if near_l and near_b:
            return "bl"
        if near_r and near_b:
            return "br"
        if near_l and in_y:
            return "l"
        if near_r and in_y:
            return "r"
        if near_t and in_x:
            return "t"
        if near_b and in_x:
            return "b"
        if x0 < vx < x1 and y0 < vy < y1:
            return "move"

        # Knapp außerhalb (bis 70 px um den Rahmen herum) → Live-Drehung (oder im Free-Crop überall außen!)
        pad = 70.0
        if self._free_crop or ((x0 - pad) <= vx <= (x1 + pad) and (y0 - pad) <= vy <= (y1 + pad)):
            return "rotate"
        return None

    def _cursor_for_hit(self, hit: Optional[str]):
        if hit in ("tl", "br"):
            return Qt.SizeFDiagCursor
        if hit in ("tr", "bl"):
            return Qt.SizeBDiagCursor
        if hit in ("l", "r"):
            return Qt.SizeHorCursor
        if hit in ("t", "b"):
            return Qt.SizeVerCursor
        if hit == "move":
            return Qt.SizeAllCursor
        if hit == "rotate":
            return Qt.PointingHandCursor
        return Qt.CrossCursor if self._free_crop else Qt.OpenHandCursor

    def _emit_crop_margins(self) -> None:
        if self._img_shape is None or self._full_size is None:
            return
        r = self._crop_item.rect().normalized()
        dw, dh = self._img_shape
        fw, fh = self._full_size
        sx, sy = fw / max(1, dw), fh / max(1, dh)
        self.cropDrawn.emit(
            max(0, int(round(r.left() * sx))),
            max(0, int(round(r.top() * sy))),
            max(0, int(round((dw - r.right()) * sx))),
            max(0, int(round((dh - r.bottom()) * sy))),
        )

    def _apply_resize(self, action: str, cur: QPointF) -> None:
        assert self._drag_start_rect is not None and self._img_shape is not None
        dw, dh = float(self._img_shape[0]), float(self._img_shape[1])
        r = QRectF(self._drag_start_rect)
        min_sz = 12.0
        cx = max(0.0, min(dw, cur.x()))
        cy = max(0.0, min(dh, cur.y()))

        if action == "move":
            assert self._drag_origin is not None
            dx = cur.x() - self._drag_origin.x()
            dy = cur.y() - self._drag_origin.y()
            nx = max(0.0, min(dw - r.width(), r.left() + dx))
            ny = max(0.0, min(dh - r.height(), r.top() + dy))
            self._crop_item.setRect(QRectF(nx, ny, r.width(), r.height()))
            return

        x0, y0, x1, y1 = r.left(), r.top(), r.right(), r.bottom()
        if "l" in action:
            x0 = min(cx, x1 - min_sz)
        if "r" in action:
            x1 = max(cx, x0 + min_sz)
        if "t" in action:
            y0 = min(cy, y1 - min_sz)
        if "b" in action:
            y1 = max(cy, y0 + min_sz)

        # Seitenverhältnis-Sperre beachten
        if self._aspect_lock is not None:
            ratio = self._aspect_lock
            w = max(min_sz, x1 - x0)
            h = max(min_sz, y1 - y0)
            if action in ("l", "r"):
                h = min(dh, w / ratio)
                w = h * ratio
                mid_y = 0.5 * (y0 + y1)
                y0 = max(0.0, min(dh - h, mid_y - h / 2.0))
                y1 = y0 + h
                if action == "l":
                    x0 = max(0.0, x1 - w)
                else:
                    x1 = min(dw, x0 + w)
            elif action in ("t", "b"):
                w = min(dw, h * ratio)
                h = w / ratio
                mid_x = 0.5 * (x0 + x1)
                x0 = max(0.0, min(dw - w, mid_x - w / 2.0))
                x1 = x0 + w
                if action == "t":
                    y0 = max(0.0, y1 - h)
                else:
                    y1 = min(dh, y0 + h)
            else:
                # Ecken-Ziehen: Anchor liegt an der gegenüberliegenden Ecke
                ax = r.right() if "l" in action else r.left()
                ay = r.bottom() if "t" in action else r.top()
                if w / max(1.0, h) > ratio:
                    h = w / ratio
                else:
                    w = h * ratio
                max_w = ax if "l" in action else (dw - ax)
                max_h = ay if "t" in action else (dh - ay)
                if w > max_w:
                    w = max_w; h = w / ratio
                if h > max_h:
                    h = max_h; w = h * ratio
                x0, x1 = (ax - w, ax) if "l" in action else (ax, ax + w)
                y0, y1 = (ay - h, ay) if "t" in action else (ay, ay + h)

        self._crop_item.setRect(QRectF(x0, y0, max(min_sz, x1 - x0), max(min_sz, y1 - y0)))

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self._img_shape is not None:
            vpt = event.position().toPoint()
            hit = self._hit_test(vpt)
            if hit is not None:
                self._drag_action = hit
                self._drag_origin = self.mapToScene(vpt)
                self._drag_start_rect = QRectF(self._crop_item.rect().normalized())
                if hit == "rotate":
                    c = self._drag_start_rect.center()
                    self._rot_start_mouse_ang = math.degrees(math.atan2(self._drag_origin.y() - c.y(), self._drag_origin.x() - c.x()))
                    self._rot_start_deg = self._angle_deg
                return

            if self._free_crop:
                pt = self.mapToScene(vpt)
                w, h = self._img_shape
                self._drag_action = "draw"
                self._drag_origin = QPointF(max(0.0, min(w, pt.x())), max(0.0, min(h, pt.y())))
                self._crop_item.setRect(QRectF(self._drag_origin, self._drag_origin))
                self._crop_item.setVisible(True)
                return

            self._press_pos = vpt
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        vpt = event.position().toPoint()
        if self._drag_action is not None and self._img_shape is not None:
            pt = self.mapToScene(vpt)
            dw, dh = float(self._img_shape[0]), float(self._img_shape[1])

            if self._drag_action == "draw" and self._drag_origin is not None:
                cx = max(0.0, min(dw, pt.x()))
                cy = max(0.0, min(dh, pt.y()))
                if self._aspect_lock is not None:
                    dx = cx - self._drag_origin.x()
                    dy = cy - self._drag_origin.y()
                    sx = 1.0 if dx >= 0 else -1.0
                    sy = 1.0 if dy >= 0 else -1.0
                    aw, ah = abs(dx), abs(dy)
                    if aw / max(1.0, ah) > self._aspect_lock:
                        ah = aw / self._aspect_lock
                    else:
                        aw = ah * self._aspect_lock
                    cx = max(0.0, min(dw, self._drag_origin.x() + sx * aw))
                    cy = max(0.0, min(dh, self._drag_origin.y() + sy * ah))
                self._crop_item.setRect(QRectF(self._drag_origin, QPointF(cx, cy)).normalized())
                self._emit_crop_margins()
                return

            if self._drag_action == "rotate" and self._drag_start_rect is not None:
                c = self._drag_start_rect.center()
                cur_ang = math.degrees(math.atan2(pt.y() - c.y(), pt.x() - c.x()))
                delta = cur_ang - self._rot_start_mouse_ang
                if delta > 180.0:
                    delta -= 360.0
                elif delta < -180.0:
                    delta += 360.0
                new_deg = max(-45.0, min(45.0, round((self._rot_start_deg + delta) * 10.0) / 10.0))
                self.set_rotation_preview(new_deg)
                self.angleChanged.emit(new_deg)
                return

            self._apply_resize(self._drag_action, pt)
            self._emit_crop_margins()
            return

        if self._img_shape is not None:
            self.viewport().setCursor(self._cursor_for_hit(self._hit_test(vpt)))
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self._img_shape is not None:
            if self._drag_action is not None:
                action = self._drag_action
                self._drag_action = None
                if action != "rotate":
                    r = self._crop_item.rect().normalized()
                    if r.width() > 8 and r.height() > 8:
                        self._emit_crop_margins()
                    elif action == "draw":
                        self._crop_item.setVisible(False)
                return

            if self._press_pos is not None:
                if (event.position().toPoint() - self._press_pos).manhattanLength() <= 4:
                    pos = self.mapToScene(event.position().toPoint())
                    ix, iy = int(pos.x()), int(pos.y())
                    if 0 <= ix < self._img_shape[0] and 0 <= iy < self._img_shape[1]:
                        self.pixelClicked.emit(ix, iy)
                self._press_pos = None
        super().mouseReleaseEvent(event)