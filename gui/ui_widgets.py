# SmartStretch — Shared UI Widgets, Stylesheet, Splash, Settings & About Dialogs
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations
import math
from typing import Callable, Dict, Optional

from PySide6.QtCore import Qt, QPointF, QRectF, QThread, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog,
    QFormLayout, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QProgressBar, QPushButton,
    QSlider, QTextBrowser, QVBoxLayout, QWidget,
)

from gui.image_viewer import CropOverlayItem, ImageViewer
from utils.i18n import SUPPORTED_LANGUAGES, get_about_html, t
from utils.logger_setup import get_logger

APP_VERSION = "0.9"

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
    min-width: 32px; max-width: 32px; min-height: 30px; max-height: 30px;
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
    ("3. Hintergrundabzug", "Gradienten mit integriertem AutoGradientRemoval, Survey (SRGC) oder optional GraXpert entfernen."),
    ("4. Schärfen (BlurX / Cosmic Clarity)", "Lineare Schärfung mit BlurXTerminator oder kostenlosem Cosmic Clarity AI4."),
    ("5. Entrauschen (NoiseX / CC / GraXpert)", "Lineare Entrauschung mit NoiseXTerminator, Cosmic Clarity AI4 oder GraXpert AI."),
    ("6. Sternentfernung (linear)", "StarXTerminator oder StarNet++ v2 auf linearen Daten – sichert echte lineare Sterne für Schritt 9."),
    ("7. Strecken (HDR, Galerie & HMS)", "Optional Kern zähmen (HDR), 6er Stretch-Vergleich oder manuelles Feintuning mit VeraLux HMS, GHS & SAS."),
    ("8. Farbe, Paletten & Feinschliff", "Paletten-Tuner, stapelbarer Feinschliff, VeraLux Curves, Revela sowie KI-Schärfen/Entrauschen."),
    ("9. Sterne einsetzen (StarComposer)", "VeraLux StarComposer v2.1.1 setzt die echten linearen Sterne zurück."),
    ("10. Export & Feinzuschnitt", "Letzter Bildausschnitt, finaler KI-Schliff und Export als TIFF, FITS, PNG oder JPEG."),
]


def make_gear_icon(size: int = 18, color: str = "#e6e7ee") -> QIcon:
    """Zeichnet ein scharfes Vektor-Zahnrad-Icon (unabhängig von Windows-Schriftarten)."""
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    c = size / 2.0
    r_out = size * 0.44
    r_in = size * 0.31
    r_hole = size * 0.16
    teeth = 8
    path = QPainterPath()
    for i in range(teeth * 4):
        ang = (2.0 * math.pi * i) / (teeth * 4)
        rad = r_out if (i % 4 in (0, 1)) else r_in
        pt = QPointF(c + rad * math.cos(ang), c + rad * math.sin(ang))
        path.moveTo(pt) if i == 0 else path.lineTo(pt)
    path.closeSubpath()
    hole = QPainterPath()
    hole.addEllipse(QPointF(c, c), r_hole, r_hole)
    p.setBrush(QColor(color))
    p.setPen(Qt.NoPen)
    p.drawPath(path.subtracted(hole))
    p.end()
    return QIcon(pm)


