from __future__ import annotations
import copy
from dataclasses import asdict
import json
import sys
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from PySide6.QtCore import QEvent, Qt, QSettings, QTimer
from PySide6.QtGui import QColor, QIcon, QImage, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFileDialog, QFrame, QHBoxLayout,
    QLabel, QLineEdit, QMainWindow, QMessageBox, QPlainTextEdit, QProgressBar,
    QPushButton, QRadioButton, QScrollArea, QStackedWidget, QVBoxLayout, QWidget,
)

from i18n import SUPPORTED_LANGUAGES, get_lang, init_lang, set_lang, t
from logger_setup import GuiLogBridge, setup_logging
from ui_widgets import (
    APP_VERSION, STEP_INFO, STYLESHEET,
    AboutDialog, ImageViewer, NebulaSplash, SettingsDialog, TaskThread,
)

DISPLAY_SIDE = 2400      # Gestochen scharfe Anzeige (auch beim Zoomen & auf 4K-Monitoren)
LIVE_PROXY_SIDE = 1200   # Flüssige Live-Slider-Vorschau

np = cv2 = None
AstroImage = CropRect = None
apply_crop = read_any_image = read_fits = resize_proxy = None
render_rgb8 = scan_fits_hdus = union_crop = write_fits = write_tiff16 = None
build_bxt_args = build_nxt_args = default_windows_paths = inspect_rc_params = None
default_astap_path = default_starnet_path = run_astap_solve = None
run_graxpert = run_graxpert_denoise = run_rc_astro = run_starnet = None
CCDenoiseParams = CCSharpenParams = cc_denoise = cc_sharpen = clear_cc_cache = None
default_cc_models_dir = download_cc_models = inspect_cc_status = mtf_pre_stretch = mtf_unstretch = None
AGRParams = run_auto_gradient = None
SRGCParams = inspect_wcs = run_srgc = None
AutoCropParams = hybrid_auto_crop = None
RevelaParams = revela_process = None
AltStretchParams = ALT_STRETCH_PRESETS = alt_stretch = apply_alt_preset = estimate_ghs_sp = None
StatStretchParams = stat_stretch = None
CurvesCore = HMSParams = NBNParams = StarComposerParams = TameCoreParams = None
STRETCH_PRESETS = analyze_core_hdr = apply_nbn = apply_stretch_preset = crop_by_aspect = None
extract_sho_lines = field_white_balance = hms_auto_solve = hms_stretch = None
linear_background_neutralize = linear_star_white_balance = None
largest_rotated_crop = render_star_composer = rotate_free = tame_core_hdr = None
HistoryBrowserDialog = HistoryManager = cleanup_work_dir = build_all_pages = StretchGalleryWidget = None


def _to_hwc3(img):
    """Wandelt 1-Kanal- oder 3-Kanal-AstroImage sicher in float32 (H, W, 3) um (Mono-FITS-sicher)."""
    if img.channels >= 3:
        return np.ascontiguousarray(img.data[:3].transpose(1, 2, 0), dtype=np.float32)
    return np.ascontiguousarray(np.dstack([img.data[0]] * 3), dtype=np.float32)


def load_heavy_modules(splash: NebulaSplash) -> None:
    global np, cv2, AstroImage, CropRect
    global apply_crop, read_any_image, read_fits, resize_proxy
    global render_rgb8, scan_fits_hdus, union_crop, write_fits, write_tiff16
    global build_bxt_args, build_nxt_args, default_windows_paths, inspect_rc_params
    global default_astap_path, default_starnet_path, run_astap_solve
    global run_graxpert, run_graxpert_denoise, run_rc_astro, run_starnet
    global CCDenoiseParams, CCSharpenParams, cc_denoise, cc_sharpen, clear_cc_cache
    global default_cc_models_dir, download_cc_models, inspect_cc_status, mtf_pre_stretch, mtf_unstretch
    global AGRParams, run_auto_gradient, SRGCParams, inspect_wcs, run_srgc, AutoCropParams, hybrid_auto_crop
    global RevelaParams, revela_process
    global AltStretchParams, ALT_STRETCH_PRESETS, alt_stretch, apply_alt_preset, estimate_ghs_sp
    global StatStretchParams, stat_stretch
    global CurvesCore, HMSParams, NBNParams, StarComposerParams, TameCoreParams
    global STRETCH_PRESETS, analyze_core_hdr, apply_nbn, apply_stretch_preset, crop_by_aspect
    global extract_sho_lines, field_white_balance, hms_auto_solve, hms_stretch
    global linear_background_neutralize, linear_star_white_balance
    global largest_rotated_crop, render_star_composer, rotate_free, tame_core_hdr
    global HistoryBrowserDialog, HistoryManager, cleanup_work_dir, build_all_pages, StretchGalleryWidget

    splash.set_progress(18, t("Lade NumPy & OpenCV…"))
    import numpy as _np, cv2 as _cv2
    np, cv2 = _np, _cv2

    splash.set_progress(45, t("Lade FITS- & TIFF-Engine (Astropy)…"))
    import astro_core as ac
    AstroImage, CropRect = ac.AstroImage, ac.CropRect
    apply_crop, read_any_image, read_fits, resize_proxy = ac.apply_crop, ac.read_any_image, ac.read_fits, ac.resize_proxy
    render_rgb8, scan_fits_hdus = ac.render_rgb8, ac.scan_fits_hdus
    union_crop, write_fits, write_tiff16 = ac.union_crop, ac.write_fits, ac.write_tiff16

    splash.set_progress(70, t("Lade AutoCrop-, Gradienten- & VeraLux-Engines…"))
    import external_tools as et
    build_bxt_args, build_nxt_args = et.build_bxt_args, et.build_nxt_args
    default_windows_paths, inspect_rc_params = et.default_windows_paths, et.inspect_rc_params
    default_astap_path, default_starnet_path = et.default_astap_path, et.default_starnet_path
    run_astap_solve = et.run_astap_solve
    run_graxpert, run_graxpert_denoise = et.run_graxpert, et.run_graxpert_denoise
    run_rc_astro, run_starnet = et.run_rc_astro, et.run_starnet

    import cosmic_clarity_engine as cce
    CCDenoiseParams, CCSharpenParams = cce.CCDenoiseParams, cce.CCSharpenParams
    cc_denoise, cc_sharpen, clear_cc_cache = cce.cc_denoise, cce.cc_sharpen, cce.clear_cc_cache
    default_cc_models_dir, download_cc_models = cce.default_cc_models_dir, cce.download_cc_models
    inspect_cc_status = cce.inspect_cc_status
    mtf_pre_stretch, mtf_unstretch = cce.mtf_pre_stretch, cce.mtf_unstretch

    import gradient_engine as ge
    AGRParams, run_auto_gradient = ge.AGRParams, ge.run_auto_gradient

    import srgc_engine as se
    SRGCParams, inspect_wcs, run_srgc = se.SRGCParams, se.inspect_wcs, se.run_srgc

    import autocrop_engine as ace
    AutoCropParams, hybrid_auto_crop = ace.AutoCropParams, ace.hybrid_auto_crop

    import revela_engine as re_eng
    RevelaParams, revela_process = re_eng.RevelaParams, re_eng.revela_process

    import arcsinh_stretch_engine as ase
    AltStretchParams, ALT_STRETCH_PRESETS = ase.AltStretchParams, ase.ALT_STRETCH_PRESETS
    alt_stretch, apply_alt_preset, estimate_ghs_sp = ase.alt_stretch, ase.apply_alt_preset, ase.estimate_ghs_sp

    import stat_stretch_engine as sse
    StatStretchParams, stat_stretch = sse.StatStretchParams, sse.stat_stretch

    import veralux_engines as ve
    CurvesCore, HMSParams, NBNParams = ve.CurvesCore, ve.HMSParams, ve.NBNParams
    StarComposerParams, TameCoreParams = ve.StarComposerParams, ve.TameCoreParams
    STRETCH_PRESETS, analyze_core_hdr = ve.STRETCH_PRESETS, ve.analyze_core_hdr
    apply_nbn, apply_stretch_preset, crop_by_aspect = ve.apply_nbn, ve.apply_stretch_preset, ve.crop_by_aspect
    extract_sho_lines, field_white_balance = ve.extract_sho_lines, ve.field_white_balance
    hms_auto_solve, hms_stretch = ve.hms_auto_solve, ve.hms_stretch
    linear_background_neutralize = ve.linear_background_neutralize
    linear_star_white_balance = ve.linear_star_white_balance
    largest_rotated_crop, rotate_free = ve.largest_rotated_crop, ve.rotate_free
    render_star_composer, tame_core_hdr = ve.render_star_composer, ve.tame_core_hdr

    splash.set_progress(88, t("Starte Oberfläche…"))
    from history_dialog import HistoryBrowserDialog as _HBD
    from history_manager import HistoryManager as _HM, cleanup_work_dir as _CWD
    from ui_pages import build_all_pages as _BAP
    from stretch_gallery import StretchGalleryWidget as _SGW
    HistoryBrowserDialog, HistoryManager, cleanup_work_dir, build_all_pages, StretchGalleryWidget = _HBD, _HM, _CWD, _BAP, _SGW


