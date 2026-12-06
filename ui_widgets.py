from __future__ import annotations
from typing import Callable, Optional, Tuple

from PySide6.QtCore import Qt, QPoint, QPointF, QRectF, QThread, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient, QWheelEvent
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog,
    QFormLayout, QGraphicsPixmapItem, QGraphicsRectItem, QGraphicsScene,
    QGraphicsView, QHBoxLayout, QLabel, QLineEdit, QProgressBar, QPushButton,
    QSlider, QTextBrowser, QVBoxLayout, QWidget,
)

from logger_setup import get_logger

APP_VERSION = "0.5"

STYLESHEET = """
QMainWindow, QWidget {
    background-color: #181920; color: #e6e7ee;
    font-family: "Segoe UI", sans-serif; font-size: 10.5pt;
}
QGroupBox {
    background-color: #21232e; border: 1px solid #323548;
    border-radius: 8px; margin-top: 10px; padding: 10px;
}
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 6px; color: #8f96ff; font-weight: bold; }
QLabel#StepTitle { font-size: 14.5pt; font-weight: bold; color: #ffffff; }
QLabel#StepSub { color: #a6aac2; font-size: 9.8pt; }

QPushButton {
    background-color: #323546; color: #eef0f8; border: 1px solid #454961;
    border-radius: 6px; padding: 7px 11px; font-weight: 600;
}
QPushButton:hover { background-color: #3f4359; border-color: #6c63ff; }
QPushButton:disabled { background-color: #252734; color: #676b80; border-color: #2e3142; }
QPushButton#PrimaryBtn { background-color: #6c63ff; border: 1px solid #837bff; color: #ffffff; }
QPushButton#PrimaryBtn:hover { background-color: #7c74ff; }
QPushButton#GoldBtn { background-color: #3b3522; border: 1px solid #f0b429; color: #ffd978; }
QPushButton#GoldBtn:hover { background-color: #4f462b; }
QPushButton#GreenBtn { background-color: #23693d; border: 1px solid #3ca160; color: #ffffff; }
QPushButton#GreenBtn:hover { background-color: #2c824c; }
QPushButton#DangerBtn { background-color: #6e2626; border: 1px solid #9e3838; color: #ffffff; }
QPushButton#DangerBtn:hover { background-color: #852f2f; }

QPushButton#StepPill {
    min-width: 30px; max-width: 30px; min-height: 30px; max-height: 30px;
    border-radius: 15px; padding: 0px; font-size: 10pt; font-weight: bold;
    background-color: #292c3a; border: 1px solid #3d4157; color: #b0b4cc;
}
QPushButton#StepPill:hover { border-color: #8f96ff; color: #ffffff; }
QPushButton#StepPill[active="true"] { background-color: #6c63ff; border: 2px solid #a8a3ff; color: #ffffff; }
QPushButton#StepPill[done="true"] { background-color: #274f38; border: 1px solid #4ca871; color: #d7ffe7; }

QComboBox, QLineEdit, QSpinBox, QDoubleSpinBox {
    background-color: #191b24; border: 1px solid #3f435a; border-radius: 5px; padding: 4px 6px; color: #ffffff;
}
QSlider::groove:horizontal { background: #36394c; height: 6px; border-radius: 3px; }
QSlider::handle:horizontal {
    background: #8b84ff; width: 16px; height: 16px; margin: -5px 0; border-radius: 8px; border: 1px solid #ffffff;
}
QPlainTextEdit {
    background-color: #121318; border: 1px solid #2e3142; border-radius: 6px;
    color: #9be89b; font-family: Consolas, monospace; font-size: 9.5pt;
}
QTabWidget::pane { border: 1px solid #323548; border-radius: 6px; background: #21232e; }
QTabBar::tab {
    background: #282a38; color: #b5b9d1; padding: 6px 10px;
    border-top-left-radius: 6px; border-top-right-radius: 6px; margin-right: 2px; font-size: 9.8pt;
}
QTabBar::tab:selected { background: #6c63ff; color: #ffffff; font-weight: bold; }
"""

