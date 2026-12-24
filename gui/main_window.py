# SmartStretch — MainWindow (Layout, Header Controls, Tool Visibility, Navigation, History & Rendering)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations
from dataclasses import asdict
import json
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple
import numpy as np

from PySide6.QtCore import QEvent, Qt, QSettings, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QMainWindow,
    QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QRadioButton,
    QScrollArea, QStackedWidget, QVBoxLayout, QWidget,
)

from core.arcsinh_stretch_engine import AltStretchParams, alt_stretch
from core.astro_core import CropRect, render_rgb8, resize_proxy
from core.autocrop_engine import AutoCropParams
from core.cosmic_clarity_engine import clear_cc_cache, default_cc_models_dir, inspect_cc_status
from core.external_tools import default_astap_path, default_starnet_path, default_windows_paths
from core.gradient_engine import AGRParams
from core.revela_engine import RevelaParams, revela_process
from core.srgc_engine import SRGCParams, inspect_wcs
from core.stat_stretch_engine import StatStretchParams, stat_stretch
from core.veralux_engines import (
    CurvesCore, HMSParams, NBNParams, StarComposerParams, TameCoreParams,
    apply_nbn, field_white_balance, hms_stretch, render_star_composer, tame_core_hdr,
)
from gui.history_dialog import HistoryBrowserDialog
from gui.stretch_gallery import StretchGalleryWidget
from gui.stretch_polish_actions import StretchPolishActionsMixin
from gui.ui_pages import build_all_pages
from gui.ui_widgets import (
    APP_VERSION, STEP_INFO, AboutDialog, ImageViewer, SettingsDialog,
    TaskThread, make_gear_icon, make_info_icon,
)
from gui.workflow_actions import DISPLAY_SIDE, LIVE_PROXY_SIDE, WorkflowActionsMixin, to_hwc3
from utils.history_manager import HistoryManager, cleanup_work_dir
from utils.i18n import SUPPORTED_LANGUAGES, get_lang, set_lang, t
from utils.logger_setup import GuiLogBridge


