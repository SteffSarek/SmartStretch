# SmartStretch — Interactive History Browser Dialog (Jump & Export any state)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations
from typing import Callable, Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QPushButton, QVBoxLayout,
)

from core.astro_core import AstroImage, downsample, read_fits, render_rgb8
from utils.history_manager import HistoryManager
from utils.i18n import t


class HistoryBrowserDialog(QDialog):
    """Zeigt alle Undo/Redo-Stände mit Thumbnail-Vorschau, Direkt-Sprung & Export."""

    def __init__(
        self,
        history: HistoryManager,
        on_export_entry: Optional[Callable[[int], None]] = None,
        parent=None,
    ):
        super().__init__(parent)
        self._history = history
        self._on_export_entry = on_export_entry
        self.selected_index: Optional[int] = None
        self._thumb_cache: dict[int, QPixmap] = {}

        self.setWindowTitle(t("Verlauf (History-Browser)"))
        self.resize(820, 520)

        root = QVBoxLayout(self)
        body = QHBoxLayout()

        # Links: Liste aller Stände
        left = QVBoxLayout()
        lbl = QLabel(t("Alle gespeicherten Stände (Doppelklick zum Springen):"))
        lbl.setStyleSheet("color: #a6aac2; font-weight: bold;")
        left.addWidget(lbl)

        self.list_w = QListWidget()
        self.list_w.setStyleSheet("""
            QListWidget { background-color: #161822; border: 1px solid #323548; border-radius: 6px; padding: 4px; }
            QListWidget::item { padding: 7px 8px; border-radius: 4px; }
            QListWidget::item:selected { background-color: #6c63ff; color: #ffffff; }
        """)
        for i, entry in enumerate(history.entries):
            state_tag = t("Gestreckt") if entry.is_stretched else "Linear"
            star_tag = " · ★" if entry.stars_path is not None else ""
            cur_tag = f"  ◀ {t('AKTUELL')}" if i == history.index else ""
            txt = f"#{i:02d}  [S{entry.step_idx + 1}]  {entry.label}  ({state_tag}{star_tag}){cur_tag}"
            item = QListWidgetItem(txt)
            item.setData(Qt.UserRole, i)
            if i == history.index:
                f = item.font()
                f.setBold(True)
                item.setFont(f)
            self.list_w.addItem(item)

        self.list_w.currentRowChanged.connect(self._on_row_changed)
        self.list_w.itemDoubleClicked.connect(lambda _: self._accept_jump())
        left.addWidget(self.list_w, 1)
        body.addLayout(left, 3)

        # Rechts: Live-Thumbnail & Infos zum markierten Stand
        right = QVBoxLayout()
        self.lbl_meta = QLabel("")
        self.lbl_meta.setWordWrap(True)
        self.lbl_meta.setStyleSheet("color: #ffd978; font-weight: bold; font-size: 9.8pt;")
        right.addWidget(self.lbl_meta)

        self.lbl_thumb = QLabel(t("Vorschau…"))
        self.lbl_thumb.setAlignment(Qt.AlignCenter)
        self.lbl_thumb.setMinimumSize(320, 320)
        self.lbl_thumb.setStyleSheet("background-color: #121318; border: 1px solid #323548; border-radius: 6px;")
        right.addWidget(self.lbl_thumb, 1)

        self.lbl_hint = QLabel(t("Hinweis: Beim Springen bleibt der restliche Verlauf erhalten, bis ein neuer Schritt ausgeführt wird."))
        self.lbl_hint.setWordWrap(True)
        self.lbl_hint.setStyleSheet("color: #9ea3be; font-size: 8.8pt;")
        right.addWidget(self.lbl_hint)
        body.addLayout(right, 2)

        root.addLayout(body, 1)

        # Untere Aktionsleiste
        btns = QHBoxLayout()
        self.btn_save = QPushButton(t("💾 Diesen Stand speichern…"))
        self.btn_save.clicked.connect(self._export_selected)
        self.btn_save.setEnabled(on_export_entry is not None and len(history.entries) > 0)

        self.btn_jump = QPushButton(t("✔ Zu diesem Stand springen"))
        self.btn_jump.setObjectName("GreenBtn")
        self.btn_jump.clicked.connect(self._accept_jump)

        btn_close = QPushButton(t("Schließen"))
        btn_close.clicked.connect(self.reject)

        btns.addWidget(self.btn_save)
        btns.addStretch(1)
        btns.addWidget(self.btn_jump)
        btns.addWidget(btn_close)
        root.addLayout(btns)

        if 0 <= history.index < self.list_w.count():
            self.list_w.setCurrentRow(history.index)

    def _current_entry_idx(self) -> Optional[int]:
        item = self.list_w.currentItem()
        if item is None:
            return None
        return int(item.data(Qt.UserRole))

    def _on_row_changed(self, row: int) -> None:
        if row < 0 or row >= len(self._history.entries):
            return
        entry = self._history.entries[row]
        state_tag = t("Gestreckt") if entry.is_stretched else "Linear"
        so_tag = " · SO+HO" if entry.so_path is not None else ""
        st_tag = f" · {t('Lineare Sterne')}" if entry.stars_path is not None else ""
        self.lbl_meta.setText(f"#{row} – {entry.label}\n{t('Schritt')} {entry.step_idx + 1} · {state_tag}{so_tag}{st_tag}")
        self.btn_jump.setEnabled(row != self._history.index)

        pix = self._thumb_cache.get(row)
        if pix is None:
            try:
                img: AstroImage = read_fits(entry.ho_path)
                tiny = downsample(img, max_side=360)
                disp = "None" if entry.is_stretched else "Auto (linked)"
                rgb = render_rgb8(tiny, display=disp)
                h, w, _ = rgb.shape
                qimg = QImage(rgb.tobytes(), w, h, w * 3, QImage.Format_RGB888).copy()
                pix = QPixmap.fromImage(qimg)
                self._thumb_cache[row] = pix
            except Exception:
                self.lbl_thumb.setPixmap(QPixmap())
                self.lbl_thumb.setText(t("Vorschau nicht verfügbar"))
                return
        self.lbl_thumb.setPixmap(pix.scaled(self.lbl_thumb.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def _export_selected(self) -> None:
        idx = self._current_entry_idx()
        if idx is not None and self._on_export_entry is not None:
            self._on_export_entry(idx)

    def _accept_jump(self) -> None:
        idx = self._current_entry_idx()
        if idx is not None:
            self.selected_index = idx
            self.accept()