STEP_INFO = [
    ("1. Dateien laden", "Draco-SHO-Datei, einzelnen Dualband-Stack (HO) oder zwei getrennte Stacks (SO + HO) öffnen."),
    ("2. Zuschnitt & Ausrichtung", "Stacking-Ränder per Hybrid Auto-Crop, Prozentwert oder freiem Rahmen entfernen und drehen."),
    ("3. Hintergrundabzug", "Gradienten mit integriertem AutoGradientRemoval oder optional GraXpert entfernen."),
    ("4. Dekonvolution (BlurX)", "Lineare Schärfung für runde Sterne und feine Nebelstrukturen."),
    ("5. Rauschreduzierung (NoiseX)", "Lineare Entrauschung vor dem Entsternen und Strecken."),
    ("6. Sternentfernung (linear)", "StarXTerminator auf linearen Daten – sichert echte lineare Sterne für Schritt 9."),
    ("7. Strecken (HDR, Galerie & HMS)", "Optional Kern zähmen (HDR), 6er Stretch-Vergleich oder manuelles Feintuning mit VeraLux HMS."),
    ("8. Farbe, Paletten & Feinschliff", "Paletten-Tuner, stapelbarer Feinschliff, VeraLux Curves sowie BlurX & NoiseX."),
    ("9. Sterne einsetzen (StarComposer)", "VeraLux StarComposer v2.1.1 setzt die echten linearen Sterne zurück."),
    ("10. Export & Feinzuschnitt", "Letzter Bildausschnitt, finaler BlurX-Schliff und Export als TIFF, FITS, PNG oder JPEG."),
]


class NebulaSplash(QWidget):
    def __init__(self):
        super().__init__(None, Qt.SplashScreen | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(460, 290)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 26, 28, 22)
        lay.setSpacing(6)
        lay.addSpacing(96)

        title = QLabel("SmartStretch")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size: 22pt; font-weight: bold; color: #ffffff; background: transparent;")
        lay.addWidget(title)

        ver = QLabel(f"Version {APP_VERSION}  ·  Schmalband- & VeraLux-Workflow")
        ver.setAlignment(Qt.AlignCenter)
        ver.setStyleSheet("font-size: 10pt; color: #9ea3be; background: transparent;")
        lay.addWidget(ver)

        lay.addSpacing(14)
        self.pbar = QProgressBar()
        self.pbar.setRange(0, 100); self.pbar.setValue(5); self.pbar.setTextVisible(False); self.pbar.setFixedHeight(6)
        self.pbar.setStyleSheet("QProgressBar { background: #262938; border: none; border-radius: 3px; }"
                                "QProgressBar::chunk { background: #6c63ff; border-radius: 3px; }")
        lay.addWidget(self.pbar)

        self.lbl_status = QLabel("Starte SmartStretch…")
        self.lbl_status.setStyleSheet("font-size: 9.5pt; color: #c4c8e0; background: transparent; padding-top: 4px;")
        lay.addWidget(self.lbl_status)
        lay.addStretch(1)

        screen = QApplication.primaryScreen()
        if screen:
            self.move(screen.availableGeometry().center() - self.rect().center())

    def set_progress(self, pct: int, text: str) -> None:
        self.pbar.setValue(pct)
        self.lbl_status.setText(text)
        QApplication.processEvents()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setBrush(QColor(22, 24, 34, 248))
        p.setPen(QPen(QColor(82, 88, 128), 1.5))
        p.drawRoundedRect(self.rect().adjusted(2, 2, -2, -2), 14, 14)

        cx, cy, rad = self.width() / 2.0, 68.0, 38.0
        g = QRadialGradient(cx, cy, rad * 1.15)
        g.setColorAt(0.0, QColor(140, 115, 255, 220))
        g.setColorAt(0.55, QColor(52, 130, 215, 140))
        g.setColorAt(1.0, QColor(22, 24, 34, 0))
        p.setBrush(g); p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(cx, cy), rad * 1.15, rad * 1.15)

        p.setBrush(QColor(20, 23, 36)); p.setPen(QPen(QColor(130, 140, 255), 2.0))
        p.drawEllipse(QPointF(cx, cy), rad * 0.78, rad * 0.78)

        dirs = [(1, 0), (0.707, 0.707), (0, 1), (-0.707, 0.707), (-1, 0), (-0.707, -0.707), (0, -1), (0.707, -0.707)]
        path = QPainterPath()
        for k, (dx, dy) in enumerate(dirs):
            rr = 17.0 if k % 2 == 0 else 4.5
            pt = QPointF(cx + rr * dx, cy + rr * dy)
            path.moveTo(pt) if k == 0 else path.lineTo(pt)
        path.closeSubpath()
        p.setBrush(QColor(255, 225, 135)); p.setPen(Qt.NoPen)
        p.drawPath(path)