class MainWindow(WorkflowActionsMixin, StretchPolishActionsMixin, QMainWindow):
    def __init__(self, logger, log_queue, log_path: Optional[Path]):
        super().__init__()
        self._ui_ready = False
        self.logger = logger
        self.log_path = log_path
        self.setWindowTitle(t("SmartStretch {ver} – Linearer Astro-Workflow", ver=APP_VERSION))
        self.resize(1560, 940)

        self.qsettings = QSettings("SmartStretch", "App")
        self._migrate_legacy_settings()
        self.language = get_lang()

        def_g, def_r = default_windows_paths()
        def_sn, def_as = default_starnet_path(), default_astap_path()
        def_cc = str(default_cc_models_dir())
        self.graxpert_path = self.qsettings.value("graxpert_path", def_g) or def_g
        self.rc_astro_path = self.qsettings.value("rc_astro_path", def_r) or def_r
        self.starnet_path = self.qsettings.value("starnet_path", def_sn) or def_sn
        self.astap_path = self.qsettings.value("astap_path", def_as) or def_as
        self.cc_models_dir = self.qsettings.value("cc_models_dir", def_cc) or def_cc
        self.cc_use_gpu = self.qsettings.value("cc_use_gpu", True, type=bool)
        self.auto_cleanup_work = self.qsettings.value("auto_cleanup_work", True, type=bool)
        self.last_open_dir = self.qsettings.value("last_open_dir", str(Path.home())) or str(Path.home())
        self.last_export_dir = self.qsettings.value("last_export_dir", self.last_open_dir) or self.last_open_dir
        self.enabled_tools = self._load_enabled_tools()

        self.work_dir: Optional[Path] = None
        self.output_dir: Optional[Path] = None
        self.output_name = "SmartStretch"
        self.ho_img = self.so_img = None
        self.ho_display = self.so_display = None
        self.ho_small = self.so_small = None
        self.bg_model_display = None
        self.linear_stars = self.linear_stars_display = self.linear_stars_small = None
        self.stars_balance: Tuple[float, float] = (1.0, 1.0)
        self.lines_full = self.lines_display = self.lines_small = None
        self._stars_ver = self._lines_ver = 0
        self._prev_display_cache = None
        self._gallery_uses_hdr = False

        self.history = HistoryManager()
        self.is_stretched = False
        self.current_step = 0
        self.completed_steps: set[int] = set()
        self.pending_crop = CropRect()
        self.pending_angle: float = 0.0
        self._space_before = False
        self._show_bg_model = False
        self.active_thread: Optional[TaskThread] = None

        self.ac_params = AutoCropParams()
        self.agr_params = AGRParams()
        self.srgc_params = SRGCParams()
        self.hdr_params = TameCoreParams()
        self.hms_params = HMSParams()
        self.alt_params = AltStretchParams()
        self.sas_params = StatStretchParams()
        self.nbn_params = NBNParams()
        self.rev_params = RevelaParams()
        self.sc_params = StarComposerParams()
        self.cv_channels = self._empty_curves()
        self.cv_chan = "RGB/K"
        self._cv_switching = False

        self._hq_preview = True
        self._live_timer = QTimer(self); self._live_timer.setSingleShot(True); self._live_timer.setInterval(80)
        self._live_timer.timeout.connect(self._on_live_tick)
        self._hq_timer = QTimer(self); self._hq_timer.setSingleShot(True); self._hq_timer.setInterval(240)
        self._hq_timer.timeout.connect(self._on_hq_tick)

        self._build_ui()
        self._log_bridge = GuiLogBridge(self.log_box, log_queue, self)
        self._load_tool_settings()
        self._refresh_cc_status()
        self._refresh_srgc_wcs()
        self._apply_tool_visibility()

        for w in self.findChildren(QPushButton) + self.findChildren(QCheckBox) + self.findChildren(QRadioButton):
            w.setFocusPolicy(Qt.NoFocus)

        QShortcut(QKeySequence.Undo, self, self.undo)
        QShortcut(QKeySequence.Redo, self, self.redo)
        QShortcut(QKeySequence("Ctrl+Y"), self, self.redo)
        self._ui_ready = True
        self.go_to_step(0)

    def _on_live_tick(self) -> None:
        self._hq_preview = False; self.refresh_view(); self._hq_timer.start()

    def _on_hq_tick(self) -> None:
        self._hq_preview = True; self.refresh_view()

    def _migrate_legacy_settings(self) -> None:
        if self.qsettings.value("migrated_from_nebulastretch", False, type=bool):
            return
        legacy = QSettings("Nebulastretch", "App")
        for key in ("graxpert_path", "rc_astro_path", "last_open_dir", "last_export_dir", "tool_settings_json"):
            if not self.qsettings.contains(key) and legacy.contains(key):
                self.qsettings.setValue(key, legacy.value(key))
        self.qsettings.setValue("migrated_from_nebulastretch", True)

    def _load_enabled_tools(self) -> Dict[str, bool]:
        # Standard: RC-Astro nur aktiv, wenn rc-astro.exe gefunden wurde (Free-Tools immer an!)
        defaults = {
            "rc_astro": bool(self.rc_astro_path and Path(self.rc_astro_path).is_file()),
            "cosmic_clarity": True,
            "graxpert": True,
            "starnet": True,
            "astap": True,
        }
        raw = self.qsettings.value("enabled_tools_json", "")
        if raw:
            try:
                saved = json.loads(raw)
                for k in defaults:
                    if k in saved:
                        defaults[k] = bool(saved[k])
            except Exception:
                pass
        return defaults

    @staticmethod
    def _empty_curves() -> Dict[str, dict]:
        cols = {"RGB/K": "#ffffff", "R": "#ff5555", "G": "#55ff55", "B": "#5599ff",
                "L": "#cccccc", "C": "#ffaa00", "S": "#d455d4"}
        return {
            k: {"points": [[0.0, 0.0], [1.0, 1.0]], "color": c, "hist": None, "active": False,
                "lum_range_enabled": False, "lum_show_mask": False,
                "lum_min": 0.0, "lum_max": 1.0, "feather_sigma": 0.25}
            for k, c in cols.items()
        }

    # =========================================================================
    # UI-AUFBAU (KLARE KOPFZEILE MIT VEKTOR-ICONS + 10 STEP-PILLS)
    # =========================================================================

    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(8, 8, 8, 8); outer.setSpacing(10)

        # ---- LINKES PANEL ----
        left = QWidget(); left.setFixedWidth(490)
        left_lay = QVBoxLayout(left); left_lay.setContentsMargins(0, 0, 0, 0); left_lay.setSpacing(7)

        # Obere App-Kopfzeile: Titel links, gut sichtbare Buttons "Einstellungen" & "Über" rechts!
        top_bar = QHBoxLayout(); top_bar.setSpacing(6)
        lbl_brand = QLabel(f"SmartStretch {APP_VERSION}")
        lbl_brand.setStyleSheet("font-size: 12pt; font-weight: bold; color: #8f96ff; padding-left: 2px;")
        btn_cfg = QPushButton(t(" Einstellungen"))
        btn_cfg.setIcon(make_gear_icon(16, "#eef0f8"))
        btn_cfg.setToolTip(t("Einstellungen (Sprache, sichtbare Tools, Pfade & Aufräumen)"))
        btn_cfg.setStyleSheet("padding: 5px 10px; font-size: 9.5pt;")
        btn_cfg.clicked.connect(self._open_settings)

        btn_info = QPushButton(t(" Über"))
        btn_info.setIcon(make_info_icon(16, "#8f96ff"))
        btn_info.setToolTip(t("Über SmartStretch & Lizenzen (GPL-3.0)"))
        btn_info.setStyleSheet("padding: 5px 10px; font-size: 9.5pt;")
        btn_info.clicked.connect(lambda: AboutDialog(self).exec())

        top_bar.addWidget(lbl_brand); top_bar.addStretch(1); top_bar.addWidget(btn_cfg); top_bar.addWidget(btn_info)
        left_lay.addLayout(top_bar)

        # 10 Schritt-Pills gleichmäßig über die volle Breite
        pills_row = QHBoxLayout(); pills_row.setSpacing(5)
        self.step_pills: List[QPushButton] = []
        for i in range(10):
            b = QPushButton(str(i + 1)); b.setObjectName("StepPill"); b.setToolTip(t(STEP_INFO[i][0]))
            b.clicked.connect(lambda _, idx=i: self._on_pill_clicked(idx))
            pills_row.addWidget(b); self.step_pills.append(b)
        pills_row.addStretch(1)
        left_lay.addLayout(pills_row)

        self.lbl_step_title = QLabel(); self.lbl_step_title.setObjectName("StepTitle"); self.lbl_step_title.setAlignment(Qt.AlignCenter); self.lbl_step_title.setWordWrap(True)
        self.lbl_step_sub = QLabel(); self.lbl_step_sub.setObjectName("StepSub"); self.lbl_step_sub.setAlignment(Qt.AlignCenter); self.lbl_step_sub.setWordWrap(True)
        left_lay.addWidget(self.lbl_step_title); left_lay.addWidget(self.lbl_step_sub)

        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.pages = QStackedWidget()
        build_all_pages(self, self.pages)
        scroll.setWidget(self.pages)
        left_lay.addWidget(scroll, 1)

        self.progress = QProgressBar(); self.progress.setRange(0, 100); self.progress.setVisible(False)
        left_lay.addWidget(self.progress)

        con_head = QHBoxLayout()
        lbl_con = QLabel(t("Protokoll")); lbl_con.setStyleSheet("color: #8f96ff; font-weight: bold;")
        self.btn_stop = QPushButton(t("■ Stopp")); self.btn_stop.setObjectName("DangerBtn"); self.btn_stop.setVisible(False); self.btn_stop.clicked.connect(self._cancel_task)
        con_head.addWidget(lbl_con); con_head.addStretch(1); con_head.addWidget(self.btn_stop)
        left_lay.addLayout(con_head)

        self.log_box = QPlainTextEdit(); self.log_box.setReadOnly(True); self.log_box.setFixedHeight(105)
        left_lay.addWidget(self.log_box)

        nav_row = QHBoxLayout()
        self.btn_prev = QPushButton(t("← Zurück")); self.btn_prev.clicked.connect(lambda: self._on_pill_clicked(max(0, self.current_step - 1)))
        self.lbl_step_done = QLabel(""); self.lbl_step_done.setAlignment(Qt.AlignCenter)
        self.lbl_step_done.setStyleSheet("color: #5ee38d; font-weight: bold; font-size: 10pt;")
        self.btn_next = QPushButton(t("Weiter →")); self.btn_next.setObjectName("PrimaryBtn")
        self.btn_next.clicked.connect(self._on_next_clicked)
        nav_row.addWidget(self.btn_prev); nav_row.addWidget(self.lbl_step_done, 1); nav_row.addWidget(self.btn_next)
        left_lay.addLayout(nav_row)

        # ---- RECHTES PANEL ----
        right = QWidget()
        right_lay = QVBoxLayout(right); right_lay.setContentsMargins(0, 0, 0, 0); right_lay.setSpacing(6)

        tb = QHBoxLayout(); tb.setSpacing(6)
        btn_zm = QPushButton("−"); btn_zm.setFixedWidth(32); btn_zm.clicked.connect(lambda: self.viewer.zoom_by(1 / 1.25))
        btn_zp = QPushButton("+"); btn_zp.setFixedWidth(32); btn_zp.clicked.connect(lambda: self.viewer.zoom_by(1.25))
        btn_fit = QPushButton("Fit"); btn_fit.setObjectName("PrimaryBtn"); btn_fit.clicked.connect(lambda: self.viewer.fit_view())
        btn_11 = QPushButton("1:1"); btn_11.clicked.connect(lambda: self.viewer.zoom_1to1())

        self.btn_undo = QPushButton(t("◀ Rückgängig")); self.btn_undo.setEnabled(False); self.btn_undo.clicked.connect(self.undo)
        self.btn_redo = QPushButton("▶"); self.btn_redo.setFixedWidth(36); self.btn_redo.setEnabled(False); self.btn_redo.clicked.connect(self.redo)
        self.btn_history = QPushButton(t("📜 Verlauf")); self.btn_history.setEnabled(False)
        self.btn_history.setToolTip(t("History-Browser öffnen (zu jedem Stand springen oder speichern)"))
        self.btn_history.clicked.connect(self._open_history_browser)
        self.btn_quick_save = QPushButton(t("💾 Speichern")); self.btn_quick_save.setEnabled(False)
        self.btn_quick_save.setToolTip(t("Aktuellen Bildstand sofort speichern (FITS / TIFF / PNG / JPEG)"))
        self.btn_quick_save.clicked.connect(self._quick_save_current)
        self.lbl_hist = QLabel(""); self.lbl_hist.setStyleSheet("color: #9ea3be; font-size: 9.5pt; padding-left: 4px;")

        tb.addWidget(btn_zm); tb.addWidget(btn_zp); tb.addWidget(btn_fit); tb.addWidget(btn_11)
        tb.addSpacing(6); tb.addWidget(self.btn_undo); tb.addWidget(self.btn_redo)
        tb.addWidget(self.btn_history); tb.addWidget(self.btn_quick_save); tb.addWidget(self.lbl_hist)
        tb.addStretch(1)

        self.cb_stack_view = QComboBox(); self.cb_stack_view.addItems([t("HO / Hauptbild"), "SO Stack"])
        self.cb_stack_view.currentIndexChanged.connect(lambda _: self.refresh_view()); self.cb_stack_view.setVisible(False)
        tb.addWidget(self.cb_stack_view)

        self.cb_display = QComboBox(); self.cb_display.addItems(["Auto (linked)", "Auto (unlinked)", "Linear / Original"])
        self.cb_display.currentIndexChanged.connect(lambda _: self.refresh_view())
        tb.addWidget(self.cb_display)

        self.lbl_ba = QLabel(t("Leertaste: Vorher")); self.lbl_ba.setStyleSheet("color: #ffd978; font-weight: bold; font-size: 9.5pt;")
        tb.addWidget(self.lbl_ba)
        right_lay.addLayout(tb)

        self.right_stack = QStackedWidget()
        self.viewer = ImageViewer()
        self.viewer.pixelClicked.connect(self._on_viewer_clicked)
        self.viewer.cropDrawn.connect(self._on_free_crop_drawn)
        self.viewer.angleChanged.connect(lambda a: self._set_pending_angle(a, from_ui=False))

        self.stretch_gallery = StretchGalleryWidget()
        self.stretch_gallery.presetChosen.connect(self._apply_gallery_stretch)
        self.stretch_gallery.closed.connect(self._close_stretch_gallery)

        self.right_stack.addWidget(self.viewer)
        self.right_stack.addWidget(self.stretch_gallery)
        right_lay.addWidget(self.right_stack, 1)

        outer.addWidget(left); outer.addWidget(right, 1)

    # =========================================================================
    # TOOL-SICHTBARKEIT, EINSTELLUNGEN & RESETS
    # =========================================================================

    @staticmethod
    def _set_tabs_vis(tw, flags: List[bool]) -> None:
        if not any(flags):
            flags = [False] * len(flags)
            flags[-1] = True
        for i, vis in enumerate(flags):
            if i < tw.count():
                tw.setTabVisible(i, vis)
        if not tw.isTabVisible(tw.currentIndex()):
            for i, vis in enumerate(flags):
                if vis:
                    tw.setCurrentIndex(i)
                    break

    def _apply_tool_visibility(self) -> None:
        et = self.enabled_tools
        rc, cc = et.get("rc_astro", True), et.get("cosmic_clarity", True)
        grax, sn, astap = et.get("graxpert", True), et.get("starnet", True), et.get("astap", True)

        self._set_tabs_vis(self.grad_tabs, [True, True, grax])
        self.astap_row_widget.setVisible(astap)
        self._set_tabs_vis(self.bxt_tabs, [rc, cc])
        self._set_tabs_vis(self.nxt_tabs, [rc, cc, grax])
        self._set_tabs_vis(self.sxt_tabs, [rc, sn])

        free_p = cc or grax
        any_p = rc or free_p
        self.polish_tabs.setTabVisible(4, any_p)
        if not any_p and self.polish_tabs.currentIndex() == 4:
            self.polish_tabs.setCurrentIndex(1)
        if any_p:
            self._set_tabs_vis(self.polish_ai_tabs, [rc, free_p])
            self.grp_p_ccd.setVisible(cc); self.grp_p_ccs.setVisible(cc)
            self.grp_p_grax.setVisible(grax)

        any_exp = rc or cc
        self.grp_exp_sharpen.setVisible(any_exp)
        if any_exp:
            self._set_tabs_vis(self.exp_sharp_tabs, [rc, cc])

    def _open_settings(self) -> None:
        dlg = SettingsDialog(
            self.graxpert_path, self.rc_astro_path, self.auto_cleanup_work, self.language,
            self.starnet_path, self.cc_models_dir, self.cc_use_gpu, self.astap_path,
            self.enabled_tools, self,
        )
        if dlg.exec() == SettingsDialog.Accepted:
            self.rc_astro_path = dlg.ed_rc.text().strip()
            self.graxpert_path = dlg.ed_grax.text().strip()
            self.starnet_path = dlg.ed_starnet.text().strip()
            self.astap_path = dlg.ed_astap.text().strip()
            self.cc_models_dir = dlg.ed_cc_dir.text().strip() or str(default_cc_models_dir())
            self.cc_use_gpu = dlg.chk_cc_gpu.isChecked()
            self.auto_cleanup_work = dlg.chk_cleanup.isChecked()
            self.enabled_tools = dlg.enabled_tools()

            self.qsettings.setValue("rc_astro_path", self.rc_astro_path)
            self.qsettings.setValue("graxpert_path", self.graxpert_path)
            self.qsettings.setValue("starnet_path", self.starnet_path)
            self.qsettings.setValue("astap_path", self.astap_path)
            self.qsettings.setValue("cc_models_dir", self.cc_models_dir)
            self.qsettings.setValue("cc_use_gpu", self.cc_use_gpu)
            self.qsettings.setValue("auto_cleanup_work", self.auto_cleanup_work)
            self.qsettings.setValue("enabled_tools_json", json.dumps(self.enabled_tools))
            clear_cc_cache()
            self._refresh_cc_status()
            self._apply_tool_visibility()

            new_lang = dlg.selected_language()
            if new_lang != self.language:
                self.language = set_lang(new_lang, self.qsettings)
                lang_name = dict(SUPPORTED_LANGUAGES).get(new_lang, new_lang)
                QMessageBox.information(
                    self, t("Sprache geändert"),
                    t("Die Sprache wurde auf {lang_name} umgestellt.\nBitte starte SmartStretch neu, damit alle Texte übernommen werden.", lang_name=lang_name),
                )
            self.log(t("Einstellungen gespeichert."))

    def _refresh_cc_status(self) -> None:
        st = inspect_cc_status(Path(self.cc_models_dir), self.cc_use_gpu)
        if not st["ort_ok"]:
            msg = t("⚠ onnxruntime fehlt (pip install onnxruntime-directml)")
            self.lbl_cc_sharp_status.setText(msg); self.lbl_cc_sharp_status.setStyleSheet("font-size: 9pt; color: #ff8a80;")
            self.lbl_cc_den_status.setText(msg); self.lbl_cc_den_status.setStyleSheet("font-size: 9pt; color: #ff8a80;")
            return
        prov = st["provider"].replace("ExecutionProvider", "")
        if st["sharpen_ok"]:
            self.lbl_cc_sharp_status.setText(f"● AI4 Sharpen ONNX bereit ({prov})")
            self.lbl_cc_sharp_status.setStyleSheet("font-size: 9pt; color: #5ee38d;")
        else:
            self.lbl_cc_sharp_status.setText(t("⚠ Sharpen-Modelle fehlen – Ordner in ⚙ wählen oder herunterladen"))
            self.lbl_cc_sharp_status.setStyleSheet("font-size: 9pt; color: #ffd978;")
        vars_ok = [n for n, ok in (("Full", st["denoise_full_ok"]), ("Lite", st["denoise_lite_ok"]), ("Walking", st["denoise_1w_ok"])) if ok]
        if vars_ok:
            self.lbl_cc_den_status.setText(f"● AI4 Denoise ONNX bereit: {', '.join(vars_ok)} ({prov})")
            self.lbl_cc_den_status.setStyleSheet("font-size: 9pt; color: #5ee38d;")
        else:
            self.lbl_cc_den_status.setText(t("⚠ Denoise-Modelle fehlen – Ordner in ⚙ wählen oder herunterladen"))
            self.lbl_cc_den_status.setStyleSheet("font-size: 9pt; color: #ffd978;")

    def _refresh_srgc_wcs(self) -> None:
        if not hasattr(self, "lbl_srgc_wcs"):
            return
        if self.ho_img is None:
            self.lbl_srgc_wcs.setText(t("Noch kein Bild geladen."))
            self.lbl_srgc_wcs.setStyleSheet("font-size: 9pt; color: #a6aac2;")
            return
        ok, info = inspect_wcs(self.ho_img)
        if ok:
            self.lbl_srgc_wcs.setText(f"● WCS OK: {info}")
            self.lbl_srgc_wcs.setStyleSheet("font-size: 9pt; color: #5ee38d;")
        else:
            self.lbl_srgc_wcs.setText(t("⚠ Kein WCS im FITS-Header – SRGC benötigt ein plate-solvetes FITS."))
            self.lbl_srgc_wcs.setStyleSheet("font-size: 9pt; color: #ffd978;")

    def _save_tool_settings(self) -> None:
        self.qsettings.setValue("last_open_dir", self.last_open_dir)
        self.qsettings.setValue("last_export_dir", self.last_export_dir)
        self.qsettings.setValue("auto_cleanup_work", self.auto_cleanup_work)
        data = {
            "ac": asdict(self.ac_params), "agr": asdict(self.agr_params), "srgc": asdict(self.srgc_params),
            "hdr": asdict(self.hdr_params), "hms": asdict(self.hms_params), "alt": asdict(self.alt_params),
            "sas": asdict(self.sas_params), "nbn": asdict(self.nbn_params),
            "rev": {"shadow_authority": self.rev_params.shadow_authority, "isolate_stars": self.rev_params.isolate_stars},
            "sc": asdict(self.sc_params),
            "grax": {"sm": self.sl_grax_sm.value(), "corr": self.cb_grax_corr.currentText()},
            "bxt": {"st": self.sl_bxt_st.value(), "ha": self.sl_bxt_ha.value(), "ns": self.sl_bxt_ns.value(),
                    "auto": self.chk_bxt_auto.isChecked(), "psf": self.sl_bxt_psf.value(), "extra": self.ed_bxt_extra.text()},
            "nxt": {"dn": self.sl_nxt_dn.value(), "dt": self.sl_nxt_dt.value(), "extra": self.ed_nxt_extra.text()},
            "pol_str": self.sl_pol_str.value(),
        }
        self.qsettings.setValue("tool_settings_json", json.dumps(data))

    def _load_tool_settings(self) -> None:
        raw = self.qsettings.value("tool_settings_json", "")
        if not raw:
            return
        try:
            d = json.loads(raw)
        except Exception:
            return
        for key, obj, sync in (
            ("ac", self.ac_params, self._sync_ac_ui), ("agr", self.agr_params, self._sync_agr_ui),
            ("srgc", self.srgc_params, self._sync_srgc_ui), ("hdr", self.hdr_params, self._sync_hdr_ui),
            ("hms", self.hms_params, self._sync_hms_ui), ("alt", self.alt_params, self._sync_alt_ui),
            ("sas", self.sas_params, self._sync_sas_ui), ("nbn", self.nbn_params, self._sync_nbn_ui),
            ("sc", self.sc_params, self._sync_sc_ui),
        ):
            if key in d:
                for k, v in d[key].items():
                    if hasattr(obj, k):
                        setattr(obj, k, v)
                sync()
        if "rev" in d:
            self.rev_params.shadow_authority = float(d["rev"].get("shadow_authority", 33.0))
            self.rev_params.isolate_stars = bool(d["rev"].get("isolate_stars", True))
            self._sync_rev_ui()
        if "grax" in d:
            self.sl_grax_sm.setValue(float(d["grax"].get("sm", 0.1)))
            self.cb_grax_corr.setCurrentText(str(d["grax"].get("corr", "Subtraction")))
        if "bxt" in d:
            b = d["bxt"]
            self.sl_bxt_st.setValue(float(b.get("st", 0.50))); self.sl_bxt_ha.setValue(float(b.get("ha", 0.0)))
            self.sl_bxt_ns.setValue(float(b.get("ns", 0.50))); self.chk_bxt_auto.setChecked(bool(b.get("auto", True)))
            self.sl_bxt_psf.setValue(float(b.get("psf", 2.5))); self.ed_bxt_extra.setText(str(b.get("extra", "")))
        if "nxt" in d:
            n = d["nxt"]
            self.sl_nxt_dn.setValue(float(n.get("dn", 0.80))); self.sl_nxt_dt.setValue(float(n.get("dt", 0.15)))
            self.ed_nxt_extra.setText(str(n.get("extra", "")))
        if "pol_str" in d:
            self.sl_pol_str.setValue(float(d["pol_str"]))

    # --- UI Sync & Resets ---
    def _sync_ac_ui(self) -> None:
        self.chk_ac_refine.setChecked(self.ac_params.refine_noise); self.sl_ac_tol.setValue(self.ac_params.noise_tolerance); self.sp_ac_margin.setValue(self.ac_params.margin)
    def _reset_autocrop(self) -> None: self.ac_params = AutoCropParams(); self._sync_ac_ui()
    def _sync_agr_ui(self) -> None:
        p = self.agr_params; self.sl_agr_sc.setValue(p.scale); self.sl_agr_sm.setValue(p.smoothness)
        self.chk_agr_prot.setChecked(p.protect); self.sl_agr_pt.setValue(p.protect_threshold); self.sl_agr_pa.setValue(p.protect_amount)
        self.chk_agr_simp.setChecked(p.simplified); self.cb_agr_mode.setCurrentText(p.mode)
    def _reset_agr(self) -> None: self.agr_params = AGRParams(); self._sync_agr_ui()
    def _sync_srgc_ui(self) -> None:
        p = self.srgc_params; self.cb_srgc_survey.blockSignals(True); self.cb_srgc_survey.setCurrentText(p.survey); self.cb_srgc_survey.blockSignals(False)
        self.sl_srgc_str.setValue(p.strength); self.sp_srgc_deg.blockSignals(True); self.sp_srgc_deg.setValue(p.degree); self.sp_srgc_deg.blockSignals(False)
        self.chk_srgc_rbf.blockSignals(True); self.chk_srgc_rbf.setChecked(p.use_rbf); self.chk_srgc_rbf.blockSignals(False)
        self.sl_srgc_excl.setValue(p.exclude_pct); self.sl_srgc_prot.setValue(p.protect_k)
    def _reset_srgc(self) -> None: self.srgc_params = SRGCParams(); self._sync_srgc_ui()
    def _reset_bxt(self) -> None:
        self.sl_bxt_st.setValue(0.50); self.sl_bxt_ha.setValue(0.0); self.sl_bxt_ns.setValue(0.50)
        self.chk_bxt_auto.setChecked(True); self.sl_bxt_psf.setValue(2.5); self.ed_bxt_extra.clear()
    def _reset_nxt(self) -> None: self.sl_nxt_dn.setValue(0.80); self.sl_nxt_dt.setValue(0.15); self.ed_nxt_extra.clear()
    def _reset_cc_sharpen(self) -> None:
        self.cb_ccs_mode.setCurrentIndex(0); self.sl_ccs_st.setValue(0.50); self.sl_ccs_ns.setValue(0.50)
        self.chk_ccs_auto.setChecked(True); self.sl_ccs_psf.setValue(3.0); self.chk_ccs_sep.setChecked(False); self.chk_ccs_str.setChecked(False)
    def _reset_cc_denoise(self) -> None:
        self.cb_ccd_mode.setCurrentIndex(0); self.sl_ccd_luma.setValue(0.55); self.sl_ccd_col.setValue(0.55)
        self.cb_ccd_var.setCurrentIndex(0); self.chk_ccd_str.setChecked(False)
    def _sync_hdr_ui(self) -> None:
        self.sl_hdr_str.setValue(self.hdr_params.strength); self.sl_hdr_pct.setValue(self.hdr_params.core_pct); self.sl_hdr_det.setValue(self.hdr_params.detail_preserve)
    def _reset_hdr(self) -> None:
        self.hdr_params = TameCoreParams(); self._sync_hdr_ui(); self._update_hdr_info()
        if self.current_step == 6 and self.chk_hdr_live.isChecked(): self._live_timer.start()
    def _sync_hms_ui(self) -> None:
        p = self.hms_params; self.cb_hms_mode.blockSignals(True); self.cb_hms_mode.setCurrentIndex(0 if p.mode == "ready_to_use" else 1); self.cb_hms_mode.blockSignals(False)
        self.hms_rtu_box.setVisible(p.mode == "ready_to_use"); self.hms_sci_box.setVisible(p.mode != "ready_to_use")
        self.cb_hms_prof.blockSignals(True); self.cb_hms_prof.setCurrentText(p.profile); self.cb_hms_prof.blockSignals(False)
        self.sl_hms_bg.setValue(p.target_bg); self.chk_hms_ad.setChecked(p.adaptive_anchor); self.sl_hms_d.setValue(p.log_d)
        self.sl_hms_b.setValue(p.protect_b); self.sl_hms_cv.setValue(p.convergence_power)
        self.sl_hms_st.blockSignals(True); self.sl_hms_st.setValue(p.color_strategy); self.sl_hms_st.blockSignals(False)
        self.sl_hms_le.setValue(p.linear_expansion); self.sl_hms_gr.setValue(p.color_grip); self.sl_hms_sh.setValue(p.shadow_convergence)
    def _reset_hms(self) -> None: self.hms_params = HMSParams(); self._sync_hms_ui(); self._live_timer.start()
    def _sync_alt_ui(self) -> None:
        p = self.alt_params; is_arc = (p.engine == "arcsinh")
        self.cb_alt_mode.blockSignals(True); self.cb_alt_mode.setCurrentIndex(1 if is_arc else 0); self.cb_alt_mode.blockSignals(False)
        self.alt_arc_box.setVisible(is_arc); self.alt_ghs_box.setVisible(not is_arc)
        self.chk_alt_linked.blockSignals(True); self.chk_alt_linked.setChecked(p.linked); self.chk_alt_linked.blockSignals(False)
        self.sl_alt_fac.setValue(p.arcsinh_factor); self.sl_alt_d.setValue(p.ghs_d); self.sl_alt_b.setValue(p.ghs_b)
        self.sl_alt_sp.setValue(p.ghs_sp); self.sl_alt_lp.setValue(p.ghs_lp); self.sl_alt_hp.setValue(p.ghs_hp)
    def _reset_alt(self) -> None:
        self.alt_params = AltStretchParams(); self._sync_alt_ui()
        if self.current_step == 6 and self.stretch_tabs.currentIndex() == 1 and self.chk_alt_live.isChecked(): self._live_timer.start()
    def _sync_sas_ui(self) -> None:
        p = self.sas_params; self.sl_sas_med.setValue(p.target_median); self.sl_sas_sig.setValue(p.blackpoint_sigma); self.sl_sas_sig.setEnabled(not p.no_black_clip)
        for chk, val in ((self.chk_sas_noclip, p.no_black_clip), (self.chk_sas_linked, p.linked), (self.chk_sas_luma, p.luma_only), (self.chk_sas_hdr, p.hdr_compress), (self.chk_sas_crv, p.apply_curves)):
            chk.blockSignals(True); chk.setChecked(val); chk.blockSignals(False)
        self.chk_sas_linked.setEnabled(not p.luma_only); self.sl_sas_lblend.setEnabled(p.luma_only); self.sl_sas_lblend.setValue(p.luma_blend)
        self.cb_sas_lmode.blockSignals(True); self.cb_sas_lmode.setCurrentText(p.luma_mode); self.cb_sas_lmode.blockSignals(False); self.cb_sas_lmode.setEnabled(p.luma_only)
        self.sl_sas_hdr_amt.setEnabled(p.hdr_compress); self.sl_sas_hdr_amt.setValue(p.hdr_amount); self.sl_sas_hdr_knee.setEnabled(p.hdr_compress); self.sl_sas_hdr_knee.setValue(p.hdr_knee)
        self.sl_sas_crv.setEnabled(p.apply_curves); self.sl_sas_crv.setValue(p.curves_boost)
    def _reset_sas(self) -> None:
        self.sas_params = StatStretchParams(); self._sync_sas_ui()
        if self.current_step == 6 and self.stretch_tabs.currentIndex() == 2 and self.chk_sas_live.isChecked(): self._live_timer.start()
    def _sync_nbn_ui(self) -> None:
        p = self.nbn_params; self.cb_nbn_pal.blockSignals(True); self.cb_nbn_pal.setCurrentText(p.palette); self.cb_nbn_pal.blockSignals(False)
        self.cb_nbn_mode.blockSignals(True); self.cb_nbn_mode.setCurrentText(p.blend_mode); self.cb_nbn_mode.blockSignals(False)
        self.sl_nbn_blend.setValue(p.blend_amount); self.sl_nbn_oiii.setValue(p.oiii_boost); self.sl_nbn_sii.setValue(p.sii_boost)
        self.sl_nbn_scnr.setValue(p.scnr); self.sl_nbn_sh.setValue(p.shadow_point); self.sl_nbn_hl.setValue(p.highlight_reduction); self.sl_nbn_br.setValue(p.brightness)
        self.cb_nbn_lt.blockSignals(True); self.cb_nbn_lt.setCurrentText(p.lightness); self.cb_nbn_lt.blockSignals(False)
    def _reset_nbn(self) -> None: self.nbn_params = NBNParams(); self._sync_nbn_ui(); self._live_timer.start()
    def _sync_rev_ui(self) -> None:
        p = self.rev_params; self.sl_rev_tex.setValue(p.texture); self.sl_rev_str.setValue(p.structure); self.sl_rev_shad.setValue(p.shadow_authority)
        self.chk_rev_star.blockSignals(True); self.chk_rev_star.setChecked(p.isolate_stars); self.chk_rev_star.blockSignals(False)
    def _reset_rev(self) -> None:
        self.rev_params = RevelaParams(); self.chk_rev_mask.blockSignals(True); self.chk_rev_mask.setChecked(False); self.chk_rev_mask.blockSignals(False); self._sync_rev_ui()
        if self.current_step == 7 and self.polish_tabs.currentIndex() == 3: self._live_timer.start()
    def _sync_sc_ui(self) -> None:
        p = self.sc_params; self.cb_sc_prof.blockSignals(True); self.cb_sc_prof.setCurrentText(p.profile); self.cb_sc_prof.blockSignals(False)
        self.cb_sc_cm.blockSignals(True); self.cb_sc_cm.setCurrentIndex(0 if p.color_mode == "Planck (PSCM)" else 1); self.cb_sc_cm.blockSignals(False)
        self.sl_sc_sat.setValue(p.pscm_saturation); self.sl_sc_logd.setValue(p.log_d); self.sl_sc_hb.setValue(p.hardness)
        self.chk_sc_ad.setChecked(p.adaptive_anchor); self.sl_sc_gr.setValue(p.color_grip); self.sl_sc_sh.setValue(p.shadow_convergence)
        self.sl_sc_lsr.setValue(p.lsr); self.sl_sc_red.setValue(p.star_reduction); self.sl_sc_hl.setValue(p.optical_healing)
        self.cb_sc_bl.blockSignals(True); self.cb_sc_bl.setCurrentText(p.blend); self.cb_sc_bl.blockSignals(False)
    def _reset_sc(self) -> None: self.sc_params = StarComposerParams(); self._sync_sc_ui(); self._live_timer.start()

    # =========================================================================
    # NAVIGATION, HISTORY, ASYNC-TASKS & WORKSPACE
    # =========================================================================

    def log(self, msg: str) -> None:
        self.logger.error("%s", msg) if msg.startswith("✖") else self.logger.info("%s", msg)

    def _check_pending_crop_before_leave(self, target_step: int) -> bool:
        has_pending = (not self.pending_crop.is_empty) or (abs(self.pending_angle) >= 0.05)
        if self.ho_img is None or self.current_step not in (1, 9) or target_step == self.current_step or not has_pending:
            return True
        r = self.pending_crop
        box = QMessageBox(self); box.setWindowTitle(t("Zuschnitt noch nicht angewendet")); box.setIcon(QMessageBox.Warning)
        box.setText(t("Du hast einen Zuschnitt ausgewählt (Links {l}, Oben {t}, Rechts {r}, Unten {b} px), aber noch nicht auf <b>„✔ Zuschnitt/Auswahl anwenden“</b> geklickt.<br><br>Möchtest du den Zuschnitt jetzt noch anwenden?", l=r.left, t=r.top, r=r.right, b=r.bottom))
        b_apply = box.addButton(t("✔ Jetzt anwenden && weiter"), QMessageBox.AcceptRole)
        box.addButton(t("Ohne Zuschnitt weiter"), QMessageBox.DestructiveRole)
        b_cancel = box.addButton(t("Abbrechen"), QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() == b_cancel:
            return False
        self._apply_pending_crop(step_idx=self.current_step) if box.clickedButton() == b_apply else self._clear_pending_crop()
        return True

    def _check_stretched_before_leave(self, target_step: int) -> bool:
        if self.ho_img is None or self.is_stretched or not (self.current_step < 7 and target_step >= 7):
            return True
        box = QMessageBox(self); box.setWindowTitle(t("Noch kein Stretch angewendet")); box.setIcon(QMessageBox.Warning)
        box.setText(t("Dein Bild ist noch <b>linear (ungestreckt)</b>.<br><br>Schritt 8 (Farbe, Paletten, Kurven &amp; Feinschliff) ist für gestreckte Bilder gedacht – auf linearen Daten reagieren Kurven sonst fast nur auf sehr helle Kerne.<br><br>Möchtest du erst in Schritt 7 strecken oder trotzdem fortfahren?"))
        b_back = box.addButton(t("← Erst in Schritt 7 strecken"), QMessageBox.AcceptRole)
        b_cont = box.addButton(t("Trotzdem weiter"), QMessageBox.DestructiveRole)
        box.setDefaultButton(b_back); box.exec()
        if box.clickedButton() == b_cont:
            return True
        if self.current_step != 6:
            self.go_to_step(6)
        return False

    def _on_next_clicked(self) -> None:
        target = min(9, self.current_step + 1)
        if self._check_pending_crop_before_leave(target) and self._check_stretched_before_leave(target):
            self.go_to_step(target)

    def _on_pill_clicked(self, idx: int) -> None:
        if not self._check_pending_crop_before_leave(idx) or not self._check_stretched_before_leave(idx):
            return
        if idx < self.current_step and self.history.index > 0:
            target_h = next((i for i in range(self.history.index - 1, -1, -1) if self.history.entries[i].step_idx <= idx), None)
            if target_h is not None and target_h < self.history.index:
                cur_e, tgt_e = self.history.entries[self.history.index], self.history.entries[target_h]
                step_lbl = t(STEP_INFO[idx][0])
                box = QMessageBox(self); box.setWindowTitle(t("Wechsel zu {step}", step=step_lbl)); box.setIcon(QMessageBox.Question)
                box.setText(t("Du springst zurück zu <b>{step}</b>.<br><br>Aktueller Stand: <b>#{cur_idx} ({cur_lbl})</b><br>Stand bei Schritt {step_num}: <b>#{tgt_idx} ({tgt_lbl})</b><br><br>Möchtest du dein aktuelles Bild behalten oder auf diesen früheren Stand zurückrollen?",
                              step=step_lbl, cur_idx=self.history.index, cur_lbl=cur_e.label, step_num=idx + 1, tgt_idx=target_h, tgt_lbl=tgt_e.label))
                box.addButton(t("Aktuelles Bild behalten"), QMessageBox.AcceptRole)
                b_roll = box.addButton(t("Auf Stand #{idx} zurückrollen", idx=target_h), QMessageBox.DestructiveRole)
                b_cancel = box.addButton(t("Abbrechen"), QMessageBox.RejectRole)
                box.exec()
                if box.clickedButton() == b_cancel:
                    return
                if box.clickedButton() == b_roll:
                    self._restore_history(target_h); self.log(f"◀ Rollback #{target_h}: {tgt_e.label}")
        self.go_to_step(idx)

    def go_to_step(self, idx: int) -> None:
        self._space_before = False; self.lbl_ba.setText(t("Leertaste: Vorher"))
        if idx != 6: self._close_stretch_gallery()
        self.current_step = idx; self.pages.setCurrentIndex(idx)
        self.lbl_step_title.setText(t(STEP_INFO[idx][0])); self.lbl_step_sub.setText(t(STEP_INFO[idx][1]))
        self.btn_prev.setVisible(idx > 0); self.btn_next.setVisible(idx < 9)
        if idx not in (1, 9):
            for b in (self.btn_free_crop, self.btn_exp_crop):
                if b.isChecked(): b.setChecked(False)
            self.viewer.set_free_crop_mode(False); self.viewer.set_crop_overlay(None); self.viewer.set_rotation_preview(0.0)
        else:
            self.viewer.set_rotation_preview(self.pending_angle)
        if idx != 2 and self._show_bg_model:
            self.btn_show_bg.setChecked(False)
        if idx == 6:
            for chk in (self.chk_hms_live, self.chk_alt_live, self.chk_sas_live):
                chk.blockSignals(True); chk.setChecked(not self.is_stretched); chk.blockSignals(False)
            if self.is_stretched:
                self.chk_hdr_live.blockSignals(True); self.chk_hdr_live.setChecked(False); self.chk_hdr_live.blockSignals(False)
            self._update_hdr_info()
        self.cb_display.blockSignals(True); self.cb_display.setCurrentText("Linear / Original" if (self.is_stretched or idx >= 6) else "Auto (linked)"); self.cb_display.blockSignals(False)
        if idx == 7 and self.ho_img is not None:
            if self.lines_full is None: self._prepare_lines()
            self._cv_refresh_histograms()
        self._update_pills(); self._hq_preview = True; self._live_timer.stop(); self._hq_timer.stop(); self.refresh_view()

    def _update_pills(self) -> None:
        for i, b in enumerate(self.step_pills):
            b.setProperty("active", i == self.current_step); b.setProperty("done", i in self.completed_steps and i != self.current_step)
            b.style().unpolish(b); b.style().polish(b)
        self.lbl_step_done.setText(t("✓ Schritt abgeschlossen") if self.current_step in self.completed_steps else "")

    def _update_history_ui(self) -> None:
        busy = self.active_thread is not None and self.active_thread.isRunning()
        self.btn_undo.setEnabled(not busy and self.history.can_undo); self.btn_redo.setEnabled(not busy and self.history.can_redo)
        self.btn_history.setEnabled(not busy and len(self.history.entries) > 0); self.btn_quick_save.setEnabled(not busy and self.ho_img is not None)
        cur = self.history.current
        if cur:
            short = cur.label if len(cur.label) <= 24 else cur.label[:23] + "…"
            self.lbl_hist.setText(t("Stand {idx}/{total}: {label}", idx=self.history.index, total=len(self.history.entries) - 1, label=short))
            self.btn_undo.setToolTip(t("Rückgängig: {label} (Strg+Z)", label=cur.label) if self.history.can_undo else "")
        else:
            self.lbl_hist.setText("")
        nxt = self.history.next_redo
        self.btn_redo.setToolTip(t("Wiederholen: {label} (Strg+Y)", label=nxt.label) if nxt else "")

    def _open_history_browser(self) -> None:
        if not self.history.entries or (self.active_thread is not None and self.active_thread.isRunning()):
            return
        dlg = HistoryBrowserDialog(self.history, on_export_entry=self._export_history_entry, parent=self)
        if dlg.exec() == HistoryBrowserDialog.Accepted and dlg.selected_index is not None and dlg.selected_index != self.history.index:
            entry = self.history.entries[dlg.selected_index]
            self._restore_history(dlg.selected_index); self.log(f"📜 Jumped to state #{dlg.selected_index}: {entry.label}")

    def _set_workspace_images(self, ho, so, label: str, step_idx: int, force_fit: bool = False) -> None:
        self._space_before = False; self.lbl_ba.setText(t("Leertaste: Vorher"))
        prev_disp = self.ho_display
        self.ho_img, self.ho_display = ho, resize_proxy(ho, DISPLAY_SIDE)
        self.ho_small = resize_proxy(self.ho_display, LIVE_PROXY_SIDE)
        self.so_img = so
        self.so_display = resize_proxy(so, DISPLAY_SIDE) if so is not None else None
        self.so_small = resize_proxy(self.so_display, LIVE_PROXY_SIDE) if self.so_display is not None else None
        self.cb_stack_view.setVisible(so is not None)
        if so is None: self.cb_stack_view.setCurrentIndex(0)
        if self.work_dir is not None:
            self.history.push(self.work_dir, label, step_idx, ho, so, self.linear_stars, self._stars_ver, self.lines_full, self._lines_ver, self.is_stretched)
            self.completed_steps.add(step_idx); self._update_history_ui(); self._update_pills()
            self.log(f"✔ {label} (#{self.history.index})")
        if prev_disp is not None: self._prev_display_cache = prev_disp
        self._refresh_srgc_wcs()
        if self.current_step == 6: self._update_hdr_info()
        self._save_tool_settings(); self._hq_preview = True; self.refresh_view(force_fit=force_fit)

    def _restore_history(self, idx: int) -> None:
        self._space_before = False; self.lbl_ba.setText(t("Leertaste: Vorher")); self._close_stretch_gallery()
        entry, ho, so, stars, lines, prev_disp = self.history.load_entry(idx, DISPLAY_SIDE)
        self.ho_img, self.ho_display = ho, resize_proxy(ho, DISPLAY_SIDE); self.ho_small = resize_proxy(self.ho_display, LIVE_PROXY_SIDE)
        self.so_img = so; self.so_display = resize_proxy(so, DISPLAY_SIDE) if so is not None else None
        self.so_small = resize_proxy(self.so_display, LIVE_PROXY_SIDE) if self.so_display is not None else None
        self._prev_display_cache = prev_disp; self.cb_stack_view.setVisible(so is not None)
        if so is None: self.cb_stack_view.setCurrentIndex(0)

        self.linear_stars = stars
        if stars is not None:
            self.linear_stars_display = resize_proxy(stars, DISPLAY_SIDE); self.linear_stars_small = resize_proxy(self.linear_stars_display, LIVE_PROXY_SIDE)
            self.stars_balance = field_white_balance(stars); self._stars_ver = entry.stars_ver
            self.lbl_stars_status.setText(t("✔ Lineare Sterne bereit für Schritt 9."))
        else:
            self.linear_stars_display = self.linear_stars_small = None
            self.lbl_stars_status.setText(t("Noch keine linearen Sterne extrahiert."))

        self.lines_full = lines
        if lines is not None: self._lines_ver = entry.lines_ver; self._build_small_lines()
        else: self.lines_display = self.lines_small = None

        self.is_stretched = entry.is_stretched
        for chk in (self.chk_hdr_live, self.chk_nbn_live, self.chk_rev_live, self.chk_rev_mask):
            chk.blockSignals(True); chk.setChecked(False); chk.blockSignals(False)
        self.rev_params.texture = 0.0; self.rev_params.structure = 0.0; self._sync_rev_ui()
        self.cv_channels = self._empty_curves()
        for name, rb in self.cv_radios.items(): rb.setText(name)
        if self.current_step == 6:
            for chk in (self.chk_hms_live, self.chk_alt_live, self.chk_sas_live):
                chk.blockSignals(True); chk.setChecked(not self.is_stretched); chk.blockSignals(False)
            self._update_hdr_info()
        self.cb_display.blockSignals(True); self.cb_display.setCurrentText("Linear / Original" if self.is_stretched else "Auto (linked)"); self.cb_display.blockSignals(False)
        self.completed_steps = {e.step_idx for e in self.history.entries[: idx + 1]}
        if not self.is_stretched: self.completed_steps.discard(6)
        self._refresh_srgc_wcs(); self._update_history_ui(); self._update_pills()
        if self.current_step == 7: self._cv_refresh_histograms()
        self._hq_preview = True; self._live_timer.stop(); self._hq_timer.stop(); self.refresh_view(force_fit=False)

    def undo(self) -> None:
        if not (self.active_thread and self.active_thread.isRunning()) and self.history.can_undo:
            lbl = self.history.current.label if self.history.current else ""
            self._restore_history(self.history.index - 1); self.log(f"◀ Undo: {lbl}")

    def redo(self) -> None:
        if not (self.active_thread and self.active_thread.isRunning()) and self.history.can_redo:
            self._restore_history(self.history.index + 1)
            if self.history.current: self.log(f"Redo ▶: {self.history.current.label}")

    def _run_async(self, fn: Callable, on_ok: Callable) -> None:
        if self.active_thread is not None and self.active_thread.isRunning():
            return
        self._space_before = False; self.lbl_ba.setText(t("Leertaste: Vorher"))
        self.progress.setRange(0, 0); self.progress.setVisible(True); self.btn_stop.setVisible(True); self.pages.setEnabled(False)
        for b in (self.btn_undo, self.btn_redo, self.btn_history, self.btn_quick_save): b.setEnabled(False)
        th = TaskThread(fn)
        th.log_msg.connect(self.log)
        th.progress.connect(lambda p: (self.progress.setRange(0, 100), self.progress.setValue(int(p * 100))))
        th.succeeded.connect(lambda res, j=th: self._on_task_done(res, on_ok, j))
        th.failed.connect(lambda err, j=th: self._on_task_failed(err, j))
        th.finished.connect(lambda j=th: setattr(self, "active_thread", None) if self.active_thread is j else None)
        self.active_thread = th; th.start()

    def _on_task_done(self, res, on_ok: Callable, th: TaskThread) -> None:
        if self.active_thread is th: self.active_thread = None
        self.progress.setVisible(False); self.btn_stop.setVisible(False); self.pages.setEnabled(True)
        self._update_history_ui(); on_ok(res)

    def _on_task_failed(self, err: str, th: TaskThread) -> None:
        if self.active_thread is th: self.active_thread = None
        self.progress.setVisible(False); self.btn_stop.setVisible(False); self.pages.setEnabled(True)
        self._update_history_ui(); self.log(f"✖ {err}")
        if err != "Abgebrochen.": QMessageBox.critical(self, t("Fehler"), err)

    def _cancel_task(self) -> None:
        if self.active_thread: self.active_thread.cancel()

    def _clear_workspace(self) -> None:
        if self.auto_cleanup_work and self.work_dir is not None: cleanup_work_dir(self.work_dir)
        self.work_dir = self.output_dir = None; self.output_name = "SmartStretch"
        self.ho_img = self.so_img = self.ho_display = self.so_display = self.ho_small = self.so_small = None
        self.bg_model_display = self.linear_stars = self.linear_stars_display = self.linear_stars_small = None
        self.lines_full = self.lines_display = self.lines_small = self._prev_display_cache = None
        self._show_bg_model = self._gallery_uses_hdr = self.is_stretched = False; self.stars_balance = (1.0, 1.0)
        self.btn_show_bg.blockSignals(True); self.btn_show_bg.setChecked(False); self.btn_show_bg.setEnabled(False); self.btn_show_bg.blockSignals(False)
        self.history.clear(); self.completed_steps.clear(); self._clear_pending_crop()
        self.cb_stack_view.setVisible(False); self.cb_stack_view.setCurrentIndex(0)
        self.cv_channels = self._empty_curves()
        for name, rb in self.cv_radios.items(): rb.setText(name)
        self.rev_params.texture = 0.0; self.rev_params.structure = 0.0; self._sync_rev_ui()
        for chk in (self.chk_hdr_live, self.chk_nbn_live, self.chk_rev_mask): chk.blockSignals(True); chk.setChecked(False); chk.blockSignals(False)
        self.lbl_loaded_info.setText(t("Noch keine Datei geladen.")); self.lbl_stars_status.setText(t("Noch keine linearen Sterne extrahiert."))
        self._refresh_srgc_wcs(); self._update_history_ui()

    def _new_project(self) -> None:
        if self.ho_img is not None and QMessageBox.question(
            self, t("Neues Bild bearbeiten"),
            t("Aktuelles Projekt schließen und in den Startzustand zurückkehren?\n(Stelle sicher, dass du dein fertiges Bild vorher gespeichert hast.)")
        ) != QMessageBox.Yes:
            return
        self._clear_workspace(); self.go_to_step(0); self.log("🔄 Workspace reset – ready for a new image.")

    def _reset_project(self, out_dir: Path, name: str) -> None:
        self._clear_workspace(); self.output_dir = out_dir; self.work_dir = out_dir / "SmartStretch_work"
        self.output_name = name; self.last_open_dir = str(out_dir); self.qsettings.setValue("last_open_dir", self.last_open_dir)

    # =========================================================================
    # DUAL-AUFLÖSUNGS-RENDERING & EVENTS
    # =========================================================================

    def _active_display(self): return self.so_display if (self.cb_stack_view.currentIndex() == 1 and self.so_display is not None) else self.ho_display
    def _active_small(self): return self.so_small if (self.cb_stack_view.currentIndex() == 1 and self.so_small is not None) else self.ho_small
    def _active_full_size(self) -> Optional[Tuple[int, int]]:
        img = self.so_img if (self.cb_stack_view.currentIndex() == 1 and self.so_img is not None) else self.ho_img
        return (img.width, img.height) if img is not None else None

    def refresh_view(self, force_fit: bool = False) -> None:
        if not self._ui_ready: return
        disp_img, small_img = self._active_display(), self._active_small()
        if disp_img is None or small_img is None:
            self.viewer.set_rgb8(None); return
        keep, full_sz = (not force_fit), self._active_full_size()
        disp = self.cb_display.currentText()
        disp_arg = "None" if disp.startswith("Linear") else disp
        s_tab = self.stretch_tabs.currentIndex() if self.current_step == 6 else 0
        stretch_live = (self.chk_alt_live.isChecked() if s_tab == 1 else (self.chk_sas_live.isChecked() if s_tab == 2 else self.chk_hms_live.isChecked())) if self.current_step == 6 else False

        if self._space_before:
            is_live = (
                (self.current_step == 6 and (stretch_live or self.chk_hdr_live.isChecked()))
                or (self.current_step == 7 and ((self.polish_tabs.currentIndex() == 0 and self.chk_nbn_live.isChecked()) or self.polish_tabs.currentIndex() == 2 or (self.polish_tabs.currentIndex() == 3 and self.chk_rev_live.isChecked())))
                or (self.current_step in (8, 9) and self.linear_stars_display is not None)
            )
            if is_live:
                d_prev = "Auto (linked)" if (self.current_step == 6 and stretch_live and not self.is_stretched) else (disp_arg if (self.current_step == 6 and self.chk_hdr_live.isChecked()) else "None")
                self.viewer.set_rgb8(render_rgb8(disp_img, display=d_prev), full_sz, keep_view=keep); return
            if self._prev_display_cache is not None:
                self.viewer.set_rgb8(render_rgb8(self._prev_display_cache, display=disp_arg), full_sz, keep_view=keep); return

        if self.current_step == 2 and self._show_bg_model and self.bg_model_display is not None:
            self.viewer.set_rgb8(render_rgb8(self.bg_model_display, display="Auto (unlinked)"), full_sz, keep_view=keep); return

        live_img = disp_img if self._hq_preview else small_img
        if self.current_step == 6 and (self.chk_hdr_live.isChecked() or stretch_live):
            src = tame_core_hdr(live_img, self.hdr_params) if (self.chk_hdr_live.isChecked() and self.hdr_params.strength > 0.5) else live_img
            if stretch_live:
                stretched = alt_stretch(src, self.alt_params) if s_tab == 1 else (stat_stretch(src, self.sas_params) if s_tab == 2 else hms_stretch(src, self.hms_params))
                self.viewer.set_rgb8(render_rgb8(stretched, display="None"), full_sz, keep_view=keep)
            else:
                self.viewer.set_rgb8(render_rgb8(src, display=disp_arg), full_sz, keep_view=keep)
            return

        if self.current_step == 7:
            tab = self.polish_tabs.currentIndex()
            if tab == 0 and self.chk_nbn_live.isChecked():
                lines_src = self.lines_display if (self._hq_preview and self.lines_display is not None) else self.lines_small
                if lines_src is not None:
                    self.viewer.set_rgb8(render_rgb8(apply_nbn(*lines_src, live_img, self.nbn_params), display="None"), full_sz, keep_view=keep); return
            if tab == 2:
                hwc, c = to_hwc3(live_img), self.cv_channels[self.cv_chan]
                if c["lum_range_enabled"] and c["lum_show_mask"]:
                    m = CurvesCore.compute_luminance_mask(hwc, c["lum_min"], c["lum_max"], c["feather_sigma"])
                    rgb = np.ascontiguousarray(np.clip(np.dstack([m, m, m]) * 255.0, 0, 255).astype(np.uint8))
                else:
                    rgb = np.ascontiguousarray(np.clip(CurvesCore.apply_pipeline_hwc(hwc, self.cv_channels) * 255.0, 0, 255).astype(np.uint8))
                self.viewer.set_rgb8(rgb, full_sz, keep_view=keep); return
            if tab == 3 and self.chk_rev_live.isChecked():
                self.viewer.set_rgb8(render_rgb8(revela_process(live_img, self.rev_params, return_mask=self.chk_rev_mask.isChecked()), display="None"), full_sz, keep_view=keep); return

        if self.current_step == 8 and self.linear_stars_display is not None:
            show_mode = self.sc_view_cb.currentIndex()
            stars_src = self.linear_stars_display if self._hq_preview else self.linear_stars_small
            if show_mode != 2 and stars_src is not None and live_img.width == stars_src.width and live_img.height == stars_src.height:
                fin, st = render_star_composer(live_img, stars_src, self.stars_balance, self.sc_params)
                self.viewer.set_rgb8(render_rgb8(st if show_mode == 1 else fin, display="None"), full_sz, keep_view=keep); return

        if self.current_step == 9 and self.linear_stars_display is not None:
            if disp_img.width == self.linear_stars_display.width and disp_img.height == self.linear_stars_display.height:
                fin, _ = render_star_composer(disp_img, self.linear_stars_display, self.stars_balance, self.sc_params)
                self.viewer.set_rgb8(render_rgb8(fin, display="None"), full_sz, keep_view=keep)
                self.viewer.set_crop_overlay(self.pending_crop); return

        self.viewer.set_rgb8(render_rgb8(disp_img, display=disp_arg), full_sz, keep_view=keep)
        self.viewer.set_crop_overlay(self.pending_crop if self.current_step in (1, 9) else None)

    def changeEvent(self, event) -> None:
        if event.type() == QEvent.WindowDeactivate and self._space_before:
            self._space_before = False; self.lbl_ba.setText(t("Leertaste: Vorher")); self.refresh_view()
        super().changeEvent(event)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key_Escape and self.current_step in (1, 9) and (not self.pending_crop.is_empty or abs(self.pending_angle) >= 0.05):
            self._clear_pending_crop(); return
        if event.key() == Qt.Key_Space and not event.isAutoRepeat() and not isinstance(self.focusWidget(), (QLineEdit, QPlainTextEdit)):
            self._space_before = True; self._hq_timer.stop(); self.lbl_ba.setText(t("VORHER")); self.refresh_view(); return
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event) -> None:
        if event.key() == Qt.Key_Space and not event.isAutoRepeat() and self._space_before:
            self._space_before = False; self.lbl_ba.setText(t("Leertaste: Vorher")); self.refresh_view(); return
        super().keyReleaseEvent(event)

    def closeEvent(self, event) -> None:
        self._save_tool_settings()
        if self.auto_cleanup_work and self.work_dir is not None: cleanup_work_dir(self.work_dir)
        self.logger.info("SmartStretch closed."); self._log_bridge.stop(); super().closeEvent(event)