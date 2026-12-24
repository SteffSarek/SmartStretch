from __future__ import annotations
from typing import Callable, Optional, Tuple

from PySide6.QtCore import Qt, QPoint, QPointF, QRectF, QThread, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient, QWheelEvent
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog,
    QFormLayout, QGraphicsPixmapItem, QGraphicsRectItem, QGraphicsScene,
    QGraphicsView, QHBoxLayout, QLabel, QLineEdit, QProgressBar, QPushButton,
    QSlider, QTextBrowser, QVBoxLayout, QWidget,
)

from i18n import SUPPORTED_LANGUAGES, get_about_html, t
from logger_setup import get_logger

APP_VERSION = "0.8"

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
    ("4. Schärfen (BlurX / Cosmic Clarity)", "Lineare Schärfung mit BlurXTerminator oder kostenlosem Cosmic Clarity AI4."),
    ("5. Entrauschen (NoiseX / CC / GraXpert)", "Lineare Entrauschung mit NoiseXTerminator, Cosmic Clarity AI4 oder GraXpert AI."),
    ("6. Sternentfernung (linear)", "StarXTerminator oder StarNet++ v2 auf linearen Daten – sichert echte lineare Sterne für Schritt 9."),
    ("7. Strecken (HDR, Galerie & HMS)", "Optional Kern zähmen (HDR), 6er Stretch-Vergleich oder manuelles Feintuning mit VeraLux HMS & SAS."),
    ("8. Farbe, Paletten & Feinschliff", "Paletten-Tuner, stapelbarer Feinschliff, VeraLux Curves, Revela sowie BlurX & NoiseX."),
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

        ver = QLabel(t("Version {ver}  ·  Schmalband- & VeraLux-Workflow", ver=APP_VERSION))
        ver.setAlignment(Qt.AlignCenter)
        ver.setStyleSheet("font-size: 10pt; color: #9ea3be; background: transparent;")
        lay.addWidget(ver)

        lay.addSpacing(14)
        self.pbar = QProgressBar()
        self.pbar.setRange(0, 100); self.pbar.setValue(5); self.pbar.setTextVisible(False); self.pbar.setFixedHeight(6)
        self.pbar.setStyleSheet("QProgressBar { background: #262938; border: none; border-radius: 3px; }"
                                "QProgressBar::chunk { background: #6c63ff; border-radius: 3px; }")
        lay.addWidget(self.pbar)

        self.lbl_status = QLabel(t("Starte SmartStretch…"))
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


from image_viewer import CropOverlayItem, ImageViewer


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
    def __init__(self, grax: str, rc: str, auto_cleanup: bool = True, language: str = "de",
                 starnet: str = "", cc_models_dir: str = "", cc_use_gpu: bool = True,
                 astap: str = "", parent=None):
        super().__init__(parent)
        self.setWindowTitle(t("SmartStretch – Einstellungen"))
        self.resize(680, 365)
        lay = QVBoxLayout(self)
        form = QFormLayout()

        self.cb_lang = QComboBox()
        for code, label in SUPPORTED_LANGUAGES:
            self.cb_lang.addItem(label, code)
        idx = self.cb_lang.findData(language)
        if idx >= 0:
            self.cb_lang.setCurrentIndex(idx)
        form.addRow(t("Sprache / Language:"), self.cb_lang)

        self.ed_rc = QLineEdit(rc)
        self.ed_grax = QLineEdit(grax)
        self.ed_starnet = QLineEdit(starnet)
        self.ed_astap = QLineEdit(astap)
        self.ed_cc_dir = QLineEdit(cc_models_dir)
        self.ed_cc_dir.setPlaceholderText(t("z. B. %LOCALAPPDATA%\\siril\\cosmic_clarity"))

        form.addRow("rc-astro.exe (BlurX/NoiseX/StarX):", self._row_file(self.ed_rc))
        form.addRow("GraXpert.exe (optional, Free):", self._row_file(self.ed_grax))
        form.addRow("starnet++.exe (optional, Free):", self._row_file(self.ed_starnet))
        form.addRow("astap_cli.exe / astap.exe (Plate-Solve):", self._row_file(self.ed_astap))
        form.addRow(t("Cosmic Clarity Modelle (Ordner):"), self._row_dir(self.ed_cc_dir))

        self.chk_cc_gpu = QCheckBox(t("Cosmic Clarity GPU-Beschleunigung nutzen (CUDA / DirectML)"))
        self.chk_cc_gpu.setChecked(cc_use_gpu)
        form.addRow(self.chk_cc_gpu)

        self.chk_cleanup = QCheckBox(t("Arbeitsordner (SmartStretch_work) beim Beenden automatisch aufräumen"))
        self.chk_cleanup.setChecked(auto_cleanup)
        self.chk_cleanup.setToolTip(t("Löscht temporäre 32-Bit-FITS-Snapshots (Undo-Verlauf) beim Schließen und spart mehrere GB Speicherplatz."))
        form.addRow(self.chk_cleanup)

        lay.addLayout(form)
        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(self.accept); btns.rejected.connect(self.reject)
        lay.addWidget(btns)

    def selected_language(self) -> str:
        return str(self.cb_lang.currentData() or "de")

    def _row_file(self, ed: QLineEdit) -> QWidget:
        w = QWidget(); h = QHBoxLayout(w); h.setContentsMargins(0, 0, 0, 0)
        b = QPushButton(t("Wählen…")); b.clicked.connect(lambda: self._pick_file(ed))
        h.addWidget(ed, 1); h.addWidget(b)
        return w

    def _row_dir(self, ed: QLineEdit) -> QWidget:
        w = QWidget(); h = QHBoxLayout(w); h.setContentsMargins(0, 0, 0, 0)
        b = QPushButton(t("Ordner…")); b.clicked.connect(lambda: self._pick_dir(ed))
        h.addWidget(ed, 1); h.addWidget(b)
        return w

    def _pick_file(self, ed: QLineEdit) -> None:
        p, _ = QFileDialog.getOpenFileName(self, t("Programm wählen"), ed.text(), t("Programme (*.exe);;Alle (*.*)"))
        if p:
            ed.setText(p)

    def _pick_dir(self, ed: QLineEdit) -> None:
        p = QFileDialog.getExistingDirectory(self, t("Modell-Ordner wählen"), ed.text())
        if p:
            ed.setText(p)


class AboutDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(t("Über SmartStretch & Lizenzen"))
        self.resize(680, 620)
        lay = QVBoxLayout(self)

        browser = QTextBrowser()
        browser.setOpenExternalLinks(True)
        browser.setStyleSheet("background-color: #191b24; border: 1px solid #323548; border-radius: 6px; padding: 10px;")
        browser.setHtml(get_about_html(APP_VERSION))
        lay.addWidget(browser, 1)

        btns = QDialogButtonBox(QDialogButtonBox.Close)
        btns.rejected.connect(self.accept)
        lay.addWidget(btns)