class TaskThread(QThread):
    log_msg = Signal(str)
    progress = Signal(float)
    succeeded = Signal(object)
    failed = Signal(str)

    def __init__(self, fn: Callable):
        super().__init__()
        self._fn = fn
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def is_cancelled(self) -> bool:
        return self._cancelled

    def run(self) -> None:
        try:
            res = self._fn(self.log_msg.emit, self.progress.emit, self.is_cancelled)
            self.succeeded.emit(res)
        except InterruptedError:
            get_logger().warning("Aufgabe wurde vom Benutzer abgebrochen.")
            self.failed.emit("Abgebrochen.")
        except Exception as e:
            get_logger().exception("Unerwarteter Fehler im Hintergrund-Task: %s", e)
            self.failed.emit(str(e))


class CropOverlayItem(QGraphicsRectItem):
    def __init__(self):
        super().__init__()
        self.full_w = self.full_h = 0
        self.scene_w = self.scene_h = 1

    def paint(self, painter: QPainter, option, widget=None) -> None:
        r = self.rect().normalized()
        if r.width() < 2 or r.height() < 2:
            return
        grid_pen = QPen(QColor(255, 220, 100, 110), 1, Qt.DotLine)
        grid_pen.setCosmetic(True)
        painter.setPen(grid_pen)
        for k in (1.0 / 3.0, 2.0 / 3.0):
            painter.drawLine(QPointF(r.left() + r.width() * k, r.top()), QPointF(r.left() + r.width() * k, r.bottom()))
            painter.drawLine(QPointF(r.left(), r.top() + r.height() * k), QPointF(r.right(), r.top() + r.height() * k))

        pen = QPen(QColor(255, 215, 0), 2, Qt.DashLine)
        pen.setCosmetic(True)
        painter.setPen(pen); painter.setBrush(Qt.NoBrush)
        painter.drawRect(r)

        if self.full_w > 0 and self.scene_w > 0:
            pw = max(1, int(round(r.width() * self.full_w / self.scene_w)))
            ph = max(1, int(round(r.height() * self.full_h / self.scene_h)))
            txt = f"{pw} × {ph} px"
            painter.save()
            pt = painter.worldTransform().map(r.topLeft())
            painter.resetTransform()
            painter.setFont(QFont("Segoe UI", 9, QFont.Bold))
            fm = painter.fontMetrics()
            box = QRectF(pt.x(), max(4.0, pt.y() - fm.height() - 10), fm.horizontalAdvance(txt) + 12, fm.height() + 6)
            painter.fillRect(box, QColor(18, 20, 28, 220))
            painter.setPen(QColor(255, 215, 80))
            painter.drawText(box, Qt.AlignCenter, txt)
            painter.restore()