def make_info_icon(size: int = 18, color: str = "#8f96ff") -> QIcon:
    """Zeichnet ein scharfes rundes Info-Icon."""
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor(color), 1.8))
    p.setBrush(Qt.NoBrush)
    p.drawEllipse(QRectF(1.5, 1.5, size - 3.0, size - 3.0))
    f = QFont("Segoe UI", max(8, int(size * 0.56)), QFont.Bold)
    p.setFont(f)
    p.drawText(QRectF(0, 0, size, size), Qt.AlignCenter, "i")
    p.end()
    return QIcon(pm)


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
    def __init__(
        self, grax: str, rc: str, auto_cleanup: bool = True, language: str = "de",
        starnet: str = "", cc_models_dir: str = "", cc_use_gpu: bool = True,
        astap: str = "", enabled_tools: Optional[Dict[str, bool]] = None, parent=None,
    ):
        super().__init__(parent)
        self.setWindowTitle(t("SmartStretch – Einstellungen"))
        self.resize(700, 500)
        et = dict(enabled_tools or {})
        lay = QVBoxLayout(self)

        # 1. Allgemein
        g_gen = QGroupBox(t("Allgemein"))
        f_gen = QFormLayout(g_gen)
        self.cb_lang = QComboBox()
        for code, label in SUPPORTED_LANGUAGES:
            self.cb_lang.addItem(label, code)
        idx = self.cb_lang.findData(language)
        if idx >= 0:
            self.cb_lang.setCurrentIndex(idx)
        f_gen.addRow(t("Sprache / Language:"), self.cb_lang)

        self.chk_cleanup = QCheckBox(t("Arbeitsordner (SmartStretch_work) beim Beenden automatisch aufräumen"))
        self.chk_cleanup.setChecked(auto_cleanup)
        self.chk_cleanup.setToolTip(t("Löscht temporäre 32-Bit-FITS-Snapshots (Undo-Verlauf) beim Schließen und spart mehrere GB Speicherplatz."))
        f_gen.addRow(self.chk_cleanup)
        lay.addWidget(g_gen)

        # 2. Sichtbare externe & optionale Tools (sofort wirksam!)
        g_vis = QGroupBox(t("Angezeigte Tools im Workflow (ausblenden, was du nicht nutzt)"))
        grid_v = QGridLayout(g_vis)
        self.chk_en_rc = QCheckBox(t("RC-Astro (BlurX / NoiseX / StarX)"))
        self.chk_en_cc = QCheckBox(t("Cosmic Clarity AI4 (Free)"))
        self.chk_en_grax = QCheckBox(t("GraXpert (Gradient & Denoise, Free)"))
        self.chk_en_starnet = QCheckBox(t("StarNet++ v2 (Free)"))
        self.chk_en_astap = QCheckBox(t("ASTAP Plate-Solve (Free)"))

        self.chk_en_rc.setChecked(bool(et.get("rc_astro", True)))
        self.chk_en_cc.setChecked(bool(et.get("cosmic_clarity", True)))
        self.chk_en_grax.setChecked(bool(et.get("graxpert", True)))
        self.chk_en_starnet.setChecked(bool(et.get("starnet", True)))
        self.chk_en_astap.setChecked(bool(et.get("astap", True)))

        grid_v.addWidget(self.chk_en_rc, 0, 0)
        grid_v.addWidget(self.chk_en_cc, 0, 1)
        grid_v.addWidget(self.chk_en_grax, 1, 0)
        grid_v.addWidget(self.chk_en_starnet, 1, 1)
        grid_v.addWidget(self.chk_en_astap, 2, 0)
        lay.addWidget(g_vis)

        # 3. Tool-Pfade & Hardware
        g_paths = QGroupBox(t("Programmpfade & KI-Modelle"))
        form = QFormLayout(g_paths)
        self.ed_rc = QLineEdit(rc)
        self.ed_grax = QLineEdit(grax)
        self.ed_starnet = QLineEdit(starnet)
        self.ed_astap = QLineEdit(astap)
        self.ed_cc_dir = QLineEdit(cc_models_dir)
        self.ed_cc_dir.setPlaceholderText(t("z. B. %LOCALAPPDATA%\\siril\\cosmic_clarity"))

        row_rc = self._row_file(self.ed_rc)
        row_grax = self._row_file(self.ed_grax)
        row_sn = self._row_file(self.ed_starnet)
        row_as = self._row_file(self.ed_astap)
        row_cc = self._row_dir(self.ed_cc_dir)

        form.addRow("rc-astro.exe:", row_rc)
        form.addRow("GraXpert.exe:", row_grax)
        form.addRow("starnet++.exe:", row_sn)
        form.addRow("astap_cli.exe:", row_as)
        form.addRow(t("Cosmic Clarity Modelle (Ordner):"), row_cc)

        self.chk_cc_gpu = QCheckBox(t("Cosmic Clarity GPU-Beschleunigung nutzen (CUDA / DirectML)"))
        self.chk_cc_gpu.setChecked(cc_use_gpu)
        form.addRow(self.chk_cc_gpu)
        lay.addWidget(g_paths)

        # Pfad-Zeilen visuell mit den Checkboxen koppeln
        for chk, w in (
            (self.chk_en_rc, row_rc),
            (self.chk_en_grax, row_grax),
            (self.chk_en_starnet, row_sn),
            (self.chk_en_astap, row_as),
            (self.chk_en_cc, row_cc),
            (self.chk_en_cc, self.chk_cc_gpu),
        ):
            w.setEnabled(chk.isChecked())
            chk.toggled.connect(w.setEnabled)

        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(self.accept); btns.rejected.connect(self.reject)
        lay.addWidget(btns)

    def selected_language(self) -> str:
        return str(self.cb_lang.currentData() or "de")

    def enabled_tools(self) -> Dict[str, bool]:
        return {
            "rc_astro": self.chk_en_rc.isChecked(),
            "cosmic_clarity": self.chk_en_cc.isChecked(),
            "graxpert": self.chk_en_grax.isChecked(),
            "starnet": self.chk_en_starnet.isChecked(),
            "astap": self.chk_en_astap.isChecked(),
        }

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