class MainWindow(QMainWindow):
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
        def_sn = default_starnet_path()
        def_as = default_astap_path()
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

        self.work_dir: Optional[Path] = None
        self.output_dir: Optional[Path] = None
        self.output_name = "SmartStretch"
        self.ho_img = self.so_img = None
        self.ho_display = self.so_display = None     # 2400 px scharf für Ansicht & HQ-Vorschau
        self.ho_small = self.so_small = None         # 1200 px schnell beim Slider-Ziehen
        self.bg_model_display = None
        self.linear_stars = self.linear_stars_display = self.linear_stars_small = None
        self.stars_balance: Tuple[float, float] = (1.0, 1.0)
        self.lines_full = self.lines_display = self.lines_small = None
        self._stars_ver = 0
        self._lines_ver = 0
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

        # Zweistufige Live-Vorschau: schnell auf 1200 px beim Ziehen → scharf auf 2400 px nach 240 ms Ruhe
        self._hq_preview = True
        self._live_timer = QTimer(self)
        self._live_timer.setSingleShot(True)
        self._live_timer.setInterval(80)
        self._live_timer.timeout.connect(self._on_live_tick)

        self._hq_timer = QTimer(self)
        self._hq_timer.setSingleShot(True)
        self._hq_timer.setInterval(240)
        self._hq_timer.timeout.connect(self._on_hq_tick)

        self._build_ui()
        self._log_bridge = GuiLogBridge(self.log_box, log_queue, self)
        self._load_tool_settings()
        self._refresh_cc_status()

        for w in self.findChildren(QPushButton) + self.findChildren(QCheckBox) + self.findChildren(QRadioButton):
            w.setFocusPolicy(Qt.NoFocus)

        QShortcut(QKeySequence.Undo, self, self.undo)
        QShortcut(QKeySequence.Redo, self, self.redo)
        QShortcut(QKeySequence("Ctrl+Y"), self, self.redo)
        self._ui_ready = True
        self.go_to_step(0)

    def _on_live_tick(self) -> None:
        self._hq_preview = False
        self.refresh_view()
        self._hq_timer.start()

    def _on_hq_tick(self) -> None:
        self._hq_preview = True
        self.refresh_view()

    def _migrate_legacy_settings(self) -> None:
        """Übernimmt einmalig gespeicherte Pfade & Tool-Einstellungen aus Nebulastretch."""
        if self.qsettings.value("migrated_from_nebulastretch", False, type=bool):
            return
        legacy = QSettings("Nebulastretch", "App")
        for key in ("graxpert_path", "rc_astro_path", "last_open_dir", "last_export_dir", "tool_settings_json"):
            if not self.qsettings.contains(key) and legacy.contains(key):
                self.qsettings.setValue(key, legacy.value(key))
        self.qsettings.setValue("migrated_from_nebulastretch", True)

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

    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(8, 8, 8, 8); outer.setSpacing(10)

        # ---- LINKES PANEL ----
        left = QWidget(); left.setFixedWidth(485)
        left_lay = QVBoxLayout(left); left_lay.setContentsMargins(0, 0, 0, 0); left_lay.setSpacing(7)

        pills_row = QHBoxLayout(); pills_row.setSpacing(4)
        self.step_pills: List[QPushButton] = []
        for i in range(10):
            b = QPushButton(str(i + 1)); b.setObjectName("StepPill"); b.setToolTip(t(STEP_INFO[i][0]))
            b.clicked.connect(lambda _, idx=i: self._on_pill_clicked(idx))
            pills_row.addWidget(b); self.step_pills.append(b)
        pills_row.addStretch(1)
        btn_info = QPushButton("ℹ"); btn_info.setFixedSize(30, 30); btn_info.setToolTip(t("Über SmartStretch & Lizenzen (GPL-3.0)"))
        btn_info.clicked.connect(lambda: AboutDialog(self).exec())
        btn_cfg = QPushButton("⚙"); btn_cfg.setFixedSize(30, 30); btn_cfg.setToolTip(t("Einstellungen (Tool-Pfade & Aufräumen)"))
        btn_cfg.clicked.connect(self._open_settings)
        pills_row.addWidget(btn_info); pills_row.addWidget(btn_cfg)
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

        self.log_box = QPlainTextEdit(); self.log_box.setReadOnly(True); self.log_box.setFixedHeight(110)
        left_lay.addWidget(self.log_box)

        nav_row = QHBoxLayout()
        self.btn_prev = QPushButton(t("← Zurück")); self.btn_prev.clicked.connect(lambda: self._on_pill_clicked(max(0, self.current_step - 1)))
        self.lbl_step_done = QLabel("")
        self.lbl_step_done.setAlignment(Qt.AlignCenter)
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
    # EINSTELLUNGEN MERKEN & STANDARD-RESETS
    # =========================================================================

    def _save_tool_settings(self) -> None:
        self.qsettings.setValue("last_open_dir", self.last_open_dir)
        self.qsettings.setValue("last_export_dir", self.last_export_dir)
        self.qsettings.setValue("auto_cleanup_work", self.auto_cleanup_work)
        data = {
            "ac": asdict(self.ac_params),
            "agr": asdict(self.agr_params),
            "srgc": asdict(self.srgc_params),
            "hdr": asdict(self.hdr_params),
            "hms": asdict(self.hms_params),
            "alt": asdict(self.alt_params),
            "sas": asdict(self.sas_params),
            "nbn": asdict(self.nbn_params),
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
        if "ac" in d:
            for k, v in d["ac"].items():
                if hasattr(self.ac_params, k):
                    setattr(self.ac_params, k, v)
            self._sync_ac_ui()
        if "agr" in d:
            for k, v in d["agr"].items():
                if hasattr(self.agr_params, k):
                    setattr(self.agr_params, k, v)
            self._sync_agr_ui()
        if "srgc" in d:
            for k, v in d["srgc"].items():
                if hasattr(self.srgc_params, k):
                    setattr(self.srgc_params, k, v)
            self._sync_srgc_ui()
        if "hdr" in d:
            for k, v in d["hdr"].items():
                if hasattr(self.hdr_params, k):
                    setattr(self.hdr_params, k, v)
            self._sync_hdr_ui()
        if "hms" in d:
            for k, v in d["hms"].items():
                if hasattr(self.hms_params, k):
                    setattr(self.hms_params, k, v)
            self._sync_hms_ui()
        if "alt" in d:
            for k, v in d["alt"].items():
                if hasattr(self.alt_params, k):
                    setattr(self.alt_params, k, v)
            self._sync_alt_ui()
        if "sas" in d:
            for k, v in d["sas"].items():
                if hasattr(self.sas_params, k):
                    setattr(self.sas_params, k, v)
            self._sync_sas_ui()
        if "nbn" in d:
            for k, v in d["nbn"].items():
                if hasattr(self.nbn_params, k):
                    setattr(self.nbn_params, k, v)
            self._sync_nbn_ui()
        if "rev" in d:
            r = d["rev"]
            self.rev_params.shadow_authority = float(r.get("shadow_authority", 33.0))
            self.rev_params.isolate_stars = bool(r.get("isolate_stars", True))
            self._sync_rev_ui()
        if "sc" in d:
            for k, v in d["sc"].items():
                if hasattr(self.sc_params, k):
                    setattr(self.sc_params, k, v)
            self._sync_sc_ui()
        if "grax" in d:
            self.sl_grax_sm.setValue(float(d["grax"].get("sm", 0.1)))
            self.cb_grax_corr.setCurrentText(str(d["grax"].get("corr", "Subtraction")))
        if "bxt" in d:
            b = d["bxt"]
            self.sl_bxt_st.setValue(float(b.get("st", 0.50)))
            self.sl_bxt_ha.setValue(float(b.get("ha", 0.0)))
            self.sl_bxt_ns.setValue(float(b.get("ns", 0.50)))
            self.chk_bxt_auto.setChecked(bool(b.get("auto", True)))
            self.sl_bxt_psf.setValue(float(b.get("psf", 2.5)))
            self.ed_bxt_extra.setText(str(b.get("extra", "")))
        if "nxt" in d:
            n = d["nxt"]
            self.sl_nxt_dn.setValue(float(n.get("dn", 0.80)))
            self.sl_nxt_dt.setValue(float(n.get("dt", 0.15)))
            self.ed_nxt_extra.setText(str(n.get("extra", "")))
        if "pol_str" in d:
            self.sl_pol_str.setValue(float(d["pol_str"]))

    def _sync_ac_ui(self) -> None:
        self.chk_ac_refine.setChecked(self.ac_params.refine_noise)
        self.sl_ac_tol.setValue(self.ac_params.noise_tolerance)
        self.sp_ac_margin.setValue(self.ac_params.margin)

    def _reset_autocrop(self) -> None:
        self.ac_params = AutoCropParams(); self._sync_ac_ui()

    def _sync_agr_ui(self) -> None:
        p = self.agr_params
        self.sl_agr_sc.setValue(p.scale); self.sl_agr_sm.setValue(p.smoothness)
        self.chk_agr_prot.setChecked(p.protect); self.sl_agr_pt.setValue(p.protect_threshold)
        self.sl_agr_pa.setValue(p.protect_amount); self.chk_agr_simp.setChecked(p.simplified)
        self.cb_agr_mode.setCurrentText(p.mode)

    def _reset_agr(self) -> None:
        self.agr_params = AGRParams(); self._sync_agr_ui()

    def _sync_srgc_ui(self) -> None:
        p = self.srgc_params
        self.cb_srgc_survey.blockSignals(True); self.cb_srgc_survey.setCurrentText(p.survey); self.cb_srgc_survey.blockSignals(False)
        self.sl_srgc_str.setValue(p.strength)
        self.sp_srgc_deg.blockSignals(True); self.sp_srgc_deg.setValue(p.degree); self.sp_srgc_deg.blockSignals(False)
        self.chk_srgc_rbf.blockSignals(True); self.chk_srgc_rbf.setChecked(p.use_rbf); self.chk_srgc_rbf.blockSignals(False)
        self.sl_srgc_excl.setValue(p.exclude_pct)
        self.sl_srgc_prot.setValue(p.protect_k)

    def _reset_srgc(self) -> None:
        self.srgc_params = SRGCParams(); self._sync_srgc_ui()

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

    def _reset_bxt(self) -> None:
        self.sl_bxt_st.setValue(0.50); self.sl_bxt_ha.setValue(0.0); self.sl_bxt_ns.setValue(0.50)
        self.chk_bxt_auto.setChecked(True); self.sl_bxt_psf.setValue(2.5); self.ed_bxt_extra.clear()

    def _reset_nxt(self) -> None:
        self.sl_nxt_dn.setValue(0.80); self.sl_nxt_dt.setValue(0.15); self.ed_nxt_extra.clear()

    def _reset_cc_sharpen(self) -> None:
        self.cb_ccs_mode.setCurrentIndex(0)
        self.sl_ccs_st.setValue(0.50); self.sl_ccs_ns.setValue(0.50)
        self.chk_ccs_auto.setChecked(True); self.sl_ccs_psf.setValue(3.0)
        self.chk_ccs_sep.setChecked(False); self.chk_ccs_str.setChecked(False)

    def _reset_cc_denoise(self) -> None:
        self.cb_ccd_mode.setCurrentIndex(0)
        self.sl_ccd_luma.setValue(0.55); self.sl_ccd_col.setValue(0.55)
        self.cb_ccd_var.setCurrentIndex(0); self.chk_ccd_str.setChecked(False)

    def _sync_hdr_ui(self) -> None:
        p = self.hdr_params
        self.sl_hdr_str.setValue(p.strength)
        self.sl_hdr_pct.setValue(p.core_pct)
        self.sl_hdr_det.setValue(p.detail_preserve)

    def _reset_hdr(self) -> None:
        self.hdr_params = TameCoreParams(); self._sync_hdr_ui()
        self._update_hdr_info()
        if self.current_step == 6 and self.chk_hdr_live.isChecked():
            self._live_timer.start()

    def _sync_hms_ui(self) -> None:
        p = self.hms_params
        self.cb_hms_mode.blockSignals(True); self.cb_hms_mode.setCurrentIndex(0 if p.mode == "ready_to_use" else 1); self.cb_hms_mode.blockSignals(False)
        self.hms_rtu_box.setVisible(p.mode == "ready_to_use"); self.hms_sci_box.setVisible(p.mode != "ready_to_use")
        self.cb_hms_prof.blockSignals(True); self.cb_hms_prof.setCurrentText(p.profile); self.cb_hms_prof.blockSignals(False)
        self.sl_hms_bg.setValue(p.target_bg); self.chk_hms_ad.setChecked(p.adaptive_anchor)
        self.sl_hms_d.setValue(p.log_d); self.sl_hms_b.setValue(p.protect_b); self.sl_hms_cv.setValue(p.convergence_power)
        self.sl_hms_st.blockSignals(True); self.sl_hms_st.setValue(p.color_strategy); self.sl_hms_st.blockSignals(False)
        self.sl_hms_le.setValue(p.linear_expansion); self.sl_hms_gr.setValue(p.color_grip); self.sl_hms_sh.setValue(p.shadow_convergence)

    def _reset_hms(self) -> None:
        self.hms_params = HMSParams(); self._sync_hms_ui(); self._live_timer.start()

    def _sync_alt_ui(self) -> None:
        p = self.alt_params
        is_arc = (p.engine == "arcsinh")
        self.cb_alt_mode.blockSignals(True); self.cb_alt_mode.setCurrentIndex(1 if is_arc else 0); self.cb_alt_mode.blockSignals(False)
        self.alt_arc_box.setVisible(is_arc); self.alt_ghs_box.setVisible(not is_arc)
        self.chk_alt_linked.blockSignals(True); self.chk_alt_linked.setChecked(p.linked); self.chk_alt_linked.blockSignals(False)
        self.sl_alt_fac.setValue(p.arcsinh_factor)
        self.sl_alt_d.setValue(p.ghs_d); self.sl_alt_b.setValue(p.ghs_b)
        self.sl_alt_sp.setValue(p.ghs_sp); self.sl_alt_lp.setValue(p.ghs_lp); self.sl_alt_hp.setValue(p.ghs_hp)

    def _reset_alt(self) -> None:
        self.alt_params = AltStretchParams(); self._sync_alt_ui()
        if self.current_step == 6 and self.stretch_tabs.currentIndex() == 1 and self.chk_alt_live.isChecked():
            self._live_timer.start()

    def _sync_sas_ui(self) -> None:
        p = self.sas_params
        self.sl_sas_med.setValue(p.target_median)
        self.sl_sas_sig.setValue(p.blackpoint_sigma)
        self.sl_sas_sig.setEnabled(not p.no_black_clip)
        for chk, val in (
            (self.chk_sas_noclip, p.no_black_clip),
            (self.chk_sas_linked, p.linked),
            (self.chk_sas_luma, p.luma_only),
            (self.chk_sas_hdr, p.hdr_compress),
            (self.chk_sas_crv, p.apply_curves),
        ):
            chk.blockSignals(True); chk.setChecked(val); chk.blockSignals(False)
        self.chk_sas_linked.setEnabled(not p.luma_only)
        self.sl_sas_lblend.setEnabled(p.luma_only); self.sl_sas_lblend.setValue(p.luma_blend)
        self.cb_sas_lmode.blockSignals(True); self.cb_sas_lmode.setCurrentText(p.luma_mode); self.cb_sas_lmode.blockSignals(False)
        self.cb_sas_lmode.setEnabled(p.luma_only)
        self.sl_sas_hdr_amt.setEnabled(p.hdr_compress); self.sl_sas_hdr_amt.setValue(p.hdr_amount)
        self.sl_sas_hdr_knee.setEnabled(p.hdr_compress); self.sl_sas_hdr_knee.setValue(p.hdr_knee)
        self.sl_sas_crv.setEnabled(p.apply_curves); self.sl_sas_crv.setValue(p.curves_boost)

    def _reset_sas(self) -> None:
        self.sas_params = StatStretchParams(); self._sync_sas_ui()
        if self.current_step == 6 and self.stretch_tabs.currentIndex() == 2 and self.chk_sas_live.isChecked():
            self._live_timer.start()

    def _sync_nbn_ui(self) -> None:
        p = self.nbn_params
        self.cb_nbn_pal.blockSignals(True); self.cb_nbn_pal.setCurrentText(p.palette); self.cb_nbn_pal.blockSignals(False)
        self.cb_nbn_mode.blockSignals(True); self.cb_nbn_mode.setCurrentText(p.blend_mode); self.cb_nbn_mode.blockSignals(False)
        self.sl_nbn_blend.setValue(p.blend_amount); self.sl_nbn_oiii.setValue(p.oiii_boost)
        self.sl_nbn_sii.setValue(p.sii_boost); self.sl_nbn_scnr.setValue(p.scnr)
        self.sl_nbn_sh.setValue(p.shadow_point); self.sl_nbn_hl.setValue(p.highlight_reduction)
        self.sl_nbn_br.setValue(p.brightness)
        self.cb_nbn_lt.blockSignals(True); self.cb_nbn_lt.setCurrentText(p.lightness); self.cb_nbn_lt.blockSignals(False)

    def _reset_nbn(self) -> None:
        self.nbn_params = NBNParams(); self._sync_nbn_ui(); self._live_timer.start()

    def _sync_rev_ui(self) -> None:
        p = self.rev_params
        self.sl_rev_tex.setValue(p.texture)
        self.sl_rev_str.setValue(p.structure)
        self.sl_rev_shad.setValue(p.shadow_authority)
        self.chk_rev_star.blockSignals(True)
        self.chk_rev_star.setChecked(p.isolate_stars)
        self.chk_rev_star.blockSignals(False)

    def _reset_rev(self) -> None:
        self.rev_params = RevelaParams()
        self.chk_rev_mask.blockSignals(True); self.chk_rev_mask.setChecked(False); self.chk_rev_mask.blockSignals(False)
        self._sync_rev_ui()
        if self.current_step == 7 and self.polish_tabs.currentIndex() == 3:
            self._live_timer.start()

    def _sync_sc_ui(self) -> None:
        p = self.sc_params
        self.cb_sc_prof.blockSignals(True); self.cb_sc_prof.setCurrentText(p.profile); self.cb_sc_prof.blockSignals(False)
        self.cb_sc_cm.blockSignals(True); self.cb_sc_cm.setCurrentIndex(0 if p.color_mode == "Planck (PSCM)" else 1); self.cb_sc_cm.blockSignals(False)
        self.sl_sc_sat.setValue(p.pscm_saturation); self.sl_sc_logd.setValue(p.log_d); self.sl_sc_hb.setValue(p.hardness)
        self.chk_sc_ad.setChecked(p.adaptive_anchor); self.sl_sc_gr.setValue(p.color_grip)
        self.sl_sc_sh.setValue(p.shadow_convergence); self.sl_sc_lsr.setValue(p.lsr)
        self.sl_sc_red.setValue(p.star_reduction); self.sl_sc_hl.setValue(p.optical_healing)
        self.cb_sc_bl.blockSignals(True); self.cb_sc_bl.setCurrentText(p.blend); self.cb_sc_bl.blockSignals(False)

    def _reset_sc(self) -> None:
        self.sc_params = StarComposerParams(); self._sync_sc_ui(); self._live_timer.start()

    # =========================================================================
    # NAVIGATION, SCHRITT-RÜCKROLL-ABFRAGE, CROP- & STRETCH-SCHUTZ & HISTORY
    # =========================================================================

    def log(self, msg: str) -> None:
        if msg.startswith("✖"):
            self.logger.error("%s", msg)
        else:
            self.logger.info("%s", msg)

    def _refresh_cc_status(self) -> None:
        st = inspect_cc_status(Path(self.cc_models_dir), self.cc_use_gpu)
        if not st["ort_ok"]:
            msg = t("⚠ onnxruntime fehlt (pip install onnxruntime-directml)")
            col = "#ff8a80"
            self.lbl_cc_sharp_status.setText(msg); self.lbl_cc_sharp_status.setStyleSheet(f"font-size: 9pt; color: {col};")
            self.lbl_cc_den_status.setText(msg); self.lbl_cc_den_status.setStyleSheet(f"font-size: 9pt; color: {col};")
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

    def _open_settings(self) -> None:
        dlg = SettingsDialog(
            self.graxpert_path, self.rc_astro_path, self.auto_cleanup_work, self.language,
            self.starnet_path, self.cc_models_dir, self.cc_use_gpu, self.astap_path, self,
        )
        if dlg.exec() == SettingsDialog.Accepted:
            self.rc_astro_path = dlg.ed_rc.text().strip()
            self.graxpert_path = dlg.ed_grax.text().strip()
            self.starnet_path = dlg.ed_starnet.text().strip()
            self.astap_path = dlg.ed_astap.text().strip()
            self.cc_models_dir = dlg.ed_cc_dir.text().strip() or str(default_cc_models_dir())
            self.cc_use_gpu = dlg.chk_cc_gpu.isChecked()
            self.auto_cleanup_work = dlg.chk_cleanup.isChecked()
            self.qsettings.setValue("rc_astro_path", self.rc_astro_path)
            self.qsettings.setValue("graxpert_path", self.graxpert_path)
            self.qsettings.setValue("starnet_path", self.starnet_path)
            self.qsettings.setValue("astap_path", self.astap_path)
            self.qsettings.setValue("cc_models_dir", self.cc_models_dir)
            self.qsettings.setValue("cc_use_gpu", self.cc_use_gpu)
            self.qsettings.setValue("auto_cleanup_work", self.auto_cleanup_work)
            clear_cc_cache()
            self._refresh_cc_status()

            new_lang = dlg.selected_language()
            if new_lang != self.language:
                self.language = set_lang(new_lang, self.qsettings)
                lang_name = dict(SUPPORTED_LANGUAGES).get(new_lang, new_lang)
                QMessageBox.information(
                    self, t("Sprache geändert"),
                    t("Die Sprache wurde auf {lang_name} umgestellt.\nBitte starte SmartStretch neu, damit alle Texte übernommen werden.", lang_name=lang_name),
                )
            self.log(t("Einstellungen gespeichert."))

    def _log_rc_flags(self, product: str) -> None:
        params = inspect_rc_params(self.rc_astro_path, product)
        if not params:
            self.log(f"Could not read flags from rc-astro {product} --json (check path).")
            return
        self.log(f"Detected {product.upper()} flags: " + ", ".join(f"{p['flag']} ({p.get('type')})" for p in params if p.get("flag")))

    def _check_pending_crop_before_leave(self, target_step: int) -> bool:
        """Warnt, falls ein Zuschnitt oder eine Drehung ausgewählt, aber noch nicht angewendet wurde."""
        has_pending = (not self.pending_crop.is_empty) or (abs(self.pending_angle) >= 0.05)
        if (self.ho_img is None or self.current_step not in (1, 9)
                or target_step == self.current_step or not has_pending):
            return True
        r = self.pending_crop
        box = QMessageBox(self)
        box.setWindowTitle(t("Zuschnitt noch nicht angewendet"))
        box.setIcon(QMessageBox.Warning)
        box.setText(t(
            "Du hast einen Zuschnitt ausgewählt (Links {l}, Oben {t}, Rechts {r}, Unten {b} px), "
            "aber noch nicht auf <b>„✔ Zuschnitt/Auswahl anwenden“</b> geklickt.<br><br>"
            "Möchtest du den Zuschnitt jetzt noch anwenden?",
            l=r.left, t=r.top, r=r.right, b=r.bottom,
        ))
        b_apply = box.addButton(t("✔ Jetzt anwenden && weiter"), QMessageBox.AcceptRole)
        b_skip = box.addButton(t("Ohne Zuschnitt weiter"), QMessageBox.DestructiveRole)
        b_cancel = box.addButton(t("Abbrechen"), QMessageBox.RejectRole)
        box.exec()
        clicked = box.clickedButton()
        if clicked == b_cancel:
            return False
        if clicked == b_apply:
            self._apply_pending_crop(step_idx=self.current_step)
        else:
            self._clear_pending_crop()
        return True

    def _check_stretched_before_leave(self, target_step: int) -> bool:
        """Warnt beim Wechsel nach Schritt 8+, wenn das Bild noch linear (ungestreckt) ist."""
        if self.ho_img is None or self.is_stretched or not (self.current_step < 7 and target_step >= 7):
            return True
        box = QMessageBox(self)
        box.setWindowTitle(t("Noch kein Stretch angewendet"))
        box.setIcon(QMessageBox.Warning)
        box.setText(t(
            "Dein Bild ist noch <b>linear (ungestreckt)</b>.<br><br>"
            "Schritt 8 (Farbe, Paletten, Kurven &amp; Feinschliff) ist für gestreckte Bilder gedacht – "
            "auf linearen Daten reagieren Kurven sonst fast nur auf sehr helle Kerne.<br><br>"
            "Möchtest du erst in Schritt 7 strecken oder trotzdem fortfahren?"
        ))
        b_back = box.addButton(t("← Erst in Schritt 7 strecken"), QMessageBox.AcceptRole)
        b_cont = box.addButton(t("Trotzdem weiter"), QMessageBox.DestructiveRole)
        box.setDefaultButton(b_back)
        box.exec()
        if box.clickedButton() == b_cont:
            return True
        if self.current_step != 6:
            self.go_to_step(6)
        return False

    def _on_next_clicked(self) -> None:
        target = min(9, self.current_step + 1)
        if not self._check_pending_crop_before_leave(target):
            return
        if not self._check_stretched_before_leave(target):
            return
        self.go_to_step(target)

    def _on_pill_clicked(self, idx: int) -> None:
        if not self._check_pending_crop_before_leave(idx):
            return
        if not self._check_stretched_before_leave(idx):
            return
        if idx < self.current_step and self.history.index > 0:
            target_h = None
            for i in range(self.history.index - 1, -1, -1):
                if self.history.entries[i].step_idx <= idx:
                    target_h = i
                    break
            if target_h is not None and target_h < self.history.index:
                cur_e = self.history.entries[self.history.index]
                tgt_e = self.history.entries[target_h]
                step_lbl = t(STEP_INFO[idx][0])
                box = QMessageBox(self)
                box.setWindowTitle(t("Wechsel zu {step}", step=step_lbl))
                box.setIcon(QMessageBox.Question)
                box.setText(t(
                    "Du springst zurück zu <b>{step}</b>.<br><br>"
                    "Aktueller Stand: <b>#{cur_idx} ({cur_lbl})</b><br>"
                    "Stand bei Schritt {step_num}: <b>#{tgt_idx} ({tgt_lbl})</b><br><br>"
                    "Möchtest du dein aktuelles Bild behalten oder auf diesen früheren Stand zurückrollen?",
                    step=step_lbl, cur_idx=self.history.index, cur_lbl=cur_e.label,
                    step_num=idx + 1, tgt_idx=target_h, tgt_lbl=tgt_e.label,
                ))
                b_keep = box.addButton(t("Aktuelles Bild behalten"), QMessageBox.AcceptRole)
                b_roll = box.addButton(t("Auf Stand #{idx} zurückrollen", idx=target_h), QMessageBox.DestructiveRole)
                b_cancel = box.addButton(t("Abbrechen"), QMessageBox.RejectRole)
                box.exec()
                clicked = box.clickedButton()
                if clicked == b_cancel:
                    return
                if clicked == b_roll:
                    self._restore_history(target_h)
                    self.log(f"◀ Rollback #{target_h}: {tgt_e.label}")
        self.go_to_step(idx)

    def go_to_step(self, idx: int) -> None:
        self._space_before = False
        self.lbl_ba.setText(t("Leertaste: Vorher"))
        if idx != 6:
            self._close_stretch_gallery()
        self.current_step = idx
        self.pages.setCurrentIndex(idx)
        self.lbl_step_title.setText(t(STEP_INFO[idx][0]))
        self.lbl_step_sub.setText(t(STEP_INFO[idx][1]))
        self.btn_prev.setVisible(idx > 0)
        self.btn_next.setVisible(idx < 9)

        if idx not in (1, 9):
            for b in (self.btn_free_crop, self.btn_exp_crop):
                if b.isChecked():
                    b.setChecked(False)
            self.viewer.set_free_crop_mode(False)
            self.viewer.set_crop_overlay(None)
            self.viewer.set_rotation_preview(0.0)
        else:
            self.viewer.set_rotation_preview(self.pending_angle)
        if idx != 2 and self._show_bg_model:
            self.btn_show_bg.setChecked(False)
        if idx == 6:
            self.chk_hms_live.blockSignals(True); self.chk_hms_live.setChecked(not self.is_stretched); self.chk_hms_live.blockSignals(False)
            self.chk_alt_live.blockSignals(True); self.chk_alt_live.setChecked(not self.is_stretched); self.chk_alt_live.blockSignals(False)
            self.chk_sas_live.blockSignals(True); self.chk_sas_live.setChecked(not self.is_stretched); self.chk_sas_live.blockSignals(False)
            if self.is_stretched:
                self.chk_hdr_live.blockSignals(True); self.chk_hdr_live.setChecked(False); self.chk_hdr_live.blockSignals(False)
            self._update_hdr_info()

        self.cb_display.blockSignals(True)
        self.cb_display.setCurrentText("Linear / Original" if (self.is_stretched or idx >= 6) else "Auto (linked)")
        self.cb_display.blockSignals(False)

        if idx == 7 and self.ho_img is not None:
            if self.lines_full is None:
                self._prepare_lines()
            self._cv_refresh_histograms()

        self._update_pills()
        self._hq_preview = True
        self._live_timer.stop()
        self._hq_timer.stop()
        self.refresh_view()

    def _update_pills(self) -> None:
        for i, b in enumerate(self.step_pills):
            b.setProperty("active", i == self.current_step)
            b.setProperty("done", i in self.completed_steps and i != self.current_step)
            b.style().unpolish(b); b.style().polish(b)
        self.lbl_step_done.setText(t("✓ Schritt abgeschlossen") if self.current_step in self.completed_steps else "")

    def _update_history_ui(self) -> None:
        busy = self.active_thread is not None and self.active_thread.isRunning()
        self.btn_undo.setEnabled(not busy and self.history.can_undo)
        self.btn_redo.setEnabled(not busy and self.history.can_redo)
        self.btn_history.setEnabled(not busy and len(self.history.entries) > 0)
        self.btn_quick_save.setEnabled(not busy and self.ho_img is not None)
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
        if dlg.exec() == HistoryBrowserDialog.Accepted and dlg.selected_index is not None:
            idx = dlg.selected_index
            if idx != self.history.index:
                entry = self.history.entries[idx]
                self._restore_history(idx)
                self.log(f"📜 Jumped to state #{idx}: {entry.label}")

    def _save_image_via_dialog(self, img_or_fn, suggested_stem: str, prefer_fits: bool, tag: str) -> None:
        """Speichert ein beliebiges AstroImage (oder Callable -> AstroImage) als FITS/TIFF/PNG/JPEG."""
        filters = [
            "32-Bit FITS (*.fits)",
            "16-Bit TIFF (*.tif)",
            "PNG (*.png)",
            "JPEG 95% (*.jpg)",
        ]
        if not prefer_fits:
            filters = [filters[1], filters[0], filters[2], filters[3]]
        default_ext = "fits" if prefer_fits else "tif"
        start_dir = Path(self.last_export_dir) if Path(self.last_export_dir).is_dir() else (self.output_dir or Path.home())
        default_path = str(start_dir / f"{suggested_stem}.{default_ext}")
        p, sel_filter = QFileDialog.getSaveFileName(self, t("Stand speichern"), default_path, ";;".join(filters))
        if not p:
            return
        out_p = Path(p)
        if not out_p.suffix:
            ext_map = {"32-Bit FITS (*.fits)": ".fits", "16-Bit TIFF (*.tif)": ".tif", "PNG (*.png)": ".png", "JPEG 95% (*.jpg)": ".jpg"}
            out_p = out_p.with_suffix(ext_map.get(sel_filter, f".{default_ext}"))
        self.last_export_dir = str(out_p.parent)
        self.qsettings.setValue("last_export_dir", self.last_export_dir)

        def work(log, prog, cancelled):
            log(f"Saving {tag} → {out_p.name}…")
            img_out = img_or_fn() if callable(img_or_fn) else img_or_fn
            ext = out_p.suffix.lower().lstrip(".")
            if ext in ("fits", "fit", "fts"):
                write_fits(img_out, out_p, [f"SmartStretch {tag}"])
            elif ext in ("tif", "tiff"):
                write_tiff16(img_out, out_p)
            else:
                rgb = render_rgb8(img_out, display="None")
                h, w, _ = rgb.shape
                QImage(rgb.tobytes(), w, h, w * 3, QImage.Format_RGB888).save(str(out_p), quality=95)
            return out_p

        self._run_async(work, lambda saved: self.log(f"✔ Saved: {saved}"))

    def _quick_save_current(self) -> None:
        if self.ho_img is None:
            return
        step_num = self.current_step + 1
        use_so = (self.cb_stack_view.currentIndex() == 1 and self.so_img is not None)
        if not use_so and self.current_step in (8, 9) and self.linear_stars is not None:
            ho, stars, bal, sp = self.ho_img, self.linear_stars, self.stars_balance, copy.deepcopy(self.sc_params)
            if stars.width == ho.width and stars.height == ho.height:
                self._save_image_via_dialog(
                    lambda: render_star_composer(ho, stars, bal, sp)[0],
                    f"{self.output_name}_step{step_num:02d}_final",
                    prefer_fits=False,
                    tag=f"step {step_num}",
                )
                return
        src = self.so_img if use_so else self.ho_img
        suffix = f"_step{step_num:02d}_SO" if use_so else f"_step{step_num:02d}"
        self._save_image_via_dialog(src, f"{self.output_name}{suffix}", prefer_fits=(not self.is_stretched), tag=f"step {step_num}")

    def _export_history_entry(self, idx: int) -> None:
        if not (0 <= idx < len(self.history.entries)):
            return
        entry = self.history.entries[idx]
        stem = f"{self.output_name}_h{idx:02d}_s{entry.step_idx + 1:02d}"
        self._save_image_via_dialog(
            lambda p=entry.ho_path: read_fits(p),
            stem,
            prefer_fits=(not entry.is_stretched),
            tag=f"state #{idx} ({entry.label})",
        )

    def _set_workspace_images(self, ho, so, label: str, step_idx: int, force_fit: bool = False) -> None:
        self._space_before = False
        self.lbl_ba.setText(t("Leertaste: Vorher"))
        prev_disp = self.ho_display
        self.ho_img = ho
        self.ho_display = resize_proxy(ho, DISPLAY_SIDE)
        self.ho_small = resize_proxy(self.ho_display, LIVE_PROXY_SIDE)
        self.so_img = so
        self.so_display = resize_proxy(so, DISPLAY_SIDE) if so is not None else None
        self.so_small = resize_proxy(self.so_display, LIVE_PROXY_SIDE) if self.so_display is not None else None
        self.cb_stack_view.setVisible(so is not None)
        if so is None:
            self.cb_stack_view.setCurrentIndex(0)
        if self.work_dir is not None:
            self.history.push(self.work_dir, label, step_idx, ho, so,
                              self.linear_stars, self._stars_ver, self.lines_full, self._lines_ver, self.is_stretched)
            self.completed_steps.add(step_idx)
            self._update_history_ui()
            self._update_pills()
            self.log(f"✔ {label} (#{self.history.index})")
        if prev_disp is not None:
            self._prev_display_cache = prev_disp
        self._refresh_srgc_wcs()
        if self.current_step == 6:
            self._update_hdr_info()
        self._save_tool_settings()
        self._hq_preview = True
        self.refresh_view(force_fit=force_fit)

    def _restore_history(self, idx: int) -> None:
        self._space_before = False
        self.lbl_ba.setText(t("Leertaste: Vorher"))
        self._close_stretch_gallery()
        entry, ho, so, stars, lines, prev_disp = self.history.load_entry(idx, DISPLAY_SIDE)
        self.ho_img = ho
        self.ho_display = resize_proxy(ho, DISPLAY_SIDE)
        self.ho_small = resize_proxy(self.ho_display, LIVE_PROXY_SIDE)
        self.so_img = so
        self.so_display = resize_proxy(so, DISPLAY_SIDE) if so is not None else None
        self.so_small = resize_proxy(self.so_display, LIVE_PROXY_SIDE) if self.so_display is not None else None
        self._prev_display_cache = prev_disp

        self.cb_stack_view.setVisible(so is not None)
        if so is None:
            self.cb_stack_view.setCurrentIndex(0)

        self.linear_stars = stars
        if stars is not None:
            self.linear_stars_display = resize_proxy(stars, DISPLAY_SIDE)
            self.linear_stars_small = resize_proxy(self.linear_stars_display, LIVE_PROXY_SIDE)
            self.stars_balance = field_white_balance(stars)
            self._stars_ver = entry.stars_ver
            self.lbl_stars_status.setText(t("✔ Lineare Sterne bereit für Schritt 9."))
        else:
            self.linear_stars_display = self.linear_stars_small = None
            self.lbl_stars_status.setText(t("Noch keine linearen Sterne extrahiert."))

        self.lines_full = lines
        if lines is not None:
            self._lines_ver = entry.lines_ver
            self._build_small_lines()
        else:
            self.lines_display = self.lines_small = None

        self.is_stretched = entry.is_stretched

        # Ungespeicherte Live-Overlays (HDR, Palette, Kurven, Revela) zurücksetzen,
        # damit das wiederhergestellte Bild niemals von einer alten Live-Vorschau überdeckt wird!
        for chk in (self.chk_hdr_live, self.chk_nbn_live, self.chk_rev_live, self.chk_rev_mask):
            chk.blockSignals(True); chk.setChecked(False); chk.blockSignals(False)
        self.rev_params.texture = 0.0
        self.rev_params.structure = 0.0
        self._sync_rev_ui()
        self.cv_channels = self._empty_curves()
        for name, rb in self.cv_radios.items():
            rb.setText(name)

        if self.current_step == 6:
            self.chk_hms_live.blockSignals(True); self.chk_hms_live.setChecked(not self.is_stretched); self.chk_hms_live.blockSignals(False)
            self.chk_alt_live.blockSignals(True); self.chk_alt_live.setChecked(not self.is_stretched); self.chk_alt_live.blockSignals(False)
            self.chk_sas_live.blockSignals(True); self.chk_sas_live.setChecked(not self.is_stretched); self.chk_sas_live.blockSignals(False)
            self._update_hdr_info()

        self.cb_display.blockSignals(True)
        self.cb_display.setCurrentText("Linear / Original" if self.is_stretched else "Auto (linked)")
        self.cb_display.blockSignals(False)
        self.completed_steps = {e.step_idx for e in self.history.entries[: idx + 1]}
        if not self.is_stretched:
            self.completed_steps.discard(6)
        self._refresh_srgc_wcs()
        self._update_history_ui()
        self._update_pills()
        if self.current_step == 7:
            self._cv_refresh_histograms()
        self._hq_preview = True
        self._live_timer.stop()
        self._hq_timer.stop()
        self.refresh_view(force_fit=False)

    def undo(self) -> None:
        if self.active_thread is not None and self.active_thread.isRunning():
            return
        if self.history.can_undo:
            lbl = self.history.current.label if self.history.current else ""
            self._restore_history(self.history.index - 1)
            self.log(f"◀ Undo: {lbl}")

    def redo(self) -> None:
        if self.active_thread is not None and self.active_thread.isRunning():
            return
        if self.history.can_redo:
            self._restore_history(self.history.index + 1)
            if self.history.current:
                self.log(f"Redo ▶: {self.history.current.label}")

    def _run_async(self, fn: Callable, on_ok: Callable) -> None:
        if self.active_thread is not None and self.active_thread.isRunning():
            return
        self._space_before = False
        self.lbl_ba.setText(t("Leertaste: Vorher"))
        self.progress.setRange(0, 0); self.progress.setVisible(True)
        self.btn_stop.setVisible(True); self.pages.setEnabled(False)
        self.btn_undo.setEnabled(False); self.btn_redo.setEnabled(False)
        self.btn_history.setEnabled(False); self.btn_quick_save.setEnabled(False)
        t_job = TaskThread(fn)
        t_job.log_msg.connect(self.log)
        t_job.progress.connect(lambda p: (self.progress.setRange(0, 100), self.progress.setValue(int(p * 100))))
        t_job.succeeded.connect(lambda res, th=t_job: self._on_task_done(res, on_ok, th))
        t_job.failed.connect(lambda err, th=t_job: self._on_task_failed(err, th))
        t_job.finished.connect(lambda th=t_job: self._cleanup_thread(th))
        self.active_thread = t_job
        t_job.start()

    def _cleanup_thread(self, th: TaskThread) -> None:
        if self.active_thread is th:
            self.active_thread = None

    def _on_task_done(self, res, on_ok: Callable, th: TaskThread) -> None:
        if self.active_thread is th:
            self.active_thread = None
        self.progress.setVisible(False); self.btn_stop.setVisible(False); self.pages.setEnabled(True)
        self._update_history_ui()
        on_ok(res)

    def _on_task_failed(self, err: str, th: TaskThread) -> None:
        if self.active_thread is th:
            self.active_thread = None
        self.progress.setVisible(False); self.btn_stop.setVisible(False); self.pages.setEnabled(True)
        self._update_history_ui()
        self.log(f"✖ {err}")
        if err != "Abgebrochen.":
            QMessageBox.critical(self, t("Fehler"), err)

    def _cancel_task(self) -> None:
        if self.active_thread:
            self.active_thread.cancel()

    # =========================================================================
    # AKTIONEN DER SCHRITTE 1–10
    # =========================================================================

    def _clear_workspace(self) -> None:
        if self.auto_cleanup_work and self.work_dir is not None:
            cleanup_work_dir(self.work_dir)
        self.work_dir = None
        self.output_dir = None
        self.output_name = "SmartStretch"
        self.ho_img = self.so_img = None
        self.ho_display = self.so_display = None
        self.ho_small = self.so_small = None
        self.bg_model_display = None
        self._show_bg_model = False
        self.btn_show_bg.blockSignals(True); self.btn_show_bg.setChecked(False); self.btn_show_bg.setEnabled(False); self.btn_show_bg.blockSignals(False)
        self.linear_stars = self.linear_stars_display = self.linear_stars_small = None
        self.stars_balance = (1.0, 1.0)
        self.lines_full = self.lines_display = self.lines_small = None
        self._prev_display_cache = None
        self._gallery_uses_hdr = False
        self.is_stretched = False
        self.history.clear()
        self.completed_steps.clear()
        self._set_crop_spins(CropRect())
        self.cb_stack_view.setVisible(False); self.cb_stack_view.setCurrentIndex(0)
        self.cv_channels = self._empty_curves()
        for name, rb in self.cv_radios.items():
            rb.setText(name)
        self.rev_params.texture = 0.0
        self.rev_params.structure = 0.0
        self._sync_rev_ui()
        for chk in (self.chk_hdr_live, self.chk_nbn_live, self.chk_rev_mask):
            chk.blockSignals(True); chk.setChecked(False); chk.blockSignals(False)
        self.lbl_loaded_info.setText(t("Noch keine Datei geladen."))
        self.lbl_stars_status.setText(t("Noch keine linearen Sterne extrahiert."))
        self._refresh_srgc_wcs()
        self._update_history_ui()

    def _new_project(self) -> None:
        if self.ho_img is not None:
            if QMessageBox.question(
                self, t("Neues Bild bearbeiten"),
                t("Aktuelles Projekt schließen und in den Startzustand zurückkehren?\n"
                  "(Stelle sicher, dass du dein fertiges Bild vorher gespeichert hast.)")
            ) != QMessageBox.Yes:
                return
        self._clear_workspace()
        self.go_to_step(0)
        self.log("🔄 Workspace reset – ready for a new image.")

    def _reset_project(self, out_dir: Path, name: str) -> None:
        self._clear_workspace()
        self.output_dir = out_dir
        self.work_dir = out_dir / "SmartStretch_work"
        self.output_name = name
        self.last_open_dir = str(out_dir)
        self.qsettings.setValue("last_open_dir", self.last_open_dir)

    def _load_single_or_draco(self) -> None:
        filt = "FITS / TIFF (*.fits *.fit *.fts *.tif *.tiff);;FITS (*.fits *.fit *.fts);;TIFF (*.tif *.tiff);;All (*.*)"
        p, _ = QFileDialog.getOpenFileName(self, t("FITS- / TIFF-Datei öffnen"), self.last_open_dir, filt)
        if not p:
            return
        path = Path(p)
        try:
            if path.suffix.lower() in (".tif", ".tiff"):
                self._reset_project(path.parent, path.stem)
                ho = read_any_image(path)
                self.lbl_loaded_info.setText(f"✔ TIFF: {path.name}\n{ho.width}×{ho.height} px, {ho.channels} ch")
                self._set_workspace_images(ho, None, path.name, 0, force_fit=True)
                return

            hdus = scan_fits_hdus(path)
            if not hdus:
                raise ValueError("No image data found in this FITS file.")
            self._reset_project(path.parent, path.stem)
            so_hdu = next((h.index for h in hdus if h.role == "SO"), None)
            ho_hdu = next((h.index for h in hdus if h.role == "HO"), None)
            if len(hdus) >= 2 and so_hdu is not None and ho_hdu is not None and so_hdu != ho_hdu:
                so, ho = read_fits(path, so_hdu), read_fits(path, ho_hdu)
                self.lbl_loaded_info.setText(f"✔ Draco SHO: {path.name}\nSO (#{so_hdu+1}) + HO (#{ho_hdu+1}) · {ho.width}×{ho.height} px")
                self._set_workspace_images(ho, so, f"{path.name} (SHO)", 0, force_fit=True)
            else:
                ho = read_fits(path, ho_hdu if ho_hdu is not None else hdus[0].index)
                self.lbl_loaded_info.setText(f"✔ {path.name}\n{ho.width}×{ho.height} px, {ho.channels} ch")
                self._set_workspace_images(ho, None, path.name, 0, force_fit=True)
        except Exception as e:
            self.logger.exception("Fehler beim Laden von %s", path)
            QMessageBox.critical(self, t("Fehler beim Laden"), str(e))

    def _load_two_stacks(self) -> None:
        filt = "FITS / TIFF (*.fits *.fit *.fts *.tif *.tiff);;FITS (*.fits *.fit *.fts);;TIFF (*.tif *.tiff)"
        p_so, _ = QFileDialog.getOpenFileName(self, t("1/2: SO-Stack wählen"), self.last_open_dir, filt)
        if not p_so:
            return
        p_ho, _ = QFileDialog.getOpenFileName(self, t("2/2: HO-Stack wählen"), str(Path(p_so).parent), filt)
        if not p_ho:
            return
        try:
            so, ho = read_any_image(Path(p_so)), read_any_image(Path(p_ho))
            if so.width != ho.width or so.height != ho.height:
                raise ValueError(f"Size mismatch: SO {so.width}×{so.height} vs HO {ho.width}×{ho.height}")
            self._reset_project(Path(p_ho).parent, Path(p_ho).stem + "_SHO")
            self.lbl_loaded_info.setText(f"✔ SHO:\nSO: {Path(p_so).name}\nHO: {Path(p_ho).name}\n{ho.width}×{ho.height} px")
            self._set_workspace_images(ho, so, "SO + HO", 0, force_fit=True)
        except Exception as e:
            self.logger.exception("Fehler beim Laden der zwei Stacks (%s, %s)", p_so, p_ho)
            QMessageBox.critical(self, t("Fehler"), str(e))

    def _set_crop_spins(self, r, update_overlay: bool = True) -> None:
        self.pending_crop = r
        for sp, val in ((self.sp_cl, r.left), (self.sp_ct, r.top), (self.sp_cr, r.right), (self.sp_cb, r.bottom)):
            sp.blockSignals(True); sp.setValue(val); sp.blockSignals(False)
        if update_overlay:
            self.viewer.set_crop_overlay(r)

    def _on_crop_spin(self, attr: str, val: int) -> None:
        setattr(self.pending_crop, attr, val); self.viewer.set_crop_overlay(self.pending_crop)

    def _on_crop_lock_changed(self, ratio) -> None:
        for cb in (self.cb_crop_lock, self.cb_exp_lock):
            idx = cb.findData(ratio)
            if idx >= 0 and cb.currentIndex() != idx:
                cb.blockSignals(True); cb.setCurrentIndex(idx); cb.blockSignals(False)
        self.viewer.set_aspect_lock(ratio)

    def _set_pending_angle(self, angle_deg: float, from_ui: bool = False) -> None:
        ang = max(-45.0, min(45.0, round(float(angle_deg), 1)))
        self.pending_angle = ang
        for sl in (self.sl_crop_angle, self.sl_exp_angle):
            if abs(sl.value() - ang) > 1e-3:
                sl.setValue(ang, emit=False)
        self.viewer.set_rotation_preview(ang)
        # Wenn ohne Rahmen gedreht wird, automatisch größtes eckenfreies Rechteck aufspannen
        if self.ho_img is not None and abs(ang) >= 0.1 and self.pending_crop.is_empty:
            self._set_crop_spins(largest_rotated_crop(self.ho_img.width, self.ho_img.height, ang))

    def _toggle_free_crop(self, on: bool) -> None:
        self.viewer.set_free_crop_mode(on)
        if on:
            self.log("Free crop active: drag to draw, pull corners/edges to resize, drag outside to rotate.")

    def _on_free_crop_drawn(self, l: int, t_px: int, r: int, b: int) -> None:
        # Live-Update der Spinboxen ohne Overlay zurückzusetzen (Rahmen bleibt direkt weiter ziehbar!)
        self._set_crop_spins(CropRect(l, t_px, r, b), update_overlay=False)

    def _clear_pending_crop(self) -> None:
        self._set_crop_spins(CropRect())
        self.pending_angle = 0.0
        for sl in (self.sl_crop_angle, self.sl_exp_angle):
            sl.setValue(0.0, emit=False)
        self.viewer.set_rotation_preview(0.0)
        for btn in (self.btn_free_crop, self.btn_exp_crop):
            if btn.isChecked():
                btn.setChecked(False)

    def _crop_auto_detect(self) -> None:
        if self.ho_img is None:
            return
        r, info = hybrid_auto_crop(self.ho_img, self.ac_params)
        if self.so_img is not None:
            r2, _ = hybrid_auto_crop(self.so_img, self.ac_params)
            r = union_crop(r, r2)
        self._set_crop_spins(r)
        self.log(f"Hybrid Auto-Crop: {info}")

    def _crop_percent(self, pct: float) -> None:
        if self.ho_img is None:
            return
        dx, dy = int(round(self.ho_img.width * pct / 100.0)), int(round(self.ho_img.height * pct / 100.0))
        self._set_crop_spins(CropRect(dx, dy, dx, dy))
        self._apply_pending_crop(step_idx=1, label=f"Crop {pct:g}%")

    def _crop_aspect(self, rw: float, rh: float, step_idx: int) -> None:
        if self.ho_img is None:
            return
        self._set_crop_spins(crop_by_aspect(self.ho_img.width, self.ho_img.height, rw, rh))
        self._apply_pending_crop(step_idx=step_idx, label=f"Aspect {int(rw)}:{int(rh)}")

    def _apply_pending_crop(self, step_idx: int, label: Optional[str] = None) -> None:
        if self.ho_img is None:
            return
        ang = self.pending_angle
        r = CropRect(self.pending_crop.left, self.pending_crop.top, self.pending_crop.right, self.pending_crop.bottom)
        if r.is_empty and abs(ang) < 0.05:
            self.log("No crop or rotation selected.")
            return

        def _xform(im):
            if abs(ang) >= 0.05:
                im = rotate_free(im, ang)
            if not r.is_empty:
                im = apply_crop(im, r)
            return im

        ho2 = _xform(self.ho_img)
        so2 = _xform(self.so_img) if self.so_img is not None else None
        if self.linear_stars is not None:
            self.linear_stars = _xform(self.linear_stars)
            self.linear_stars_display = resize_proxy(self.linear_stars, DISPLAY_SIDE)
            self.linear_stars_small = resize_proxy(self.linear_stars_display, LIVE_PROXY_SIDE)
            self._stars_ver += 1
        if self.lines_full is not None:
            S, H, O = self.lines_full
            tmp = _xform(AstroImage(data=np.stack([S, H, O], axis=0), header=self.ho_img.header))
            self.lines_full = (tmp.data[0], tmp.data[1], tmp.data[2])
            self._lines_ver += 1; self._build_small_lines()

        self._clear_pending_crop()
        if label is None:
            ang_txt = f"Rot {ang:+.1f}°" if abs(ang) >= 0.05 else ""
            cr_txt = f"Crop ({ho2.width}×{ho2.height})" if not r.is_empty else ""
            label = " + ".join(x for x in (ang_txt, cr_txt) if x)
        self._set_workspace_images(ho2, so2, label, step_idx, force_fit=True)

    def _apply_geom(self, label: str, fn: Callable) -> None:
        if self.ho_img is None:
            return
        ho2, so2 = fn(self.ho_img), (fn(self.so_img) if self.so_img is not None else None)
        if self.linear_stars is not None:
            self.linear_stars = fn(self.linear_stars)
            self.linear_stars_display = resize_proxy(self.linear_stars, DISPLAY_SIDE)
            self.linear_stars_small = resize_proxy(self.linear_stars_display, LIVE_PROXY_SIDE)
            self._stars_ver += 1
        self.lines_full = self.lines_display = self.lines_small = None
        self._set_workspace_images(ho2, so2, label, 1, force_fit=True)

    # --- Schritt 3: AutoGradientRemoval, lineare Neutralisierung, Stern-WB & GraXpert ---
    def _run_agr(self) -> None:
        if self.ho_img is None:
            return
        p, ho, so = copy.deepcopy(self.agr_params), self.ho_img, self.so_img

        def work(log, prog, cancelled):
            log("Running AutoGradientRemoval…")
            ho_c, ho_bg = run_auto_gradient(ho, p, log)
            so_c = run_auto_gradient(so, p, log)[0] if so is not None else None
            return ho_c, so_c, ho_bg

        def done(res):
            ho_c, so_c, bg = res
            self.bg_model_display = resize_proxy(bg, DISPLAY_SIDE)
            self.btn_show_bg.setEnabled(True)
            self._set_workspace_images(ho_c, so_c, f"AutoGradientRemoval (Scale {p.scale:.1f})", 2)

        self._run_async(work, done)

    def _run_srgc(self) -> None:
        if self.ho_img is None:
            return
        p, ho, so = copy.deepcopy(self.srgc_params), self.ho_img, self.so_img

        def work(log, prog, cancelled):
            ho_c, ho_bg, summary = run_srgc(
                ho, p, log=log, progress=lambda x: prog(x * (0.5 if so else 1.0)), is_cancelled=cancelled
            )
            so_c = None
            if so is not None:
                so_c, _, _ = run_srgc(
                    so, p, log=log, progress=lambda x: prog(0.5 + 0.5 * x), is_cancelled=cancelled
                )
            return ho_c, so_c, ho_bg, summary

        def done(res):
            ho_c, so_c, bg, summary = res
            self.bg_model_display = resize_proxy(bg, DISPLAY_SIDE)
            self.btn_show_bg.setEnabled(True)
            self.lbl_srgc_info.setText(summary)
            short_s = p.survey.split("—")[0].strip()
            self._set_workspace_images(ho_c, so_c, f"SRGC ({short_s}, {p.strength:.0f}%)", 2)

        self._run_async(work, done)

    def _run_astap_platesolve(self) -> None:
        if self.ho_img is None or self.work_dir is None:
            return
        exe, wd, ho, so = self.astap_path, self.work_dir, self.ho_img, self.so_img
        user_fov = float(self.sp_astap_fov.value())

        # FOV automatisch aus Header schätzen (FOCALLEN + XPIXSZ), falls Nutzer 0 (=Auto) gelassen hat
        fov = user_fov
        if fov <= 0.0 and ho.header is not None:
            try:
                fl = float(ho.header.get("FOCALLEN", 0) or 0)
                px = float(ho.header.get("XPIXSZ", ho.header.get("PIXSIZE1", 0)) or 0)
                if fl > 10.0 and px > 0.1:
                    import math
                    fov = math.degrees(2.0 * math.atan((ho.height * px / 1000.0) / (2.0 * fl)))
            except Exception:
                fov = 0.0

        has_hint = ho.header is not None and any(k in ho.header for k in ("RA", "OBJCTRA", "CRVAL1"))
        radius = 30.0 if has_hint else 180.0

        def work(log, prog, cancelled):
            wd.mkdir(parents=True, exist_ok=True)
            tmp_p = wd / "tmp_astap_solve.fits"
            write_fits(ho, tmp_p)
            new_hdr = run_astap_solve(exe, tmp_p, fov_deg=fov, search_radius=radius, log=log, is_cancelled=cancelled)
            ho_out = AstroImage(data=ho.data, header=new_hdr)
            so_out = AstroImage(data=so.data, header=new_hdr.copy()) if so is not None else None
            return ho_out, so_out

        def done(res):
            ho_out, so_out = res
            self._set_workspace_images(ho_out, so_out, "Plate-Solve (ASTAP)", 2)
            ok, info = inspect_wcs(ho_out)
            if ok:
                self.log(f"✔ ASTAP WCS gespeichert: {info}")

        self._run_async(work, done)

    def _run_linear_bg_neutralize(self) -> None:
        if self.ho_img is None:
            return
        ho, so = self.ho_img, self.so_img

        def work(log, prog, cancelled):
            log("Neutralizing linear background (2–18% sky luminance)…")
            ho_c = linear_background_neutralize(ho)
            so_c = linear_background_neutralize(so) if so is not None else None
            return ho_c, so_c

        self._run_async(work, lambda res: self._set_workspace_images(res[0], res[1], "Linear Background Neutralize", 2))

    def _run_linear_star_wb(self) -> None:
        if self.ho_img is None:
            return
        ho, so = self.ho_img, self.so_img

        def work(log, prog, cancelled):
            log("Calibrating white balance on unsaturated field stars (Broadband / RGB)…")
            ho_c = linear_star_white_balance(ho)
            so_c = linear_star_white_balance(so) if so is not None else None
            return ho_c, so_c

        self._run_async(work, lambda res: self._set_workspace_images(res[0], res[1], "Star White Balance (Linear)", 2))

    def _toggle_bg_model(self, show: bool) -> None:
        self._show_bg_model = show
        self.btn_show_bg.setText(t("Korrigiertes Bild anzeigen") if show else t("Hintergrundmodell anzeigen"))
        self.refresh_view()

    def _run_graxpert(self) -> None:
        if self.ho_img is None or self.work_dir is None:
            return
        sm, corr, exe, wd = self.sl_grax_sm.value(), self.cb_grax_corr.currentText(), self.graxpert_path, self.work_dir
        ho, so = self.ho_img, self.so_img

        def work(log, prog, cancelled):
            wd.mkdir(parents=True, exist_ok=True)
            in_ho = wd / "tmp_grax_ho.fits"; write_fits(ho, in_ho)
            out_ho, bg_p = run_graxpert(exe, in_ho, wd / "tmp_grax_ho_out", sm, corr, log, cancelled)
            ho_c = read_fits(out_ho)
            bg_img = read_fits(bg_p) if bg_p and bg_p.exists() else None
            so_c = None
            if so is not None:
                in_so = wd / "tmp_grax_so.fits"; write_fits(so, in_so)
                out_so, _ = run_graxpert(exe, in_so, wd / "tmp_grax_so_out", sm, corr, log, cancelled)
                so_c = read_fits(out_so)
            return ho_c, so_c, bg_img

        def done(res):
            ho_c, so_c, bg = res
            if bg is not None:
                self.bg_model_display = resize_proxy(bg, DISPLAY_SIDE); self.btn_show_bg.setEnabled(True)
            self._set_workspace_images(ho_c, so_c, f"GraXpert ({corr})", 2)

        self._run_async(work, done)

    # --- Schritte 4, 5, 6, 10: RC-Astro ---
    def _run_bxt(self, st: float, ha: float, ns: float, auto_psf: bool, psf: float, label: str, step_idx: int, extra: str = "") -> None:
        if self.ho_img is not None and self.work_dir is not None:
            self._run_rc_step("bxt", build_bxt_args(self.rc_astro_path, st, ha, ns, auto_psf, psf, extra), label, step_idx)

    def _run_nxt(self, dn: float, dt: float, label: str, step_idx: int, extra: str = "") -> None:
        if self.ho_img is not None and self.work_dir is not None:
            self._run_rc_step("nxt", build_nxt_args(self.rc_astro_path, dn, dt, extra), label, step_idx)

    def _run_rc_step(self, product: str, args: List[str], label: str, step_idx: int) -> None:
        exe, wd, ho, so = self.rc_astro_path, self.work_dir, self.ho_img, self.so_img
        assert wd is not None and ho is not None

        def work(log, prog, cancelled):
            wd.mkdir(parents=True, exist_ok=True)
            in_ho, out_ho = wd / f"tmp_{product}_in_ho.fits", wd / f"tmp_{product}_out_ho.fits"
            write_fits(ho, in_ho)
            run_rc_astro(exe, product, in_ho, out_ho, args, lambda p: prog(p * (0.5 if so else 1.0)), log, cancelled)
            ho_out = read_fits(out_ho)
            so_out = None
            if so is not None:
                in_so, out_so = wd / f"tmp_{product}_in_so.fits", wd / f"tmp_{product}_out_so.fits"
                write_fits(so, in_so)
                run_rc_astro(exe, product, in_so, out_so, args, lambda p: prog(0.5 + 0.5 * p), log, cancelled)
                so_out = read_fits(out_so)
            return ho_out, so_out

        def done(res):
            if step_idx == 7 and self.chk_nbn_live.isChecked():
                self.chk_nbn_live.setChecked(False)
            self._set_workspace_images(res[0], res[1], label, step_idx)
            if step_idx == 7:
                self._cv_refresh_histograms()

        self._run_async(work, done)

    def _run_final_bxt(self, st: float, ha: float, ns: float) -> None:
        if self.ho_img is None or self.work_dir is None:
            return
        exe, wd = self.rc_astro_path, self.work_dir
        ho, stars, bal, sp = self.ho_img, self.linear_stars, self.stars_balance, copy.deepcopy(self.sc_params)
        args = build_bxt_args(exe, st, ha, ns, True, 2.0)

        def work(log, prog, cancelled):
            wd.mkdir(parents=True, exist_ok=True)
            if stars is not None and stars.width == ho.width and stars.height == ho.height:
                log("Combining nebula + stars for final BlurX pass…")
                src, _ = render_star_composer(ho, stars, bal, sp)
            else:
                src = ho
            in_p, out_p = wd / "tmp_final_bxt_in.fits", wd / "tmp_final_bxt_out.fits"
            write_fits(src, in_p)
            run_rc_astro(exe, "bxt", in_p, out_p, args, prog, log, cancelled)
            return read_fits(out_p)

        def done(res):
            self.linear_stars = self.linear_stars_display = self.linear_stars_small = None
            self._stars_ver += 1
            self._set_workspace_images(res, None, f"Final BlurX ({st:.2f}/{ns:.2f})", 9)

        self._run_async(work, done)

    def _run_sxt_linear(self) -> None:
        if self.ho_img is None or self.work_dir is None:
            return
        if self.is_stretched and QMessageBox.question(
            self, t("Bild ist schon gestreckt"),
            t("StarX sollte idealerweise linear vor Schritt 7 laufen. Trotzdem ausführen?")
        ) != QMessageBox.Yes:
            return
        exe, wd, ho, so = self.rc_astro_path, self.work_dir, self.ho_img, self.so_img
        extra = self.ed_sxt_extra.text().split() if self.ed_sxt_extra.text().strip() else []

        def work(log, prog, cancelled):
            wd.mkdir(parents=True, exist_ok=True)
            in_ho, out_ho = wd / "tmp_sxt_in_ho.fits", wd / "tmp_sxt_out_ho.fits"
            write_fits(ho, in_ho)
            run_rc_astro(exe, "sxt", in_ho, out_ho, extra, lambda p: prog(p * (0.5 if so else 1.0)), log, cancelled)
            ho_sl = read_fits(out_ho)
            ho_stars = np.clip(ho.data - ho_sl.data, 0.0, 1.0).astype(np.float32)

            so_sl = None
            if so is not None:
                in_so, out_so = wd / "tmp_sxt_in_so.fits", wd / "tmp_sxt_out_so.fits"
                write_fits(so, in_so)
                run_rc_astro(exe, "sxt", in_so, out_so, extra, lambda p: prog(0.5 + 0.5 * p), log, cancelled)
                so_sl = read_fits(out_so)
                so_stars = np.clip(so.data - so_sl.data, 0.0, 1.0).astype(np.float32)
                O_s = (so_stars[2] * 0.3 + so_stars[1] * 0.7) * 0.8 + (ho_stars[2] * 0.3 + ho_stars[1] * 0.7) * 0.2
                stars_img = AstroImage(data=np.stack([so_stars[0], ho_stars[0], O_s], axis=0).astype(np.float32), header=ho.header)
            else:
                stars_img = AstroImage(data=ho_stars, header=ho.header)
            return ho_sl, so_sl, stars_img

        def done(res):
            ho_sl, so_sl, stars_img = res
            self.linear_stars = stars_img
            self.linear_stars_display = resize_proxy(stars_img, DISPLAY_SIDE)
            self.linear_stars_small = resize_proxy(self.linear_stars_display, LIVE_PROXY_SIDE)
            self.stars_balance = field_white_balance(stars_img)
            self._stars_ver += 1
            self.lbl_stars_status.setText(t("✔ Lineare Sterne bereit für Schritt 9.") + f" ({stars_img.width}×{stars_img.height} px)")
            self._set_workspace_images(ho_sl, so_sl, "StarXTerminator (linear)", 5)

        self._run_async(work, done)

    # --- Kostenlose Open-Source-Alternativen: Cosmic Clarity AI4, GraXpert Denoise & StarNet++ v2 ---
    def _download_cc_models(self) -> None:
        target = Path(self.cc_models_dir)
        if QMessageBox.question(
            self, t("Cosmic Clarity AI4 Modelle herunterladen"),
            t("Möchtest du das Cosmic-Clarity-AI4-Archiv (~2.4 GB von HuggingFace) herunterladen und die Sharpen-/Denoise-Modelle hier installieren?\n\n{path}\n\n"
              "(Tipp: Falls du Cosmic Clarity bereits in Siril nutzt, kannst du den Ordner einfach direkt in ⚙ Einstellungen auswählen!)", path=str(target))
        ) != QMessageBox.Yes:
            return

        def work(log, prog, cancelled):
            return download_cc_models(target, log=log, progress=prog, is_cancelled=cancelled)

        def done(count):
            self._refresh_cc_status()
            self.log(f"✔ Cosmic Clarity AI4: {count} ONNX models installed in {target}")
            QMessageBox.information(self, "Cosmic Clarity AI4", t("{n} ONNX-Modelle erfolgreich installiert!", n=count))

        self._run_async(work, done)

    def _run_cc_sharpen(self) -> None:
        if self.ho_img is None:
            return
        p = CCSharpenParams(
            mode=self.cb_ccs_mode.currentText(),
            stellar_amount=self.sl_ccs_st.value(),
            nonstellar_amount=self.sl_ccs_ns.value(),
            auto_psf=self.chk_ccs_auto.isChecked(),
            nonstellar_psf=self.sl_ccs_psf.value(),
            separate_channels=self.chk_ccs_sep.isChecked(),
            temp_stretch=self.chk_ccs_str.isChecked(),
            use_gpu=self.cc_use_gpu,
        )
        mdir, ho, so = Path(self.cc_models_dir), self.ho_img, self.so_img

        def work(log, prog, cancelled):
            ho_out = cc_sharpen(ho, p, mdir, progress=lambda x: prog(x * (0.5 if so else 1.0)), log=log, is_cancelled=cancelled)
            so_out = cc_sharpen(so, p, mdir, progress=lambda x: prog(0.5 + 0.5 * x), log=log, is_cancelled=cancelled) if so is not None else None
            return ho_out, so_out

        self._run_async(work, lambda res: self._set_workspace_images(res[0], res[1], f"Cosmic Clarity Sharpen ({p.mode})", 3))

    def _run_cc_denoise(self) -> None:
        if self.ho_img is None:
            return
        var_map = {0: "full", 1: "lite", 2: "walking"}
        p = CCDenoiseParams(
            mode=self.cb_ccd_mode.currentText(),
            strength=self.sl_ccd_luma.value(),
            color_strength=self.sl_ccd_col.value(),
            variant=var_map.get(self.cb_ccd_var.currentIndex(), "full"),
            temp_stretch=self.chk_ccd_str.isChecked(),
            use_gpu=self.cc_use_gpu,
        )
        mdir, ho, so = Path(self.cc_models_dir), self.ho_img, self.so_img

        def work(log, prog, cancelled):
            ho_out = cc_denoise(ho, p, mdir, progress=lambda x: prog(x * (0.5 if so else 1.0)), log=log, is_cancelled=cancelled)
            so_out = cc_denoise(so, p, mdir, progress=lambda x: prog(0.5 + 0.5 * x), log=log, is_cancelled=cancelled) if so is not None else None
            return ho_out, so_out

        self._run_async(work, lambda res: self._set_workspace_images(res[0], res[1], f"Cosmic Clarity Denoise ({p.variant})", 4))

    def _run_graxpert_denoise(self, strength: float) -> None:
        if self.ho_img is None or self.work_dir is None:
            return
        exe, wd, ho, so = self.graxpert_path, self.work_dir, self.ho_img, self.so_img

        def work(log, prog, cancelled):
            wd.mkdir(parents=True, exist_ok=True)
            in_ho = wd / "tmp_grax_dn_ho.fits"; write_fits(ho, in_ho)
            out_ho = run_graxpert_denoise(exe, in_ho, wd / "tmp_grax_dn_ho_out", strength, log, cancelled)
            ho_c = read_fits(out_ho)
            so_c = None
            if so is not None:
                in_so = wd / "tmp_grax_dn_so.fits"; write_fits(so, in_so)
                out_so = run_graxpert_denoise(exe, in_so, wd / "tmp_grax_dn_so_out", strength, log, cancelled)
                so_c = read_fits(out_so)
            return ho_c, so_c

        self._run_async(work, lambda res: self._set_workspace_images(res[0], res[1], f"GraXpert Denoise ({strength:.2f})", 4))

    def _run_starnet_linear(self) -> None:
        if self.ho_img is None or self.work_dir is None:
            return
        if self.is_stretched and QMessageBox.question(
            self, t("Bild ist schon gestreckt"),
            t("StarX sollte idealerweise linear vor Schritt 7 laufen. Trotzdem ausführen?")
        ) != QMessageBox.Yes:
            return
        exe, wd, ho, so = self.starnet_path, self.work_dir, self.ho_img, self.so_img
        stride = 256 if self.cb_sn_stride.currentIndex() == 0 else 128

        def _starnet_one(img, tag: str, log, cancelled):
            is_mono = img.channels == 1
            hwc = _to_hwc3(img)
            need_st = float(np.median(hwc - float(hwc.min()))) < 0.125
            if need_st:
                log(f"StarNet++ ({tag}): linear MTF pre-stretch…")
                st_hwc, omin, omeds = mtf_pre_stretch(hwc, 0.25)
            else:
                st_hwc, omin, omeds = hwc, 0.0, []
            in_tif = wd / f"tmp_sn_in_{tag}.tif"
            out_tif = wd / f"tmp_sn_out_{tag}.tif"
            write_tiff16(AstroImage(data=np.ascontiguousarray(st_hwc.transpose(2, 0, 1)), header=img.header), in_tif)
            run_starnet(exe, in_tif, out_tif, stride, log, cancelled)
            sl_img = read_any_image(out_tif)
            sl_hwc = _to_hwc3(sl_img)
            if need_st:
                log(f"StarNet++ ({tag}): inverse MTF unstretch → linear…")
                sl_hwc = mtf_unstretch(sl_hwc, omeds, omin, 0.25)
            sl_chw = sl_hwc[..., 0][None, :, :] if is_mono else sl_hwc.transpose(2, 0, 1)
            return AstroImage(data=np.ascontiguousarray(np.clip(sl_chw, 0.0, 1.0), dtype=np.float32), header=img.header)

        def work(log, prog, cancelled):
            wd.mkdir(parents=True, exist_ok=True)
            ho_sl = _starnet_one(ho, "ho", log, cancelled)
            ho_stars = np.clip(ho.data - ho_sl.data, 0.0, 1.0).astype(np.float32)
            so_sl = None
            if so is not None:
                so_sl = _starnet_one(so, "so", log, cancelled)
                so_stars = np.clip(so.data - so_sl.data, 0.0, 1.0).astype(np.float32)
                O_s = (so_stars[2] * 0.3 + so_stars[1] * 0.7) * 0.8 + (ho_stars[2] * 0.3 + ho_stars[1] * 0.7) * 0.2
                stars_img = AstroImage(data=np.stack([so_stars[0], ho_stars[0], O_s], axis=0).astype(np.float32), header=ho.header)
            else:
                stars_img = AstroImage(data=ho_stars, header=ho.header)
            return ho_sl, so_sl, stars_img

        def done(res):
            ho_sl, so_sl, stars_img = res
            self.linear_stars = stars_img
            self.linear_stars_display = resize_proxy(stars_img, DISPLAY_SIDE)
            self.linear_stars_small = resize_proxy(self.linear_stars_display, LIVE_PROXY_SIDE)
            self.stars_balance = field_white_balance(stars_img)
            self._stars_ver += 1
            self.lbl_stars_status.setText(t("✔ Lineare Sterne bereit für Schritt 9.") + f" ({stars_img.width}×{stars_img.height} px)")
            self._set_workspace_images(ho_sl, so_sl, f"StarNet++ v2 (linear, stride {stride})", 5)

        self._run_async(work, done)

    def _run_polish_cc_denoise(self) -> None:
        if self.ho_img is None:
            return
        var_map = {0: "full", 1: "lite", 2: "walking"}
        p = CCDenoiseParams(
            mode="full",
            strength=self.sl_p_ccd_luma.value(),
            color_strength=self.sl_p_ccd_col.value(),
            variant=var_map.get(self.cb_p_ccd_var.currentIndex(), "full"),
            temp_stretch=False,
            use_gpu=self.cc_use_gpu,
        )
        mdir, img = Path(self.cc_models_dir), self.ho_img

        def done(res):
            if self.chk_nbn_live.isChecked():
                self.chk_nbn_live.setChecked(False)
            self._set_workspace_images(res, None, f"Polish Cosmic Clarity Denoise ({p.variant})", 7)
            self._cv_refresh_histograms()

        self._run_async(
            lambda log, prog, c: cc_denoise(img, p, mdir, progress=prog, log=log, is_cancelled=c),
            done,
        )

    def _run_polish_graxpert_denoise(self) -> None:
        if self.ho_img is None or self.work_dir is None:
            return
        exe, wd, img = self.graxpert_path, self.work_dir, self.ho_img
        strength = self.sl_p_grax_dn.value()

        def work(log, prog, cancelled):
            wd.mkdir(parents=True, exist_ok=True)
            in_p = wd / "tmp_p_grax_dn_in.fits"; write_fits(img, in_p)
            out_p = run_graxpert_denoise(exe, in_p, wd / "tmp_p_grax_dn_out", strength, log, cancelled)
            return read_fits(out_p)

        def done(res):
            if self.chk_nbn_live.isChecked():
                self.chk_nbn_live.setChecked(False)
            self._set_workspace_images(res, None, f"Polish GraXpert Denoise ({strength:.2f})", 7)
            self._cv_refresh_histograms()

        self._run_async(work, done)

    def _run_polish_cc_sharpen(self) -> None:
        if self.ho_img is None:
            return
        ns = self.sl_p_ccs_ns.value()
        p = CCSharpenParams(
            mode="Non-Stellar Only",
            stellar_amount=0.0,
            nonstellar_amount=ns,
            auto_psf=True,
            temp_stretch=False,
            use_gpu=self.cc_use_gpu,
        )
        mdir, img = Path(self.cc_models_dir), self.ho_img

        def done(res):
            if self.chk_nbn_live.isChecked():
                self.chk_nbn_live.setChecked(False)
            self._set_workspace_images(res, None, f"Polish Cosmic Clarity Sharpen ({ns:.2f})", 7)
            self._cv_refresh_histograms()

        self._run_async(
            lambda log, prog, c: cc_sharpen(img, p, mdir, progress=prog, log=log, is_cancelled=c),
            done,
        )

    def _run_final_cc_sharpen(self, st: float, ns: float) -> None:
        if self.ho_img is None:
            return
        mdir = Path(self.cc_models_dir)
        ho, stars, bal, sp = self.ho_img, self.linear_stars, self.stars_balance, copy.deepcopy(self.sc_params)
        mode = "Both" if (st > 0.005 and ns > 0.005) else ("Stellar Only" if st > 0.005 else "Non-Stellar Only")
        p = CCSharpenParams(
            mode=mode,
            stellar_amount=st,
            nonstellar_amount=ns,
            auto_psf=True,
            temp_stretch=False,
            use_gpu=self.cc_use_gpu,
        )

        def work(log, prog, cancelled):
            if stars is not None and stars.width == ho.width and stars.height == ho.height:
                log("Combining nebula + stars for final Cosmic Clarity pass…")
                src, _ = render_star_composer(ho, stars, bal, sp)
            else:
                src = ho
            return cc_sharpen(src, p, mdir, progress=prog, log=log, is_cancelled=cancelled)

        def done(res):
            self.linear_stars = self.linear_stars_display = self.linear_stars_small = None
            self._stars_ver += 1
            self._set_workspace_images(res, None, f"Final Cosmic Clarity ({st:.2f}/{ns:.2f})", 9)

        self._run_async(work, done)

    # --- Schritt 7: Kern zähmen (HDR), 6er Stretch-Galerie, VeraLux HMS & Statistical Stretch ---
    def _update_hdr_info(self) -> None:
        if self.ho_small is None:
            self.lbl_hdr_info.setText(t("Für helle Kerne (Orionnebel, Galaxien): holt Lichter vor dem Stretch herunter."))
            return
        r_orig, r_target, has_core = analyze_core_hdr(self._active_small(), self.hdr_params)
        if not has_core:
            self.lbl_hdr_info.setText(t("Kein stark überstrahlter Kern erkannt (Kontrast moderat)."))
        else:
            self.lbl_hdr_info.setText(t(
                "Kern-Dynamik: <b>{r_orig:.1f}×</b> → komprimiert auf <b>{r_target:.1f}×</b>",
                r_orig=r_orig, r_target=r_target,
            ))

    def _set_hdr(self, name: str, val) -> None:
        setattr(self.hdr_params, name, val)
        self._update_hdr_info()
        if self.current_step == 6:
            if not self.chk_hdr_live.isChecked() and not self.is_stretched:
                self.chk_hdr_live.blockSignals(True)
                self.chk_hdr_live.setChecked(True)
                self.chk_hdr_live.blockSignals(False)
            self._live_timer.start()

    def _on_hdr_toggled(self) -> None:
        if self.current_step == 6:
            self._live_timer.start()

    def _apply_hdr_core(self) -> None:
        if self.ho_img is None:
            return
        if self.is_stretched:
            if QMessageBox.question(
                self, t("Bild ist schon gestreckt"),
                t("Kern zähmen (HDR) wirkt am besten vor dem Stretch auf linearen Daten. Trotzdem anwenden?")
            ) != QMessageBox.Yes:
                return
        p, ho, so = copy.deepcopy(self.hdr_params), self.ho_img, self.so_img

        def work(log, prog, cancelled):
            log(f"Core HDR ({p.strength:.0f}%, core area {p.core_pct:.1f}%)…")
            ho_c = tame_core_hdr(ho, p)
            so_c = tame_core_hdr(so, p) if so is not None else None
            return ho_c, so_c

        def done(res):
            self.chk_hdr_live.blockSignals(True)
            self.chk_hdr_live.setChecked(False)
            self.chk_hdr_live.blockSignals(False)
            self.lines_full = self.lines_display = self.lines_small = None
            self._set_workspace_images(res[0], res[1], f"Core HDR ({p.strength:.0f}%)", 6)
            if not self.is_stretched:
                self.completed_steps.discard(6)
                self._update_pills()

        self._run_async(work, done)

    def _open_stretch_gallery(self) -> None:
        if self.ho_small is None:
            return
        if self.is_stretched:
            if QMessageBox.question(
                self, t("Bild ist schon gestreckt"),
                t("Das Bild wurde bereits gestreckt. Nochmal den 6er Stretch-Vergleich öffnen?")
            ) != QMessageBox.Yes:
                return
        self._gallery_uses_hdr = False
        if self.chk_hdr_live.isChecked() and self.hdr_params.strength > 0.5:
            ans = QMessageBox.question(
                self, t("Kern-Zähmung mit einbeziehen?"),
                t("Die Live-Vorschau für „Kern zähmen (HDR)“ ist aktiv, aber noch nicht einzeln angewendet.\n\n"
                  "Soll die Kern-Zähmung im 6er Stretch-Vergleich und beim anschließenden Anwenden direkt mit eingerechnet werden?")
            )
            self._gallery_uses_hdr = (ans == QMessageBox.Yes)
        src = tame_core_hdr(self.ho_small, self.hdr_params) if self._gallery_uses_hdr else self.ho_small
        self.right_stack.setCurrentIndex(1)
        self.stretch_gallery.set_source(src)

    def _close_stretch_gallery(self) -> None:
        self._gallery_uses_hdr = False
        if hasattr(self, "right_stack") and self.right_stack.currentIndex() != 0:
            self.right_stack.setCurrentIndex(0)

    def _finish_stretch(self, ho_s, so_s, label: str) -> None:
        self.is_stretched = True
        self.chk_hdr_live.blockSignals(True); self.chk_hdr_live.setChecked(False); self.chk_hdr_live.blockSignals(False)
        self.chk_hms_live.blockSignals(True); self.chk_hms_live.setChecked(False); self.chk_hms_live.blockSignals(False)
        self.chk_alt_live.blockSignals(True); self.chk_alt_live.setChecked(False); self.chk_alt_live.blockSignals(False)
        self.chk_sas_live.blockSignals(True); self.chk_sas_live.setChecked(False); self.chk_sas_live.blockSignals(False)
        self.cb_display.blockSignals(True); self.cb_display.setCurrentText("Linear / Original"); self.cb_display.blockSignals(False)
        self.lines_full = extract_sho_lines(ho_s, so_s); self._lines_ver += 1; self._build_small_lines()
        if so_s is not None:
            S, H, O = self.lines_full
            ho_s = AstroImage(data=np.stack([S, H, O], axis=0), header=ho_s.header)
            self.cb_nbn_pal.setCurrentText("SHO (Hubble-Palette)")
        else:
            self.cb_nbn_pal.setCurrentText("HOO (Ha / OIII)")
        self._set_workspace_images(ho_s, None, label, 6)

    def _apply_gallery_stretch(self, preset_id: str, linked: bool) -> None:
        use_hdr = self._gallery_uses_hdr
        hdr_p = copy.deepcopy(self.hdr_params)
        self._close_stretch_gallery()
        if self.ho_img is None:
            return
        is_alt = preset_id.startswith("alt_")
        all_presets = ALT_STRETCH_PRESETS if is_alt else STRETCH_PRESETS
        title = t(next((lbl for pid, lbl, _, _ in all_presets if pid == preset_id), preset_id))
        ho, so, prof = self.ho_img, self.so_img, self.hms_params.profile
        eff_linked = False if preset_id == "alt_deep_unlinked" else (True if preset_id == "alt_deep_linked" else linked)

        def work(log, prog, cancelled):
            ho_in, so_in = ho, so
            if use_hdr and hdr_p.strength > 0.5:
                log(f"Applying Core HDR ({hdr_p.strength:.0f}%) before stretch…")
                ho_in = tame_core_hdr(ho_in, hdr_p)
                so_in = tame_core_hdr(so_in, hdr_p) if so_in is not None else None
            log(f"Applying stretch '{title}' ({'linked' if eff_linked else 'unlinked'}) at full resolution…")
            if is_alt:
                ho_s = apply_alt_preset(ho_in, preset_id, linked=eff_linked)
                so_s = apply_alt_preset(so_in, preset_id, linked=eff_linked) if so_in is not None else None
            else:
                ho_s = apply_stretch_preset(ho_in, preset_id, linked=eff_linked, profile=prof)
                so_s = apply_stretch_preset(so_in, preset_id, linked=eff_linked, profile=prof) if so_in is not None else None
            return ho_s, so_s

        lbl = f"HDR + Stretch: {title}" if use_hdr else f"Stretch: {title}"
        self._run_async(work, lambda res: self._finish_stretch(res[0], res[1], lbl))

    def _set_hms(self, name: str, val) -> None:
        setattr(self.hms_params, name, val)
        if self.current_step == 6 and self.stretch_tabs.currentIndex() == 0 and self.chk_hms_live.isChecked():
            self._live_timer.start()

    def _set_alt(self, name: str, val) -> None:
        setattr(self.alt_params, name, val)
        if self.current_step == 6 and self.stretch_tabs.currentIndex() == 1 and self.chk_alt_live.isChecked():
            self._live_timer.start()

    def _on_alt_mode(self, idx: int) -> None:
        is_arc = (idx == 1)
        self.alt_params.engine = "arcsinh" if is_arc else "ghs"
        self.alt_arc_box.setVisible(is_arc); self.alt_ghs_box.setVisible(not is_arc)
        if self.chk_alt_live.isChecked():
            self._live_timer.start()

    def _alt_auto_sp(self) -> None:
        if self.ho_small is None:
            return
        src = tame_core_hdr(self.ho_small, self.hdr_params) if (self.chk_hdr_live.isChecked() and self.hdr_params.strength > 0.5) else self.ho_small
        sp = estimate_ghs_sp(src)
        self.alt_params.ghs_sp = sp
        self.sl_alt_sp.setValue(sp, emit=False)
        if not self.chk_alt_live.isChecked() and not self.is_stretched:
            self.chk_alt_live.setChecked(True)
        self.log(f"GHS Auto Symmetry Point: SP = {sp:.3f}")
        self._live_timer.start()

    def _on_hms_mode(self, idx: int) -> None:
        is_rtu = idx == 0
        self.hms_params.mode = "ready_to_use" if is_rtu else "scientific"
        self.hms_rtu_box.setVisible(is_rtu); self.hms_sci_box.setVisible(not is_rtu)
        if self.chk_hms_live.isChecked():
            self._live_timer.start()

    def _on_hms_strat(self, val: int) -> None:
        self.hms_params.color_strategy = val
        grip, shadow, _ = self.hms_params.effective_color_params()
        if val < 0:
            txt = t("Rauschen dämpfen (Shadow {val:.1f})", val=shadow)
        elif val > 0:
            txt = t("Lichter schonen (Grip {val:.2f})", val=grip)
        else:
            txt = t("Ausgewogen (0)")
        self.lbl_hms_st.setText(t("Farbstrategie: {txt}", txt=txt))
        if self.chk_hms_live.isChecked():
            self._live_timer.start()

    def _hms_auto_calc(self) -> None:
        if self.ho_small is None:
            return
        src = tame_core_hdr(self.ho_small, self.hdr_params) if (self.chk_hdr_live.isChecked() and self.hdr_params.strength > 0.5) else self.ho_small
        log_d = hms_auto_solve(src, self.hms_params)
        self.hms_params.log_d = log_d
        self.sl_hms_d.setValue(log_d, emit=False)
        if not self.chk_hms_live.isChecked() and not self.is_stretched:
            self.chk_hms_live.setChecked(True)
        self.log(f"VeraLux HMS Auto-Solver: Log D = {log_d:.2f}")
        self._live_timer.start()

    def _ask_hdr_before_stretch(self) -> Tuple[bool, bool]:
        """Fragt nach, falls aktive HDR-Vorschau noch nicht angewendet wurde. Rückgabe: (ok_weiter, use_hdr)."""
        if self.chk_hdr_live.isChecked() and self.hdr_params.strength > 0.5:
            ans = QMessageBox.question(
                self, t("Aktive Kern-Zähmung mit anwenden?"),
                t("Die Live-Vorschau für „Kern zähmen (HDR)“ ist noch aktiv.\n\n"
                  "Soll die Kern-Zähmung vor dem Stretch in voller Auflösung mit angewendet werden?"),
                QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel,
                QMessageBox.Yes,
            )
            if ans == QMessageBox.Cancel:
                return False, False
            return True, (ans == QMessageBox.Yes)
        return True, False

    def _apply_hms_full(self) -> None:
        if self.ho_img is None:
            return
        ok, use_hdr = self._ask_hdr_before_stretch()
        if not ok:
            return
        hdr_p = copy.deepcopy(self.hdr_params)
        self._close_stretch_gallery()
        self.hms_params.log_d = self.sl_hms_d.value()
        p, ho, so = copy.deepcopy(self.hms_params), self.ho_img, self.so_img

        def work(log, prog, cancelled):
            ho_in, so_in = ho, so
            if use_hdr:
                log(f"Applying Core HDR ({hdr_p.strength:.0f}%) before HMS stretch…")
                ho_in = tame_core_hdr(ho_in, hdr_p)
                so_in = tame_core_hdr(so_in, hdr_p) if so_in is not None else None
            log(f"Applying VeraLux HMS (Log D={p.log_d:.2f}, b={p.protect_b:.2f}) at full resolution…")
            ho_s = hms_stretch(ho_in, p)
            so_s = None
            if so_in is not None:
                p_so = copy.deepcopy(p); p_so.log_d = hms_auto_solve(so_in, p_so)
                log(f"VeraLux HMS (SO Stack): Log D = {p_so.log_d:.2f}")
                so_s = hms_stretch(so_in, p_so)
            return ho_s, so_s

        lbl = f"HDR + VeraLux HMS (Log D {p.log_d:.2f})" if use_hdr else f"VeraLux HMS (Log D {p.log_d:.2f})"
        self._run_async(work, lambda res: self._finish_stretch(res[0], res[1], lbl))

    def _apply_alt_full(self) -> None:
        if self.ho_img is None:
            return
        ok, use_hdr = self._ask_hdr_before_stretch()
        if not ok:
            return
        hdr_p = copy.deepcopy(self.hdr_params)
        self._close_stretch_gallery()
        p, ho, so = copy.deepcopy(self.alt_params), self.ho_img, self.so_img

        def work(log, prog, cancelled):
            ho_in, so_in = ho, so
            if use_hdr:
                log(f"Applying Core HDR ({hdr_p.strength:.0f}%) before {p.engine.upper()} stretch…")
                ho_in = tame_core_hdr(ho_in, hdr_p)
                so_in = tame_core_hdr(so_in, hdr_p) if so_in is not None else None
            log(f"Applying {p.engine.upper()} stretch at full resolution…")
            ho_s = alt_stretch(ho_in, p)
            so_s = alt_stretch(so_in, p) if so_in is not None else None
            return ho_s, so_s

        desc = f"Arcsinh ({p.arcsinh_factor:.0f})" if p.engine == "arcsinh" else f"GHS (D={p.ghs_d:.2f}, b={p.ghs_b:.2f})"
        lbl = f"HDR + {desc}" if use_hdr else desc
        self._run_async(work, lambda res: self._finish_stretch(res[0], res[1], lbl))

    def _set_sas(self, name: str, val) -> None:
        setattr(self.sas_params, name, val)
        if self.current_step == 6 and self.stretch_tabs.currentIndex() == 2 and self.chk_sas_live.isChecked():
            self._live_timer.start()

    def _apply_sas_full(self) -> None:
        if self.ho_img is None:
            return
        ok, use_hdr = self._ask_hdr_before_stretch()
        if not ok:
            return
        hdr_p = copy.deepcopy(self.hdr_params)
        self._close_stretch_gallery()
        p, ho, so = copy.deepcopy(self.sas_params), self.ho_img, self.so_img

        def work(log, prog, cancelled):
            ho_in, so_in = ho, so
            if use_hdr:
                log(f"Applying Core HDR ({hdr_p.strength:.0f}%) before Statistical Stretch…")
                ho_in = tame_core_hdr(ho_in, hdr_p)
                so_in = tame_core_hdr(so_in, hdr_p) if so_in is not None else None
            log(f"Applying Statistical Stretch (Median={p.target_median:.2f}, Luma={p.luma_blend:.2f}, HDR={p.hdr_amount:.2f})…")
            ho_s = stat_stretch(ho_in, p)
            so_s = stat_stretch(so_in, p) if so_in is not None else None
            return ho_s, so_s

        lbl = f"HDR + Statistical (M {p.target_median:.2f})" if use_hdr else f"Statistical Stretch (M {p.target_median:.2f})"
        self._run_async(work, lambda res: self._finish_stretch(res[0], res[1], lbl))

    # --- Schritt 8: Paletten, Feinschliff, Kurven & Revela ---
    def _prepare_lines(self) -> None:
        if self.ho_img is None:
            return
        self.lines_full = extract_sho_lines(self.ho_img, self.so_img); self._lines_ver += 1; self._build_small_lines()

    def _build_small_lines(self) -> None:
        if self.lines_full is None or self.ho_img is None:
            return
        S, H, O = self.lines_full
        stacked = AstroImage(data=np.stack([S, H, O], axis=0), header=self.ho_img.header)
        disp = resize_proxy(stacked, DISPLAY_SIDE)
        small = resize_proxy(disp, LIVE_PROXY_SIDE)
        self.lines_display = (disp.data[0], disp.data[1], disp.data[2])
        self.lines_small = (small.data[0], small.data[1], small.data[2])

    def _set_nbn(self, name: str, val) -> None:
        setattr(self.nbn_params, name, val)
        if not self.chk_nbn_live.isChecked():
            self.chk_nbn_live.setChecked(True)
        self._live_timer.start()

    def _quick_nbn(self, palette: str, scnr: float = 0.0, oiii: float = 1.4, sii: float = 1.0,
                   blend: float = 0.6, shadow: float = 0.30, hl: float = 1.15) -> None:
        self.nbn_params.palette = palette
        self.nbn_params.blend_mode = "Mode1 (Linear)"
        self.nbn_params.scnr = scnr
        self.nbn_params.oiii_boost = oiii
        self.nbn_params.sii_boost = sii
        self.nbn_params.blend_amount = blend
        self.nbn_params.shadow_point = shadow
        self.nbn_params.highlight_reduction = hl
        self._sync_nbn_ui()
        self.chk_nbn_live.setChecked(True)
        self._live_timer.start()

    def _apply_nbn_full(self) -> None:
        if self.ho_img is None:
            return
        if self.lines_full is None:
            self._prepare_lines()
        S, H, O = self.lines_full
        p, orig = copy.deepcopy(self.nbn_params), self.ho_img

        def done(res):
            self.chk_nbn_live.setChecked(False)
            self._set_workspace_images(res, None, f"Palette: {p.palette}", 7)
            self._cv_refresh_histograms()

        self._run_async(lambda log, prog, c: (log(f"Rendering palette '{p.palette}'…"), apply_nbn(S, H, O, orig, p))[1], done)

    def _set_rev(self, name: str, val) -> None:
        setattr(self.rev_params, name, val)
        if not self.chk_rev_live.isChecked():
            self.chk_rev_live.blockSignals(True)
            self.chk_rev_live.setChecked(True)
            self.chk_rev_live.blockSignals(False)
        if self.current_step == 7 and self.polish_tabs.currentIndex() == 3:
            self._live_timer.start()

    def _apply_rev_full(self) -> None:
        if self.ho_img is None:
            return
        if self.rev_params.texture <= 1e-4 and self.rev_params.structure <= 1e-4:
            self.log("Revela: Texture and Structure are both 0 – nothing to apply.")
            return
        img = self.ho_img
        p = copy.deepcopy(self.rev_params)

        def done(res):
            self.chk_rev_mask.blockSignals(True); self.chk_rev_mask.setChecked(False); self.chk_rev_mask.blockSignals(False)
            self.rev_params.texture = 0.0
            self.rev_params.structure = 0.0
            self._sync_rev_ui()
            self._set_workspace_images(res, None, f"VeraLux Revela (T {p.texture:.2f} / S {p.structure:.2f})", 7)
            self._cv_refresh_histograms()

        self._run_async(
            lambda log, prog, c: (log(f"Rendering VeraLux Revela (Texture {p.texture:.2f}, Structure {p.structure:.2f}, Shadow {p.shadow_authority:.0f})…"),
                                  revela_process(img, p, return_mask=False))[1],
            done,
        )

    def _apply_polish(self, label: str, fn: Callable) -> None:
        if self.ho_img is None:
            return
        img = self.ho_img
        strength = self.sl_pol_str.value()

        def done(res):
            if self.chk_nbn_live.isChecked():
                self.chk_nbn_live.setChecked(False)
            self._set_workspace_images(res, None, label, 7)
            self._cv_refresh_histograms()
            self.refresh_view()

        self._run_async(lambda log, prog, c: (log(f"Applying '{label}' (strength {strength:.2f})…"), fn(img, strength))[1], done)

    def _cv_refresh_histograms(self) -> None:
        if self.ho_small is None:
            return
        hwc = _to_hwc3(self.ho_small)

        def pdf(a):
            h, _ = np.histogram(a, bins=256, range=(0.0, 1.0))
            s = h.sum()
            return (h / s).astype(np.float32) if s > 0 else h.astype(np.float32)

        for i, c in enumerate(("R", "G", "B")):
            self.cv_channels[c]["hist"] = pdf(hwc[:, :, i])
        self.cv_channels["RGB/K"]["hist"] = pdf(np.mean(hwc, axis=2))
        lab = cv2.cvtColor(hwc, cv2.COLOR_RGB2Lab)
        self.cv_channels["L"]["hist"] = pdf(lab[:, :, 0] / 100.0)
        self.cv_channels["C"]["hist"] = pdf(np.clip(np.sqrt(lab[:, :, 1] ** 2 + lab[:, :, 2] ** 2) / 128.0, 0.0, 1.0))
        self.cv_channels["S"]["hist"] = pdf(cv2.cvtColor(hwc, cv2.COLOR_RGB2HSV)[:, :, 1])
        self._cv_change_channel(self.cv_chan, trigger_refresh=False)

    def _cv_change_channel(self, name: str, trigger_refresh: bool = True) -> None:
        self._cv_switching = True
        try:
            self.cv_chan = name; c = self.cv_channels[name]
            mode = "Saturation" if name == "S" else ("Chrominance" if name == "C" else "Standard")
            self.curve_editor.set_config(QColor(c["color"]), mode)
            self.curve_editor.load_points(c["points"]); self.curve_editor.set_histogram(c["hist"])
            re = c["lum_range_enabled"]
            self.chk_cv_rng.setChecked(re); self.chk_cv_msk.setChecked(c["lum_show_mask"]); self.chk_cv_msk.setEnabled(re)
            for sl, v in ((self.sl_cv_min, int(c["lum_min"] * 100)), (self.sl_cv_max, int(c["lum_max"] * 100)), (self.sl_cv_fe, int(c["feather_sigma"] * 100))):
                sl.setEnabled(re); sl.setValue(v)
            self.curve_editor.set_range(re, c["lum_min"], c["lum_max"])
        finally:
            self._cv_switching = False
        if trigger_refresh:
            self._live_timer.start()

    def _cv_on_curve_changed(self, b_pct: float, w_pct: float) -> None:
        self.lbl_cv_clip.setText(f"Blacks: {b_pct:.2f}% | Whites: {w_pct:.2f}%")
        if self._cv_switching:
            return
        pts = self.curve_editor.points
        is_lin = len(pts) == 2 and pts[0] == [0.0, 0.0] and pts[1] == [1.0, 1.0]
        self.cv_channels[self.cv_chan]["points"] = [list(p) for p in pts]
        self.cv_channels[self.cv_chan]["active"] = not is_lin
        self.cv_channels[self.cv_chan].pop("lut", None)
        for name, rb in self.cv_radios.items():
            rb.setText(f"{name} ●" if self.cv_channels[name]["active"] else name)
        self._live_timer.start()

    def _cv_on_range_toggle(self, on: bool) -> None:
        if self._cv_switching:
            return
        c = self.cv_channels[self.cv_chan]; c["lum_range_enabled"] = on
        for w in (self.sl_cv_min, self.sl_cv_max, self.sl_cv_fe, self.chk_cv_msk):
            w.setEnabled(on)
        if not on:
            self.chk_cv_msk.setChecked(False)
        self.curve_editor.set_range(on, c["lum_min"], c["lum_max"])
        self._live_timer.start()

    def _cv_on_show_mask(self, on: bool) -> None:
        if not self._cv_switching:
            self.cv_channels[self.cv_chan]["lum_show_mask"] = on
            self._live_timer.start()

    def _cv_on_range_sliders(self) -> None:
        if self._cv_switching:
            return
        mn, mx = self.sl_cv_min.value() / 100.0, self.sl_cv_max.value() / 100.0
        if mn >= mx:
            mx = min(1.0, mn + 0.05)
            self.sl_cv_max.blockSignals(True); self.sl_cv_max.setValue(int(mx * 100)); self.sl_cv_max.blockSignals(False)
        c = self.cv_channels[self.cv_chan]; c["lum_min"], c["lum_max"] = mn, mx
        self.curve_editor.set_range(c["lum_range_enabled"], mn, mx)
        self._live_timer.start()

    def _cv_on_feather(self, v: int) -> None:
        if not self._cv_switching:
            self.cv_channels[self.cv_chan]["feather_sigma"] = v / 100.0
            self._live_timer.start()

    def _cv_reset_all(self) -> None:
        self.cv_channels = self._empty_curves()
        for name, rb in self.cv_radios.items():
            rb.setText(name)
        self._cv_refresh_histograms(); self.refresh_view()

    def _cv_apply_full(self) -> None:
        if self.ho_img is None or not any(v["active"] for v in self.cv_channels.values()):
            return
        img, chs = self.ho_img, copy.deepcopy(self.cv_channels)
        self._run_async(lambda log, prog, c: (log("Rendering VeraLux Curves…"), CurvesCore.apply_astro(img, chs))[1],
                        lambda res: (self._cv_reset_all(), self._set_workspace_images(res, None, "VeraLux Curves", 7)))

    def _on_viewer_clicked(self, ix: int, iy: int) -> None:
        if self.current_step != 7 or self.polish_tabs.currentIndex() != 2 or self.ho_small is None:
            return
        if not (0 <= ix < self.ho_small.width and 0 <= iy < self.ho_small.height):
            return
        if self.ho_small.channels >= 3:
            p = [float(self.ho_small.data[c, iy, ix]) for c in range(3)]
        else:
            v = float(self.ho_small.data[0, iy, ix])
            p = [v, v, v]
        c = self.cv_chan
        if c == "RGB/K": val = sum(p) / 3.0
        elif c in ("R", "G", "B"): val = p[("R", "G", "B").index(c)]
        elif c == "L": val = 0.2126 * p[0] + 0.7152 * p[1] + 0.0722 * p[2]
        elif c == "S": val = (max(p) - min(p)) / max(p) if max(p) > 0 else 0.0
        else: val = max(p) - min(p)
        self.curve_editor.set_pipette(val)

    # --- Schritt 9 & 10: StarComposer & Export ---
    def _set_sc(self, name: str, val) -> None:
        setattr(self.sc_params, name, val)
        if self.current_step in (8, 9):
            self._live_timer.start()

    def _sc_load_ext_starless(self) -> None:
        p, _ = QFileDialog.getOpenFileName(self, t("Sternloses Bild wählen"), self.last_open_dir, "Images (*.fits *.fit *.fts *.tif *.tiff)")
        if p:
            img = read_any_image(Path(p))
            if self.work_dir is None:
                self._reset_project(Path(p).parent, Path(p).stem)
            self.is_stretched = True
            self._set_workspace_images(img, None, f"Starless: {Path(p).name}", 8, force_fit=True)

    def _sc_load_ext_stars(self) -> None:
        p, _ = QFileDialog.getOpenFileName(self, t("Lineare Sterne (FITS) wählen"), self.last_open_dir, "FITS (*.fits *.fit *.fts)")
        if p:
            self.linear_stars = read_fits(Path(p))
            self.linear_stars_display = resize_proxy(self.linear_stars, DISPLAY_SIDE)
            self.linear_stars_small = resize_proxy(self.linear_stars_display, LIVE_PROXY_SIDE)
            self.stars_balance = field_white_balance(self.linear_stars)
            self._stars_ver += 1
            self.log(f"Linear stars loaded: {Path(p).name}")
            self.refresh_view()

    def _export_image(self, what: str, ext: str) -> None:
        if self.ho_img is None:
            return
        if what == "stars" and self.linear_stars is None:
            QMessageBox.information(self, t("Hinweis"), t("Keine separaten linearen Sterne vorhanden (evtl. schon durch Final BlurX eingebacken)."))
            return
        suffix = {"final": "_final", "starless": "_starless", "stars": "_stars"}[what]
        filt_map = {"tif": "16-Bit TIFF (*.tif)", "fits": "32-Bit FITS (*.fits)", "png": "PNG (*.png)", "jpg": "JPEG (*.jpg)"}
        start_dir = Path(self.last_export_dir) if Path(self.last_export_dir).is_dir() else (self.output_dir or Path.home())
        default = str(start_dir / f"{self.output_name}{suffix}.{ext}")
        p, _ = QFileDialog.getSaveFileName(self, t("Bild speichern"), default, filt_map[ext])
        if not p:
            return
        self.last_export_dir = str(Path(p).parent)
        self.qsettings.setValue("last_export_dir", self.last_export_dir)
        ho, stars, bal, sp = self.ho_img, self.linear_stars, self.stars_balance, copy.deepcopy(self.sc_params)

        def work(log, prog, cancelled):
            log(f"Rendering full resolution for {Path(p).name}…")
            if what == "starless":
                img_out = ho
            elif stars is not None and stars.width == ho.width and stars.height == ho.height:
                fin, st_layer = render_star_composer(ho, stars, bal, sp)
                img_out = st_layer if what == "stars" else fin
            else:
                img_out = ho
            out_p = Path(p)
            if ext == "tif":
                write_tiff16(img_out, out_p)
            elif ext == "fits":
                write_fits(img_out, out_p, [f"SmartStretch {what}"])
            else:
                rgb = render_rgb8(img_out, display="None")
                h, w, _ = rgb.shape
                QImage(rgb.tobytes(), w, h, w * 3, QImage.Format_RGB888).save(str(out_p), quality=95)
            return out_p

        def done(out_p):
            self.completed_steps.add(9)
            self._update_pills()
            self._save_tool_settings()
            self.log(f"✔ Saved: {out_p}")

        self._run_async(work, done)

    # =========================================================================
    # DUAL-AUFLÖSUNGS-RENDERING (2400 px SCHARF für Ansicht, 1200 px beim Ziehen)
    # =========================================================================

    def _active_display(self):
        return self.so_display if (self.cb_stack_view.currentIndex() == 1 and self.so_display is not None) else self.ho_display

    def _active_small(self):
        return self.so_small if (self.cb_stack_view.currentIndex() == 1 and self.so_small is not None) else self.ho_small

    def _active_full_size(self) -> Optional[Tuple[int, int]]:
        img = self.so_img if (self.cb_stack_view.currentIndex() == 1 and self.so_img is not None) else self.ho_img
        return (img.width, img.height) if img is not None else None

    def refresh_view(self, force_fit: bool = False) -> None:
        if not self._ui_ready:
            return
        disp_img = self._active_display()
        small_img = self._active_small()
        if disp_img is None or small_img is None:
            self.viewer.set_rgb8(None)
            return

        keep = not force_fit
        full_sz = self._active_full_size()
        disp = self.cb_display.currentText()
        disp_arg = "None" if disp.startswith("Linear") else disp

        s_tab = self.stretch_tabs.currentIndex() if self.current_step == 6 else 0
        stretch_live = (
            self.chk_alt_live.isChecked() if s_tab == 1 else (self.chk_sas_live.isChecked() if s_tab == 2 else self.chk_hms_live.isChecked())
        ) if self.current_step == 6 else False

        # Leertaste = Vorher
        if self._space_before:
            is_live = (
                (self.current_step == 6 and (stretch_live or self.chk_hdr_live.isChecked()))
                or (self.current_step == 7 and (
                    (self.polish_tabs.currentIndex() == 0 and self.chk_nbn_live.isChecked())
                    or self.polish_tabs.currentIndex() == 2
                    or (self.polish_tabs.currentIndex() == 3 and self.chk_rev_live.isChecked())
                ))
                or (self.current_step in (8, 9) and self.linear_stars_display is not None)
            )
            if is_live:
                if self.current_step == 6 and stretch_live and not self.is_stretched:
                    d_prev = "Auto (linked)"
                elif self.current_step == 6 and self.chk_hdr_live.isChecked():
                    d_prev = disp_arg
                else:
                    d_prev = "None"
                self.viewer.set_rgb8(render_rgb8(disp_img, display=d_prev), full_sz, keep_view=keep)
                return
            if self._prev_display_cache is not None:
                self.viewer.set_rgb8(render_rgb8(self._prev_display_cache, display=disp_arg), full_sz, keep_view=keep)
                return

        if self.current_step == 2 and self._show_bg_model and self.bg_model_display is not None:
            self.viewer.set_rgb8(render_rgb8(self.bg_model_display, display="Auto (unlinked)"), full_sz, keep_view=keep)
            return

        live_img = disp_img if self._hq_preview else small_img

        if self.current_step == 6 and (self.chk_hdr_live.isChecked() or stretch_live):
            src = tame_core_hdr(live_img, self.hdr_params) if (self.chk_hdr_live.isChecked() and self.hdr_params.strength > 0.5) else live_img
            if stretch_live:
                if s_tab == 1:
                    stretched = alt_stretch(src, self.alt_params)
                elif s_tab == 2:
                    stretched = stat_stretch(src, self.sas_params)
                else:
                    stretched = hms_stretch(src, self.hms_params)
                self.viewer.set_rgb8(render_rgb8(stretched, display="None"), full_sz, keep_view=keep)
            else:
                self.viewer.set_rgb8(render_rgb8(src, display=disp_arg), full_sz, keep_view=keep)
            return

        if self.current_step == 7:
            tab = self.polish_tabs.currentIndex()
            if tab == 0 and self.chk_nbn_live.isChecked():
                lines_src = self.lines_display if (self._hq_preview and self.lines_display is not None) else self.lines_small
                if lines_src is not None:
                    S, H, O = lines_src
                    self.viewer.set_rgb8(render_rgb8(apply_nbn(S, H, O, live_img, self.nbn_params), display="None"), full_sz, keep_view=keep)
                    return
            if tab == 2:
                hwc = _to_hwc3(live_img)
                c = self.cv_channels[self.cv_chan]
                if c["lum_range_enabled"] and c["lum_show_mask"]:
                    m = CurvesCore.compute_luminance_mask(hwc, c["lum_min"], c["lum_max"], c["feather_sigma"])
                    rgb = np.ascontiguousarray(np.clip(np.dstack([m, m, m]) * 255.0, 0, 255).astype(np.uint8))
                else:
                    rgb = np.ascontiguousarray(np.clip(CurvesCore.apply_pipeline_hwc(hwc, self.cv_channels) * 255.0, 0, 255).astype(np.uint8))
                self.viewer.set_rgb8(rgb, full_sz, keep_view=keep)
                return
            if tab == 3 and self.chk_rev_live.isChecked():
                show_m = self.chk_rev_mask.isChecked()
                res_rev = revela_process(live_img, self.rev_params, return_mask=show_m)
                self.viewer.set_rgb8(render_rgb8(res_rev, display="None"), full_sz, keep_view=keep)
                return

        # Schritt 9 (StarComposer: beim Ziehen 1200 px, nach 240 ms Ruhe scharfe 2400 px!)
        if self.current_step == 8 and self.linear_stars_display is not None:
            show_mode = self.sc_view_cb.currentIndex()
            stars_src = self.linear_stars_display if self._hq_preview else self.linear_stars_small
            if show_mode != 2 and stars_src is not None and live_img.width == stars_src.width and live_img.height == stars_src.height:
                fin, st = render_star_composer(live_img, stars_src, self.stars_balance, self.sc_params)
                self.viewer.set_rgb8(render_rgb8(st if show_mode == 1 else fin, display="None"), full_sz, keep_view=keep)
                return

        if self.current_step == 9 and self.linear_stars_display is not None:
            if disp_img.width == self.linear_stars_display.width and disp_img.height == self.linear_stars_display.height:
                fin, _ = render_star_composer(disp_img, self.linear_stars_display, self.stars_balance, self.sc_params)
                self.viewer.set_rgb8(render_rgb8(fin, display="None"), full_sz, keep_view=keep)
                self.viewer.set_crop_overlay(self.pending_crop)
                return

        # Standard-Ansicht: immer gestochen scharfe 2400 px!
        self.viewer.set_rgb8(render_rgb8(disp_img, display=disp_arg), full_sz, keep_view=keep)
        self.viewer.set_crop_overlay(self.pending_crop if self.current_step in (1, 9) else None)

    def changeEvent(self, event) -> None:
        if event.type() == QEvent.WindowDeactivate and self._space_before:
            self._space_before = False
            self.lbl_ba.setText(t("Leertaste: Vorher"))
            self.refresh_view()
        super().changeEvent(event)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key_Escape and self.current_step in (1, 9):
            if not self.pending_crop.is_empty or abs(self.pending_angle) >= 0.05:
                self._clear_pending_crop()
                return
        if event.key() == Qt.Key_Space and not event.isAutoRepeat():
            if not isinstance(self.focusWidget(), (QLineEdit, QPlainTextEdit)):
                self._space_before = True
                self._hq_timer.stop()
                self.lbl_ba.setText(t("VORHER"))
                self.refresh_view()
                return
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event) -> None:
        if event.key() == Qt.Key_Space and not event.isAutoRepeat() and self._space_before:
            self._space_before = False
            self.lbl_ba.setText(t("Leertaste: Vorher"))
            self.refresh_view()
            return
        super().keyReleaseEvent(event)

    def closeEvent(self, event) -> None:
        self._save_tool_settings()
        if self.auto_cleanup_work and self.work_dir is not None:
            cleanup_work_dir(self.work_dir)
        self.logger.info("SmartStretch closed.")
        self._log_bridge.stop()
        super().closeEvent(event)


def _resource_path(rel_path: str) -> Path:
    """Löst Ressourcenpfade sowohl im Dev-Modus als auch in der PyInstaller-.exe auf."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / rel_path


def main() -> None:
    logger, log_queue, log_path = setup_logging()
    init_lang()
    logger.info("SmartStretch %s started (lang=%s, log=%s)", APP_VERSION, get_lang(), log_path)

    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("SmartStretch.App")
        except Exception:
            pass

    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLESHEET)

    icon_path = _resource_path("assets/smartstretch.ico")
    if icon_path.is_file():
        app.setWindowIcon(QIcon(str(icon_path)))

    splash = NebulaSplash()
    splash.show()
    app.processEvents()

    load_heavy_modules(splash)
    win = MainWindow(logger, log_queue, log_path)
    splash.set_progress(100, t("Bereit!"))
    win.showMaximized()   # Öffnet direkt maximiert im Vollbild!
    splash.close()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()