class ImageViewer(QGraphicsView):
    pixelClicked = Signal(int, int)
    cropDrawn = Signal(int, int, int, int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self._pix_item = QGraphicsPixmapItem()
        # Scharfe, weiche Skalierung statt hartem Nearest-Neighbor-Pixeling!
        self._pix_item.setTransformationMode(Qt.SmoothTransformation)
        self._scene.addItem(self._pix_item)
        self._crop_item = CropOverlayItem()
        self._crop_item.setVisible(False)
        self._scene.addItem(self._crop_item)

        self.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setBackgroundBrush(QColor(18, 19, 24))
        self.setFocusPolicy(Qt.NoFocus)
        self._is_fit = True
        self._img_shape: Optional[Tuple[int, int]] = None
        self._full_size: Optional[Tuple[int, int]] = None
        self._press_pos: Optional[QPoint] = None
        self._free_crop = False
        self._crop_origin: Optional[QPointF] = None

    def set_free_crop_mode(self, enabled: bool) -> None:
        self._free_crop = enabled
        self.setDragMode(QGraphicsView.NoDrag if enabled else QGraphicsView.ScrollHandDrag)
        self.viewport().setCursor(Qt.CrossCursor if enabled else Qt.OpenHandCursor)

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

    def fit_view(self) -> None:
        if self._img_shape is None:
            return
        self._is_fit = True
        self.resetTransform()
        self.fitInView(self._pix_item, Qt.KeepAspectRatio)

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

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self._img_shape is not None:
            if self._free_crop:
                pt = self.mapToScene(event.position().toPoint())
                w, h = self._img_shape
                self._crop_origin = QPointF(max(0.0, min(w, pt.x())), max(0.0, min(h, pt.y())))
                self._crop_item.setRect(QRectF(self._crop_origin, self._crop_origin))
                self._crop_item.setVisible(True)
                return
            self._press_pos = event.position().toPoint()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._free_crop and self._crop_origin is not None and self._img_shape is not None:
            pt = self.mapToScene(event.position().toPoint())
            w, h = self._img_shape
            cur = QPointF(max(0.0, min(w, pt.x())), max(0.0, min(h, pt.y())))
            self._crop_item.setRect(QRectF(self._crop_origin, cur).normalized())
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self._img_shape is not None:
            if self._free_crop and self._crop_origin is not None and self._full_size is not None:
                r = self._crop_item.rect().normalized()
                self._crop_origin = None
                dw, dh = self._img_shape
                fw, fh = self._full_size
                if r.width() > 8 and r.height() > 8:
                    sx, sy = fw / max(1, dw), fh / max(1, dh)
                    self.cropDrawn.emit(
                        max(0, int(round(r.left() * sx))),
                        max(0, int(round(r.top() * sy))),
                        max(0, int(round((dw - r.right()) * sx))),
                        max(0, int(round((dh - r.bottom()) * sy))),
                    )
                return
            if self._press_pos is not None:
                if (event.position().toPoint() - self._press_pos).manhattanLength() <= 4:
                    pos = self.mapToScene(event.position().toPoint())
                    ix, iy = int(pos.x()), int(pos.y())
                    if 0 <= ix < self._img_shape[0] and 0 <= iy < self._img_shape[1]:
                        self.pixelClicked.emit(ix, iy)
                self._press_pos = None
        super().mouseReleaseEvent(event)


class FloatSlider(QWidget):
    valueChanged = Signal(float)

    def __init__(self, lo: float, hi: float, val: float, decimals: int = 2, parent=None):
        super().__init__(parent)
        self._lo, self._hi = lo, hi
        lay = QHBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0)
        self.slider = QSlider(Qt.Horizontal); self.slider.setRange(0, 1000); self.slider.setFocusPolicy(Qt.NoFocus)
        self.spin = QDoubleSpinBox(); self.spin.setRange(lo, hi); self.spin.setDecimals(decimals)
        self.spin.setSingleStep((hi - lo) / 100.0); self.spin.setFixedWidth(78)
        lay.addWidget(self.slider, 1); lay.addWidget(self.spin)
        self.setValue(val)
        self.slider.valueChanged.connect(self._from_slider)
        self.spin.valueChanged.connect(self._from_spin)

    def _from_slider(self, pos: int) -> None:
        v = self._lo + (self._hi - self._lo) * (pos / 1000.0)
        self.spin.blockSignals(True); self.spin.setValue(v); self.spin.blockSignals(False)
        self.valueChanged.emit(v)

    def _from_spin(self, v: float) -> None:
        pos = int(round((v - self._lo) / max(1e-9, self._hi - self._lo) * 1000.0))
        self.slider.blockSignals(True); self.slider.setValue(pos); self.slider.blockSignals(False)
        self.valueChanged.emit(v)

    def value(self) -> float:
        return self.spin.value()

    def setValue(self, v: float, emit: bool = False) -> None:
        v = max(self._lo, min(self._hi, v))
        self.spin.blockSignals(True); self.slider.blockSignals(True)
        self.spin.setValue(v)
        self.slider.setValue(int(round((v - self._lo) / max(1e-9, self._hi - self._lo) * 1000.0)))
        self.spin.blockSignals(False); self.slider.blockSignals(False)
        if emit:
            self.valueChanged.emit(v)


class SettingsDialog(QDialog):
    def __init__(self, grax: str, rc: str, auto_cleanup: bool = True, parent=None):
        super().__init__(parent)
        self.setWindowTitle("SmartStretch – Einstellungen")
        self.resize(650, 210)
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.ed_rc = QLineEdit(rc)
        self.ed_grax = QLineEdit(grax)
        form.addRow("rc-astro.exe (BlurX/NoiseX/StarX):", self._row(self.ed_rc))
        form.addRow("GraXpert.exe (optional):", self._row(self.ed_grax))

        self.chk_cleanup = QCheckBox("Arbeitsordner (SmartStretch_work) beim Beenden automatisch aufräumen")
        self.chk_cleanup.setChecked(auto_cleanup)
        self.chk_cleanup.setToolTip("Löscht temporäre 32-Bit-FITS-Snapshots (Undo-Verlauf) beim Schließen und spart mehrere GB Speicherplatz.")
        form.addRow(self.chk_cleanup)

        lay.addLayout(form)
        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(self.accept); btns.rejected.connect(self.reject)
        lay.addWidget(btns)

    def _row(self, ed: QLineEdit) -> QWidget:
        w = QWidget(); h = QHBoxLayout(w); h.setContentsMargins(0, 0, 0, 0)
        b = QPushButton("Wählen…"); b.clicked.connect(lambda: self._pick(ed))
        h.addWidget(ed, 1); h.addWidget(b)
        return w

    def _pick(self, ed: QLineEdit) -> None:
        p, _ = QFileDialog.getOpenFileName(self, "Programm wählen", ed.text(), "Programme (*.exe);;Alle (*.*)")
        if p:
            ed.setText(p)


class AboutDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Über SmartStretch & Lizenzen")
        self.resize(680, 580)
        lay = QVBoxLayout(self)

        browser = QTextBrowser()
        browser.setOpenExternalLinks(True)
        browser.setStyleSheet("background-color: #191b24; border: 1px solid #323548; border-radius: 6px; padding: 10px;")
        browser.setHtml(f"""
        <h2 style="color:#8f96ff; margin-bottom:2px;">SmartStretch {APP_VERSION}</h2>
        <p style="color:#a6aac2; margin-top:0;">Linearer Schmalband- &amp; Dualband-Astro-Workflow für Windows (Python / PySide6)</p>

        <p><b>Lizenz:</b> Dieses Programm ist Freie Software unter der
        <b>GNU General Public License v3.0 oder neuer (GPL-3.0-or-later)</b>.<br>
        Es wird ohne jede Gewährleistung bereitgestellt. Lizenztext:
        <a style="color:#8f96ff;" href="https://www.gnu.org/licenses/gpl-3.0.html">gnu.org/licenses/gpl-3.0.html</a></p>

        <h3 style="color:#ffd978;">Enthaltene Algorithmen &amp; portierte Skripte</h3>
        <ul>
          <li><b>VeraLux Suite</b> (HyperMetric Stretch v1.5.2, Curves v1.0.1, StarComposer v2.1.1, Alchemy)<br>
              Autor: <b>Riccardo Paterniti (2025)</b> · Lizenz: <b>GPL-3.0-or-later</b><br>
              <a style="color:#8f96ff;" href="https://gitlab.com/free-astro/siril-scripts">gitlab.com/free-astro/siril-scripts</a></li><br>
          <li><b>AutoGradientRemoval v1.1.0</b> (Multiskalen-Hintergrundabzug mit Strukturschutz)<br>
              Autor: <b>Cyril Richard (2026)</b> · Lizenz: <b>GPL-3.0-or-later</b></li><br>
          <li><b>AutoCrop v1.1</b> (Kontur- &amp; Largest-Interior-Rectangle-Ansatz für Hybrid-AutoCrop)<br>
              Autor: <b>Gottfried Rotter (2025)</b> · Lizenz: <b>MIT License</b></li><br>
          <li><b>Nebulist (DracoSHO)</b> (Draco-Multi-HDU-Erkennung, CIE-L*a*b*-LRGB, NarrowbandNormalization-, PSCM- &amp; rc-astro-JSON-Portierung)<br>
              Autor: <b>Bernd Zweverink (2026)</b> · Lizenz: <b>GPL-3.0-or-later</b></li><br>
          <li><b>NarrowbandNormalization</b> (Paletten &amp; Synthetisches Grün, nach veröffentlichtem Verfahren)<br>
              Autoren: <b>Bill Blanshan &amp; Mike Cranfield (Cosmic Photons)</b></li><br>
          <li><b>Planck Star Color Mapping (PSCM)</b> (Sternfarben-Verfahren)<br>
              Autor: <b>DrRaupach</b> · <a style="color:#8f96ff;" href="https://drraupach.github.io/PSCM/">drraupach.github.io/PSCM/</a></li>
        </ul>

        <h3 style="color:#ffd978;">Externe Programme (separat installiert, kein Code enthalten)</h3>
        <ul>
          <li><b>BlurXTerminator, NoiseXTerminator, StarXTerminator (rc-astro CLI)</b> – Russell Croman / RC-Astro (kommerziell, eigene Lizenz erforderlich)</li>
          <li><b>GraXpert</b> – Steffen Hirtle &amp; Mitwirkende (GPL-3.0)</li>
        </ul>

        <h3 style="color:#ffd978;">Verwendete Open-Source-Bibliotheken</h3>
        <p style="color:#b8bcd4;">PySide6 / Qt (LGPL-3.0), NumPy, SciPy, Astropy, tifffile (BSD-3), OpenCV (Apache-2.0).</p>
        """)
        lay.addWidget(browser, 1)

        btns = QDialogButtonBox(QDialogButtonBox.Close)
        btns.rejected.connect(self.accept)
        lay.addWidget(btns)