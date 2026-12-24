# SmartStretch — 6-Tile Interactive Stretch Comparison Gallery (VeraLux HMS & Statistical Stretch)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations
from typing import List, Optional
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel,
    QPushButton, QVBoxLayout, QWidget,
)

from core.arcsinh_stretch_engine import ALT_STRETCH_PRESETS, apply_alt_preset
from core.astro_core import AstroImage, downsample, render_rgb8
from utils.i18n import t
from core.veralux_engines import STRETCH_PRESETS, apply_stretch_preset


class _StretchTile(QFrame):
    clicked = Signal(str)

    def __init__(self, preset_id: str, title: str, subtitle: str, recommended: bool = False):
        super().__init__()
        self.preset_id = preset_id
        self.setCursor(Qt.PointingHandCursor)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 6, 8, 8)
        lay.setSpacing(4)

        self.lbl_t = QLabel()
        self.lbl_s = QLabel()
        self.lbl_s.setStyleSheet("font-size: 8.8pt; color: #9ea3be; border: none;")
        self.lbl_s.setWordWrap(True)

        self.lbl_img = QLabel(t("Berechne…"))
        self.lbl_img.setAlignment(Qt.AlignCenter)
        self.lbl_img.setStyleSheet("background-color: #121318; border-radius: 4px; border: none;")
        self.lbl_img.setMinimumSize(180, 140)

        lay.addWidget(self.lbl_t)
        lay.addWidget(self.lbl_s)
        lay.addWidget(self.lbl_img, 1)
        self._pix: Optional[QPixmap] = None
        self.set_meta(preset_id, title, subtitle, recommended)

    def set_meta(self, preset_id: str, title: str, subtitle: str, recommended: bool = False) -> None:
        self.preset_id = preset_id
        border = "#f0b429" if recommended else "#363a4f"
        self.setStyleSheet(f"""
            _StretchTile {{ background-color: #1f212c; border: 2px solid {border}; border-radius: 8px; }}
            _StretchTile:hover {{ border: 2px solid #837bff; background-color: #272a38; }}
        """)
        title_tr = t(title)
        self.lbl_t.setText(f"★ {title_tr}" if recommended else title_tr)
        self.lbl_t.setStyleSheet(
            f"font-weight: bold; font-size: 10.5pt; color: {'#ffd978' if recommended else '#ffffff'}; border: none;"
        )
        self.lbl_s.setText(t(subtitle))

    def set_rgb8(self, rgb) -> None:
        h, w, _ = rgb.shape
        qimg = QImage(rgb.tobytes(), w, h, w * 3, QImage.Format_RGB888).copy()
        self._pix = QPixmap.fromImage(qimg)
        self._rescale()

    def _rescale(self) -> None:
        if self._pix is not None and self.lbl_img.width() > 10 and self.lbl_img.height() > 10:
            self.lbl_img.setPixmap(self._pix.scaled(self.lbl_img.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._rescale()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.preset_id)
        super().mousePressEvent(event)


class StretchGalleryWidget(QWidget):
    """6-Kachel-Vorschau für VeraLux HMS und Seti Astro Statistical Stretch."""
    presetChosen = Signal(str, bool)   # (preset_id, linked)
    closed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._src_tiny: Optional[AstroImage] = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(8)

        head = QHBoxLayout()
        lbl = QLabel(t("Stretch-Vergleich:"))
        lbl.setStyleSheet("font-weight: bold; font-size: 11pt; color: #ffffff;")

        self.cb_engine = QComboBox()
        self.cb_engine.addItems(["VeraLux HMS (6)", "Arcsinh / Deep / GHS (6)"])
        self.cb_engine.setFocusPolicy(Qt.NoFocus)
        self.cb_engine.currentIndexChanged.connect(self._on_engine_changed)

        self.chk_linked = QCheckBox(t("Farbkanäle verbunden (Linked)"))
        self.chk_linked.setChecked(True)
        self.chk_linked.setFocusPolicy(Qt.NoFocus)
        self.chk_linked.toggled.connect(self._render_all)

        b_close = QPushButton(t("✕ Zurück zur Einzelansicht"))
        b_close.setFocusPolicy(Qt.NoFocus)
        b_close.clicked.connect(self.closed.emit)

        head.addWidget(lbl)
        head.addWidget(self.cb_engine)
        head.addStretch(1)
        head.addWidget(self.chk_linked)
        head.addWidget(b_close)
        lay.addLayout(head)

        grid = QGridLayout()
        grid.setSpacing(8)
        self._tiles: List[_StretchTile] = []
        for idx, (pid, title, sub, rec) in enumerate(STRETCH_PRESETS):
            tile = _StretchTile(pid, title, sub, rec)
            tile.clicked.connect(lambda p_id: self.presetChosen.emit(p_id, self.chk_linked.isChecked()))
            grid.addWidget(tile, idx // 3, idx % 3)
            self._tiles.append(tile)
        lay.addLayout(grid, 1)

    def _on_engine_changed(self) -> None:
        presets = ALT_STRETCH_PRESETS if self.cb_engine.currentIndex() == 1 else STRETCH_PRESETS
        for tile, (pid, title, sub, rec) in zip(self._tiles, presets):
            tile.set_meta(pid, title, sub, rec)
        self._render_all()

    def set_source(self, linear_img: AstroImage) -> None:
        self._src_tiny = downsample(linear_img, max_side=480)
        self._render_all()

    def _render_all(self) -> None:
        if self._src_tiny is None:
            return
        linked = self.chk_linked.isChecked()
        use_alt = self.cb_engine.currentIndex() == 1
        for tile in self._tiles:
            if use_alt:
                eff_linked = False if tile.preset_id == "alt_deep_unlinked" else (True if tile.preset_id == "alt_deep_linked" else linked)
                stretched = apply_alt_preset(self._src_tiny, tile.preset_id, linked=eff_linked)
            else:
                stretched = apply_stretch_preset(self._src_tiny, tile.preset_id, linked=linked)
            tile.set_rgb8(render_rgb8(stretched, display="None"))