from __future__ import annotations
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QGridLayout, QGroupBox,
    QHBoxLayout, QLabel, QLineEdit, QPushButton, QRadioButton, QSlider,
    QSpinBox, QStackedWidget, QTabWidget, QVBoxLayout, QWidget,
)

from utils.i18n import t
from core.srgc_engine import SRGC_SURVEYS
from gui.ui_widgets import FloatSlider
from core.veralux_engines import (
    DEFAULT_PROFILE, NBN_LIGHTNESS, NBN_MODES, NBN_PALETTES, SENSOR_PROFILES,
    adjust_sky, apply_color_preset, auto_color_balance, flip_image,
    make_it_pop, masked_saturation, remove_green_scnr, rotate_image,
)
from gui.curves_widget import CurveEditorWidget


def build_all_pages(win, pages: QStackedWidget) -> None:
    pages.addWidget(_page_1_load(win))
    pages.addWidget(_page_2_crop(win))
    pages.addWidget(_page_3_gradient(win))
    pages.addWidget(_page_4_bxt(win))
    pages.addWidget(_page_5_nxt(win))
    pages.addWidget(_page_6_sxt(win))
    pages.addWidget(_page_7_stretch(win))
    pages.addWidget(_page_8_polish(win))
    pages.addWidget(_page_9_starcomposer(win))
    pages.addWidget(_page_10_export(win))


def _page_1_load(win) -> QWidget:
    w = QWidget(); lay = QVBoxLayout(w)
    g1 = QGroupBox(t("Eingabedateien")); gl = QVBoxLayout(g1)
    b1 = QPushButton(t("FITS- / TIFF-Datei öffnen (Draco SHO, Dualband / RGB)"))
    b1.setObjectName("PrimaryBtn"); b1.clicked.connect(win._load_single_or_draco)
    gl.addWidget(b1)

    b2 = QPushButton(t("Zwei getrennte Stacks öffnen (FITS / TIFF: SO + HO → SHO)"))
    b2.clicked.connect(win._load_two_stacks)
    gl.addWidget(b2)

    win.lbl_loaded_info = QLabel(t("Noch keine Datei geladen."))
    win.lbl_loaded_info.setWordWrap(True)
    win.lbl_loaded_info.setStyleSheet("color: #a6aac2; padding-top: 8px;")
    gl.addWidget(win.lbl_loaded_info)
    lay.addWidget(g1); lay.addStretch(1)
    return w


def _page_2_crop(win) -> QWidget:
    w = QWidget(); lay = QVBoxLayout(w)
    g1 = QGroupBox(t("Hybrid Auto-Crop (Kontur + LIR + Rauschen)")); g1l = QVBoxLayout(g1)

    win.chk_ac_refine = QCheckBox(t("Rausch-Feinschnitt (Dithering-Ränder entfernen)"))
    win.chk_ac_refine.setChecked(win.ac_params.refine_noise)
    win.chk_ac_refine.toggled.connect(lambda v: setattr(win.ac_params, "refine_noise", v))
    g1l.addWidget(win.chk_ac_refine)

    f_ac = QFormLayout()
    win.sl_ac_tol = FloatSlider(1.05, 2.50, win.ac_params.noise_tolerance, 2)
    win.sl_ac_tol.valueChanged.connect(lambda v: setattr(win.ac_params, "noise_tolerance", v))
    f_ac.addRow(t("Rausch-Toleranz:"), win.sl_ac_tol)

    win.sp_ac_margin = QSpinBox()
    win.sp_ac_margin.setRange(0, 100)
    win.sp_ac_margin.setValue(win.ac_params.margin)
    win.sp_ac_margin.valueChanged.connect(lambda v: setattr(win.ac_params, "margin", v))
    f_ac.addRow(t("Sicherheitsrand (px):"), win.sp_ac_margin)
    g1l.addLayout(f_ac)

    row_ac = QHBoxLayout()
    b_auto = QPushButton(t("Auto-Crop erkennen")); b_auto.setObjectName("GoldBtn")
    b_auto.clicked.connect(win._crop_auto_detect)
    b_ac_def = QPushButton(t("↺ Standard")); b_ac_def.clicked.connect(win._reset_autocrop)
    row_ac.addWidget(b_auto, 1); row_ac.addWidget(b_ac_def)
    g1l.addLayout(row_ac)

    row_pct = QHBoxLayout()
    for pct in (2.5, 5.0, 7.5, 10.0):
        b = QPushButton(f"{pct:g}%"); b.setObjectName("PrimaryBtn")
        b.clicked.connect(lambda _, p=pct: win._crop_percent(p))
        row_pct.addWidget(b)
    g1l.addLayout(row_pct); lay.addWidget(g1)

    g2 = QGroupBox(t("Freier Zuschnitt & Rotation")); g2l = QVBoxLayout(g2)
    win.btn_free_crop = QPushButton(t("✂ Rahmen direkt im Bild aufziehen"))
    win.btn_free_crop.setCheckable(True); win.btn_free_crop.setObjectName("PrimaryBtn")
    win.btn_free_crop.toggled.connect(win._toggle_free_crop)
    g2l.addWidget(win.btn_free_crop)

    f_cr = QFormLayout()
    win.cb_crop_lock = QComboBox()
    for lbl, val in ((t("Frei"), None), ("1:1", 1.0), ("3:2", 1.5), ("4:3", 4.0 / 3.0),
                     ("16:9", 16.0 / 9.0), ("4:5", 0.8), ("9:16", 9.0 / 16.0)):
        win.cb_crop_lock.addItem(lbl, val)
    win.cb_crop_lock.currentIndexChanged.connect(lambda _: win._on_crop_lock_changed(win.cb_crop_lock.currentData()))
    f_cr.addRow(t("Verhältnis-Sperre:"), win.cb_crop_lock)

    r_ang = QHBoxLayout()
    win.sl_crop_angle = FloatSlider(-45.0, 45.0, 0.0, 1)
    win.sl_crop_angle.valueChanged.connect(lambda v: win._set_pending_angle(v, from_ui=True))
    b_ang0 = QPushButton("↺"); b_ang0.setFixedWidth(34); b_ang0.setToolTip(t("Drehwinkel auf 0° zurücksetzen"))
    b_ang0.clicked.connect(lambda: win._set_pending_angle(0.0, from_ui=False))
    r_ang.addWidget(win.sl_crop_angle, 1); r_ang.addWidget(b_ang0)
    f_cr.addRow(t("Drehwinkel (°):"), r_ang)
    g2l.addLayout(f_cr)

    grid_px = QGridLayout()
    win.sp_cl, win.sp_ct, win.sp_cr, win.sp_cb = [QSpinBox() for _ in range(4)]
    for i, (lbl, sp, attr) in enumerate(((t("Links:"), win.sp_cl, "left"), (t("Oben:"), win.sp_ct, "top"),
                                         (t("Rechts:"), win.sp_cr, "right"), (t("Unten:"), win.sp_cb, "bottom"))):
        sp.setRange(0, 6000)
        sp.valueChanged.connect(lambda v, a=attr: win._on_crop_spin(a, v))
        grid_px.addWidget(QLabel(lbl), i // 2, (i % 2) * 2)
        grid_px.addWidget(sp, i // 2, (i % 2) * 2 + 1)
    g2l.addLayout(grid_px)

    lbl_cr_tip = QLabel(t("Ecken/Kanten ziehen ändert die Größe, innen verschiebt, knapp außerhalb dreht das Bild live."))
    lbl_cr_tip.setWordWrap(True); lbl_cr_tip.setStyleSheet("color: #9ea3be; font-size: 8.8pt;")
    g2l.addWidget(lbl_cr_tip)

    r_ca2 = QHBoxLayout()
    b_apply = QPushButton(t("✔ Zuschnitt anwenden")); b_apply.setObjectName("GreenBtn")
    b_apply.clicked.connect(lambda: win._apply_pending_crop(step_idx=1))
    b_clr2 = QPushButton(t("✕ Verwerfen")); b_clr2.clicked.connect(win._clear_pending_crop)
    r_ca2.addWidget(b_apply, 1); r_ca2.addWidget(b_clr2)
    g2l.addLayout(r_ca2); lay.addWidget(g2)

    g3 = QGroupBox(t("Seitenverhältnis")); g3l = QGridLayout(g3)
    for i, (txt, rw, rh) in enumerate((("1:1", 1, 1), ("16:9", 16, 9), ("4:5", 4, 5), ("3:2", 3, 2), ("4:3", 4, 3), ("9:16", 9, 16))):
        b = QPushButton(txt); b.clicked.connect(lambda _, a=rw, c=rh: win._crop_aspect(a, c, step_idx=1))
        g3l.addWidget(b, i // 3, i % 3)
    lay.addWidget(g3)

    g4 = QGroupBox(t("Ausrichtung")); g4l = QGridLayout(g4)
    for i, (txt, fn) in enumerate((
        (t("⇄ Spiegeln H"), lambda: win._apply_geom("Flip H", lambda im: flip_image(im, True))),
        (t("⇅ Spiegeln V"), lambda: win._apply_geom("Flip V", lambda im: flip_image(im, False))),
        (t("↻ 90° rechts"), lambda: win._apply_geom("Rotate 90° CW", lambda im: rotate_image(im, True))),
        (t("↺ 90° links"), lambda: win._apply_geom("Rotate 90° CCW", lambda im: rotate_image(im, False))),
    )):
        b = QPushButton(txt); b.clicked.connect(fn); g4l.addWidget(b, i // 2, i % 2)
    lay.addWidget(g4); lay.addStretch(1)
    return w


def _page_3_gradient(win) -> QWidget:
    w = QWidget(); lay = QVBoxLayout(w)
    tabs = QTabWidget()
    win.grad_tabs = tabs

    # Tab 0: AutoGradientRemoval (integriert, offline)
    t_agr = QWidget(); f1 = QFormLayout(t_agr)
    win.sl_agr_sc = FloatSlider(1.0, 10.0, win.agr_params.scale, 1)
    win.sl_agr_sc.valueChanged.connect(lambda v: setattr(win.agr_params, "scale", v))
    f1.addRow(t("Scale (glatter →):"), win.sl_agr_sc)

    win.sl_agr_sm = FloatSlider(0.0, 3.0, win.agr_params.smoothness, 1)
    win.sl_agr_sm.valueChanged.connect(lambda v: setattr(win.agr_params, "smoothness", v))
    f1.addRow("Smoothness:", win.sl_agr_sm)

    win.chk_agr_prot = QCheckBox(t("Strukturschutz (Nebel schützen)")); win.chk_agr_prot.setChecked(True)
    win.chk_agr_prot.toggled.connect(lambda v: setattr(win.agr_params, "protect", v)); f1.addRow(win.chk_agr_prot)

    win.sl_agr_pt = FloatSlider(0.005, 0.30, win.agr_params.protect_threshold, 3)
    win.sl_agr_pt.valueChanged.connect(lambda v: setattr(win.agr_params, "protect_threshold", v))
    f1.addRow(t("Schutz-Schwelle:"), win.sl_agr_pt)

    win.sl_agr_pa = FloatSlider(0.0, 1.0, win.agr_params.protect_amount, 2)
    win.sl_agr_pa.valueChanged.connect(lambda v: setattr(win.agr_params, "protect_amount", v))
    f1.addRow(t("Schutz-Stärke:"), win.sl_agr_pa)

    win.chk_agr_simp = QCheckBox(t("Polynom-Vorstufe (starke Gradienten)"))
    win.chk_agr_simp.toggled.connect(lambda v: setattr(win.agr_params, "simplified", v)); f1.addRow(win.chk_agr_simp)

    win.cb_agr_mode = QComboBox(); win.cb_agr_mode.addItems(["subtract", "divide"])
    win.cb_agr_mode.currentTextChanged.connect(lambda v: setattr(win.agr_params, "mode", v)); f1.addRow(t("Modus:"), win.cb_agr_mode)

    row_ab = QHBoxLayout()
    b_agr = QPushButton(t("▶ Ausführen")); b_agr.setObjectName("PrimaryBtn"); b_agr.clicked.connect(win._run_agr)
    b_def = QPushButton(t("↺ Standard")); b_def.clicked.connect(win._reset_agr)
    row_ab.addWidget(b_agr, 1); row_ab.addWidget(b_def); f1.addRow(row_ab)
    tabs.addTab(t_agr, "AutoGradient")

    # Tab 1: Survey Reference Gradient Correction (SRGC-Light, benötigt WCS + Internet beim 1. Mal)
    t_srgc = QWidget(); fs = QFormLayout(t_srgc)
    win.lbl_srgc_wcs = QLabel(t("Noch kein Bild geladen."))
    win.lbl_srgc_wcs.setWordWrap(True); win.lbl_srgc_wcs.setStyleSheet("font-size: 9pt; color: #a6aac2;")
    fs.addRow(win.lbl_srgc_wcs)

    win.astap_row_widget = QWidget()
    row_ps = QHBoxLayout(win.astap_row_widget); row_ps.setContentsMargins(0, 0, 0, 0)
    b_ps = QPushButton(t("🔭 Plate-Solve (ASTAP)"))
    b_ps.setObjectName("PrimaryBtn")
    b_ps.clicked.connect(win._run_astap_platesolve)
    win.sp_astap_fov = QDoubleSpinBox()
    win.sp_astap_fov.setRange(0.0, 45.0); win.sp_astap_fov.setDecimals(2); win.sp_astap_fov.setSingleStep(0.25)
    win.sp_astap_fov.setValue(0.0); win.sp_astap_fov.setFixedWidth(74)
    win.sp_astap_fov.setToolTip(t("Vertikales Bildfeld (FOV) in Grad. 0 = automatisch aus Header/Blind-Solve."))
    row_ps.addWidget(b_ps, 1); row_ps.addWidget(QLabel("FOV °:")); row_ps.addWidget(win.sp_astap_fov)
    fs.addRow(win.astap_row_widget)

    win.cb_srgc_survey = QComboBox(); win.cb_srgc_survey.addItems(list(SRGC_SURVEYS.keys()))
    win.cb_srgc_survey.setCurrentText(win.srgc_params.survey)
    win.cb_srgc_survey.currentTextChanged.connect(lambda v: setattr(win.srgc_params, "survey", v))
    fs.addRow("Survey:", win.cb_srgc_survey)

    win.sl_srgc_str = FloatSlider(0.0, 150.0, win.srgc_params.strength, 0)
    win.sl_srgc_str.valueChanged.connect(lambda v: setattr(win.srgc_params, "strength", v))
    fs.addRow(t("Stärke (%):"), win.sl_srgc_str)

    win.sp_srgc_deg = QSpinBox(); win.sp_srgc_deg.setRange(1, 4); win.sp_srgc_deg.setValue(win.srgc_params.degree)
    win.sp_srgc_deg.valueChanged.connect(lambda v: setattr(win.srgc_params, "degree", v))
    fs.addRow(t("Polynom-Grad:"), win.sp_srgc_deg)

    win.chk_srgc_rbf = QCheckBox(t("RBF-Verfeinerung (empfohlen)"))
    win.chk_srgc_rbf.setChecked(win.srgc_params.use_rbf)
    win.chk_srgc_rbf.toggled.connect(lambda v: setattr(win.srgc_params, "use_rbf", v))
    fs.addRow(win.chk_srgc_rbf)

    win.sl_srgc_excl = FloatSlider(0.0, 90.0, win.srgc_params.exclude_pct, 0)
    win.sl_srgc_excl.valueChanged.connect(lambda v: setattr(win.srgc_params, "exclude_pct", v))
    fs.addRow(t("Hellste ausschließen (%):"), win.sl_srgc_excl)

    win.sl_srgc_prot = FloatSlider(1.0, 10.0, win.srgc_params.protect_k, 1)
    win.sl_srgc_prot.valueChanged.connect(lambda v: setattr(win.srgc_params, "protect_k", v))
    fs.addRow("Protect k (MAD):", win.sl_srgc_prot)

    win.lbl_srgc_info = QLabel(t("Ideal für bildfüllende Nebel: vergleicht dein Bild per WCS mit echten Himmels-Surveys (NSNS/DSS2)."))
    win.lbl_srgc_info.setWordWrap(True); win.lbl_srgc_info.setStyleSheet("color: #9ea3be; font-size: 8.8pt;")
    fs.addRow(win.lbl_srgc_info)

    row_sr = QHBoxLayout()
    b_srgc = QPushButton(t("▶ SRGC starten")); b_srgc.setObjectName("GoldBtn"); b_srgc.clicked.connect(win._run_srgc)
    b_sr_def = QPushButton(t("↺ Standard")); b_sr_def.clicked.connect(win._reset_srgc)
    row_sr.addWidget(b_srgc, 1); row_sr.addWidget(b_sr_def); fs.addRow(row_sr)
    tabs.addTab(t_srgc, "Survey (SRGC)")

    # Tab 2: GraXpert (extern)
    t_gx = QWidget(); f2 = QFormLayout(t_gx)
    win.sl_grax_sm = FloatSlider(0.0, 1.0, 0.1, 2); f2.addRow("Smoothing:", win.sl_grax_sm)
    win.cb_grax_corr = QComboBox(); win.cb_grax_corr.addItems(["Subtraction", "Division"]); f2.addRow(t("Korrektur:"), win.cb_grax_corr)
    b_grax = QPushButton(t("GraXpert starten")); b_grax.setObjectName("PrimaryBtn"); b_grax.clicked.connect(win._run_graxpert); f2.addRow(b_grax)
    tabs.addTab(t_gx, "GraXpert")

    lay.addWidget(tabs)

    win.btn_show_bg = QPushButton(t("Hintergrundmodell anzeigen")); win.btn_show_bg.setCheckable(True); win.btn_show_bg.setEnabled(False)
    win.btn_show_bg.toggled.connect(win._toggle_bg_model)
    lay.addWidget(win.btn_show_bg)

    # Lineare Hintergrund-Neutralisierung & Stern-Weißabgleich vor dem Stretch
    g_bn = QGroupBox(t("Lineare Farbbalance (vor dem Stretch)")); g_bnl = QVBoxLayout(g_bn)
    b_bn = QPushButton(t("Hintergrund linear neutralisieren")); b_bn.setObjectName("GoldBtn")
    b_bn.clicked.connect(win._run_linear_bg_neutralize)
    g_bnl.addWidget(b_bn)

    b_swb = QPushButton(t("Weißabgleich auf Sterne (nur Breitband / RGB)")); b_swb.setObjectName("PrimaryBtn")
    b_swb.clicked.connect(win._run_linear_star_wb)
    g_bnl.addWidget(b_swb)

    lbl_bn = QLabel(t(
        "• Hintergrund neutralisieren: für Dualband / Schmalband (HO / SHO).\n"
        "• Weißabgleich auf Sterne: nur bei Breitband-RGB (Galaxien, Reflexionsnebel) sinnvoll – bei Dualband nicht nötig."
    ))
    lbl_bn.setWordWrap(True); lbl_bn.setStyleSheet("color: #9ea3be; font-size: 9pt;")
    g_bnl.addWidget(lbl_bn)
    lay.addWidget(g_bn); lay.addStretch(1)
    return w


def _page_4_bxt(win) -> QWidget:
    w = QWidget(); lay = QVBoxLayout(w); lay.setContentsMargins(0, 0, 0, 0)
    tabs = QTabWidget()
    win.bxt_tabs = tabs

    # Tab 0: BlurXTerminator (RC-Astro)
    t_bxt = QWidget(); lb = QVBoxLayout(t_bxt)
    g1 = QGroupBox(t("BlurXTerminator – Voreinstellungen")); g1l = QVBoxLayout(g1)
    b_norm = QPushButton(t("Standard (Sterne 0.50 · Nebel 0.50 · Auto-PSF)")); b_norm.setObjectName("PrimaryBtn")
    b_norm.clicked.connect(lambda: win._run_bxt(0.50, 0.0, 0.50, True, 2.0, "BlurX (Standard)", 3)); g1l.addWidget(b_norm)
    row_p = QHBoxLayout()
    b_l = QPushButton(t("Sanft (0.25 / 0.30)")); b_l.clicked.connect(lambda: win._run_bxt(0.25, 0.0, 0.30, True, 2.0, "BlurX (Gentle)", 3))
    b_s = QPushButton(t("Kräftig (0.65 / 0.75)")); b_s.clicked.connect(lambda: win._run_bxt(0.65, 0.0, 0.75, True, 2.0, "BlurX (Strong)", 3))
    row_p.addWidget(b_l); row_p.addWidget(b_s); g1l.addLayout(row_p)
    lb.addWidget(g1)

    g2 = QGroupBox(t("Benutzerdefiniert")); f2 = QFormLayout(g2)
    win.sl_bxt_st = FloatSlider(0.0, 0.70, 0.50, 2)
    win.sl_bxt_ha = FloatSlider(-0.50, 0.50, 0.00, 2)
    win.sl_bxt_ns = FloatSlider(0.0, 1.00, 0.50, 2)
    win.chk_bxt_auto = QCheckBox(t("Automatische PSF")); win.chk_bxt_auto.setChecked(True)
    win.sl_bxt_psf = FloatSlider(1.0, 8.0, 2.5, 1); win.sl_bxt_psf.setEnabled(False)
    win.chk_bxt_auto.toggled.connect(lambda a: win.sl_bxt_psf.setEnabled(not a))
    win.ed_bxt_extra = QLineEdit()
    f2.addRow(t("Sterne schärfen:"), win.sl_bxt_st); f2.addRow(t("Sternhalos (− / +):"), win.sl_bxt_ha)
    f2.addRow(t("Nicht-Sterne:"), win.sl_bxt_ns); f2.addRow(win.chk_bxt_auto)
    f2.addRow(t("PSF-Durchmesser:"), win.sl_bxt_psf); f2.addRow(t("Zusatz-Flags:"), win.ed_bxt_extra)

    row_b = QHBoxLayout()
    b_go = QPushButton(t("▶ BlurX starten")); b_go.setObjectName("PrimaryBtn")
    b_go.clicked.connect(lambda: win._run_bxt(
        win.sl_bxt_st.value(), win.sl_bxt_ha.value(), win.sl_bxt_ns.value(),
        win.chk_bxt_auto.isChecked(), win.sl_bxt_psf.value(), "BlurX (Custom)", 3, win.ed_bxt_extra.text()))
    b_def = QPushButton(t("↺ Standard")); b_def.clicked.connect(win._reset_bxt)
    row_b.addWidget(b_go, 1); row_b.addWidget(b_def); f2.addRow(row_b)
    lb.addWidget(g2); lb.addStretch(1)
    tabs.addTab(t_bxt, "BlurXTerminator")

    # Tab 1: Cosmic Clarity AI4 Sharpen (Free / Open-Source)
    t_cc = QWidget(); lc = QVBoxLayout(t_cc)
    gc = QGroupBox("Cosmic Clarity AI4 Sharpen (Free / SetiAstro)"); fc = QFormLayout(gc)

    win.lbl_cc_sharp_status = QLabel("")
    win.lbl_cc_sharp_status.setWordWrap(True)
    win.lbl_cc_sharp_status.setStyleSheet("font-size: 9pt; color: #a6aac2;")
    fc.addRow(win.lbl_cc_sharp_status)

    win.cb_ccs_mode = QComboBox(); win.cb_ccs_mode.addItems(["Both", "Stellar Only", "Non-Stellar Only"])
    fc.addRow(t("Modus:"), win.cb_ccs_mode)

    win.sl_ccs_st = FloatSlider(0.0, 1.0, 0.50, 2); fc.addRow(t("Sterne schärfen:"), win.sl_ccs_st)
    win.sl_ccs_ns = FloatSlider(0.0, 1.0, 0.50, 2); fc.addRow(t("Nicht-Sterne:"), win.sl_ccs_ns)

    win.chk_ccs_auto = QCheckBox(t("Auto-PSF erkennen (empfohlen)")); win.chk_ccs_auto.setChecked(True)
    win.sl_ccs_psf = FloatSlider(1.0, 8.0, 3.0, 1); win.sl_ccs_psf.setEnabled(False)
    win.chk_ccs_auto.toggled.connect(lambda a: win.sl_ccs_psf.setEnabled(not a))
    fc.addRow(win.chk_ccs_auto); fc.addRow(t("PSF-Radius (1–8):"), win.sl_ccs_psf)

    win.chk_ccs_sep = QCheckBox(t("Farbkanäle getrennt schärfen (R/G/B)"))
    win.chk_ccs_str = QCheckBox(t("Pre-Stretch erzwingen (lineare Daten)"))
    fc.addRow(win.chk_ccs_sep); fc.addRow(win.chk_ccs_str)

    row_cc = QHBoxLayout()
    b_ccs = QPushButton(t("▶ Cosmic Clarity Sharpen starten")); b_ccs.setObjectName("GoldBtn")
    b_ccs.clicked.connect(win._run_cc_sharpen)
    b_ccs_def = QPushButton(t("↺ Standard")); b_ccs_def.clicked.connect(win._reset_cc_sharpen)
    row_cc.addWidget(b_ccs, 1); row_cc.addWidget(b_ccs_def); fc.addRow(row_cc)

    b_ccs_dl = QPushButton(t("⬇ AI4-Modelle herunterladen (~2.4 GB)"))
    b_ccs_dl.clicked.connect(win._download_cc_models)
    fc.addRow(b_ccs_dl)
    lc.addWidget(gc); lc.addStretch(1)
    tabs.addTab(t_cc, "Cosmic Clarity (Free)")

    lay.addWidget(tabs)
    return w


def _page_5_nxt(win) -> QWidget:
    w = QWidget(); lay = QVBoxLayout(w); lay.setContentsMargins(0, 0, 0, 0)
    tabs = QTabWidget()
    win.nxt_tabs = tabs

    # Tab 0: NoiseXTerminator (RC-Astro)
    t_nxt = QWidget(); ln = QVBoxLayout(t_nxt)
    g1 = QGroupBox(t("NoiseXTerminator – Voreinstellungen")); g1l = QVBoxLayout(g1)
    b_norm = QPushButton(t("Standard (Denoise 0.80)")); b_norm.setObjectName("PrimaryBtn")
    b_norm.clicked.connect(lambda: win._run_nxt(0.80, 0.15, "NoiseX (Standard)", 4)); g1l.addWidget(b_norm)
    row_p = QHBoxLayout()
    b_l = QPushButton(t("Sanft (0.60)")); b_l.clicked.connect(lambda: win._run_nxt(0.60, 0.20, "NoiseX (Gentle)", 4))
    b_s = QPushButton(t("Kräftig (0.90)")); b_s.clicked.connect(lambda: win._run_nxt(0.90, 0.10, "NoiseX (Strong)", 4))
    row_p.addWidget(b_l); row_p.addWidget(b_s); g1l.addLayout(row_p)
    ln.addWidget(g1)

    g2 = QGroupBox(t("Benutzerdefiniert")); f2 = QFormLayout(g2)
    win.sl_nxt_dn = FloatSlider(0.0, 1.0, 0.80, 2)
    win.sl_nxt_dt = FloatSlider(0.0, 1.0, 0.15, 2)
    win.ed_nxt_extra = QLineEdit()
    f2.addRow("Denoise:", win.sl_nxt_dn); f2.addRow(t("Detail (falls unterstützt):"), win.sl_nxt_dt)
    f2.addRow(t("Zusatz-Flags:"), win.ed_nxt_extra)

    row_n = QHBoxLayout()
    b_go = QPushButton(t("▶ NoiseX starten")); b_go.setObjectName("PrimaryBtn")
    b_go.clicked.connect(lambda: win._run_nxt(win.sl_nxt_dn.value(), win.sl_nxt_dt.value(), "NoiseX (Custom)", 4, win.ed_nxt_extra.text()))
    b_def = QPushButton(t("↺ Standard")); b_def.clicked.connect(win._reset_nxt)
    row_n.addWidget(b_go, 1); row_n.addWidget(b_def); f2.addRow(row_n)

    b_chk = QPushButton(t("Verfügbare NXT-Flags im Protokoll anzeigen")); b_chk.clicked.connect(lambda: win._log_rc_flags("nxt"))
    f2.addRow(b_chk); ln.addWidget(g2); ln.addStretch(1)
    tabs.addTab(t_nxt, "NoiseXTerminator")

    # Tab 1: Cosmic Clarity AI4 Denoise (Free)
    t_ccd = QWidget(); lcd = QVBoxLayout(t_ccd)
    gcd = QGroupBox("Cosmic Clarity AI4 Denoise (Free / SetiAstro)"); fcd = QFormLayout(gcd)

    win.lbl_cc_den_status = QLabel("")
    win.lbl_cc_den_status.setWordWrap(True)
    win.lbl_cc_den_status.setStyleSheet("font-size: 9pt; color: #a6aac2;")
    fcd.addRow(win.lbl_cc_den_status)

    win.cb_ccd_mode = QComboBox(); win.cb_ccd_mode.addItems(["full", "luminance", "separate"])
    fcd.addRow(t("Modus:"), win.cb_ccd_mode)

    win.sl_ccd_luma = FloatSlider(0.0, 1.0, 0.55, 2); fcd.addRow(t("Luma-Stärke:"), win.sl_ccd_luma)
    win.sl_ccd_col = FloatSlider(0.0, 1.0, 0.55, 2); fcd.addRow(t("Farb-Stärke:"), win.sl_ccd_col)

    win.cb_ccd_var = QComboBox(); win.cb_ccd_var.addItems(["Full", t("Lite (schneller, weniger VRAM)"), "Walking Noise"])
    fcd.addRow(t("Modell-Variante:"), win.cb_ccd_var)

    win.chk_ccd_str = QCheckBox(t("Pre-Stretch erzwingen (lineare Daten)"))
    fcd.addRow(win.chk_ccd_str)

    row_ccd = QHBoxLayout()
    b_ccd = QPushButton(t("▶ Cosmic Clarity Denoise starten")); b_ccd.setObjectName("GoldBtn")
    b_ccd.clicked.connect(win._run_cc_denoise)
    b_ccd_def = QPushButton(t("↺ Standard")); b_ccd_def.clicked.connect(win._reset_cc_denoise)
    row_ccd.addWidget(b_ccd, 1); row_ccd.addWidget(b_ccd_def); fcd.addRow(row_ccd)

    b_ccd_dl = QPushButton(t("⬇ AI4-Modelle herunterladen (~2.4 GB)"))
    b_ccd_dl.clicked.connect(win._download_cc_models)
    fcd.addRow(b_ccd_dl)
    lcd.addWidget(gcd); lcd.addStretch(1)
    tabs.addTab(t_ccd, "Cosmic Clarity (Free)")

    # Tab 2: GraXpert AI Denoise (Free, extern)
    t_gx = QWidget(); lgx = QVBoxLayout(t_gx)
    ggx = QGroupBox(t("GraXpert AI Denoise (extern, Free)")); fgx = QFormLayout(ggx)
    win.sl_grax_dn = FloatSlider(0.0, 1.0, 0.65, 2)
    fgx.addRow(t("Denoise-Stärke:"), win.sl_grax_dn)
    row_gp = QHBoxLayout()
    b_gl = QPushButton(t("Sanft (0.45)")); b_gl.clicked.connect(lambda: win._run_graxpert_denoise(0.45))
    b_gm = QPushButton(t("Mittel (0.65)")); b_gm.setObjectName("PrimaryBtn"); b_gm.clicked.connect(lambda: win._run_graxpert_denoise(0.65))
    b_gs = QPushButton(t("Kräftig (0.85)")); b_gs.clicked.connect(lambda: win._run_graxpert_denoise(0.85))
    row_gp.addWidget(b_gl); row_gp.addWidget(b_gm); row_gp.addWidget(b_gs)
    fgx.addRow(row_gp)
    b_ggo = QPushButton(t("▶ GraXpert Denoise mit Regler starten")); b_ggo.setObjectName("GoldBtn")
    b_ggo.clicked.connect(lambda: win._run_graxpert_denoise(win.sl_grax_dn.value()))
    fgx.addRow(b_ggo)
    lgx.addWidget(ggx); lgx.addStretch(1)
    tabs.addTab(t_gx, "GraXpert AI (Free)")

    lay.addWidget(tabs)
    return w


def _page_6_sxt(win) -> QWidget:
    w = QWidget(); lay = QVBoxLayout(w); lay.setContentsMargins(0, 0, 0, 0)
    tabs = QTabWidget()
    win.sxt_tabs = tabs

    # Tab 0: StarXTerminator (RC-Astro)
    t_sxt = QWidget(); ls = QVBoxLayout(t_sxt)
    g1 = QGroupBox(t("Lineare Sternentfernung (StarXTerminator)")); gl = QVBoxLayout(g1)
    info = QLabel(t("StarXTerminator läuft auf den <b>linearen 32-Bit-Daten</b> (vor dem Strecken).<br><br>"
                    "• Der sternlose Nebel wird sauber getrennt gestreckt.<br>"
                    "• Die echten linearen Sterne (<code>linear − sternlos</code>) werden automatisch für Schritt 9 gesichert."))
    info.setWordWrap(True); gl.addWidget(info)
    win.ed_sxt_extra = QLineEdit(); win.ed_sxt_extra.setPlaceholderText(t("Optionale sxt-Flags")); gl.addWidget(win.ed_sxt_extra)
    b_sxt = QPushButton(t("▶ StarXTerminator (linear) starten")); b_sxt.setObjectName("GoldBtn"); b_sxt.clicked.connect(win._run_sxt_linear)
    gl.addWidget(b_sxt); ls.addWidget(g1); ls.addStretch(1)
    tabs.addTab(t_sxt, "StarXTerminator")

    # Tab 1: StarNet++ v2 CLI (Free)
    t_sn = QWidget(); lsn = QVBoxLayout(t_sn)
    g2 = QGroupBox(t("Lineare Sternentfernung (StarNet++ v2, Free)")); fsn = QFormLayout(g2)
    info_sn = QLabel(t("Nutzt <b>starnet++.exe</b> mit automatischem, exakt umkehrbarem MTF Pre-Stretch &amp; Unstretch.<br><br>"
                       "• Ergebnis bleibt vollständig <b>linear</b> für Schritt 7.<br>"
                       "• Echte lineare Sterne (<code>linear − sternlos</code>) werden automatisch für Schritt 9 gesichert."))
    info_sn.setWordWrap(True); fsn.addRow(info_sn)

    win.cb_sn_stride = QComboBox(); win.cb_sn_stride.addItems(["256 (Standard)", "128 (feiner / slower)"])
    fsn.addRow("Tile Stride:", win.cb_sn_stride)

    b_sn = QPushButton(t("▶ StarNet++ v2 (linear) starten")); b_sn.setObjectName("GoldBtn")
    b_sn.clicked.connect(win._run_starnet_linear)
    fsn.addRow(b_sn)
    lsn.addWidget(g2); lsn.addStretch(1)
    tabs.addTab(t_sn, "StarNet++ v2 (Free)")

    lay.addWidget(tabs)
    win.lbl_stars_status = QLabel(t("Noch keine linearen Sterne extrahiert."))
    win.lbl_stars_status.setStyleSheet("color: #a6aac2; padding: 6px;")
    lay.addWidget(win.lbl_stars_status)
    return w


def _page_7_stretch(win) -> QWidget:
    w = QWidget(); lay = QVBoxLayout(w)

    # HDR-Kernzähmung vor dem Strecken (für Orionnebel, Galaxien etc.)
    g_hdr = QGroupBox(t("Kern zähmen (HDR vor dem Stretch)"))
    fh = QFormLayout(g_hdr)
    win.chk_hdr_live = QCheckBox(t("Live-Vorschau Kern-Zähmung (vor Stretch)"))
    win.chk_hdr_live.setChecked(False)
    win.chk_hdr_live.toggled.connect(lambda _: win._on_hdr_toggled())
    fh.addRow(win.chk_hdr_live)

    win.sl_hdr_str = FloatSlider(0.0, 100.0, win.hdr_params.strength, 0)
    win.sl_hdr_str.valueChanged.connect(lambda v: win._set_hdr("strength", v))
    fh.addRow(t("Kern-Zähmung (%):"), win.sl_hdr_str)

    win.sl_hdr_pct = FloatSlider(0.5, 25.0, win.hdr_params.core_pct, 1)
    win.sl_hdr_pct.valueChanged.connect(lambda v: win._set_hdr("core_pct", v))
    fh.addRow(t("Anteil des Kerns (%):"), win.sl_hdr_pct)

    win.sl_hdr_det = FloatSlider(0.0, 1.0, win.hdr_params.detail_preserve, 2)
    win.sl_hdr_det.valueChanged.connect(lambda v: win._set_hdr("detail_preserve", v))
    fh.addRow(t("Detail-Erhalt im Kern:"), win.sl_hdr_det)

    win.lbl_hdr_info = QLabel(t("Für helle Kerne (Orionnebel, Galaxien): holt Lichter vor dem Stretch herunter."))
    win.lbl_hdr_info.setWordWrap(True)
    win.lbl_hdr_info.setStyleSheet("color: #ffd978; font-size: 9pt;")
    fh.addRow(win.lbl_hdr_info)

    row_hdr = QHBoxLayout()
    b_hdr_ap = QPushButton(t("✔ Kern zähmen anwenden")); b_hdr_ap.setObjectName("GreenBtn")
    b_hdr_ap.clicked.connect(win._apply_hdr_core)
    b_hdr_def = QPushButton(t("↺ Standard")); b_hdr_def.clicked.connect(win._reset_hdr)
    row_hdr.addWidget(b_hdr_ap, 1); row_hdr.addWidget(b_hdr_def)
    fh.addRow(row_hdr)
    lay.addWidget(g_hdr)

    # 6er Stretch-Vergleich (HMS & Arcsinh / Deep / GHS umschaltbar)
    g_gal = QGroupBox(t("Visuelle 6er Stretch-Auswahl (empfohlen)")); g_gall = QVBoxLayout(g_gal)
    b_gal = QPushButton(t("⊞ 6er Stretch-Vergleich öffnen (HMS & Arcsinh / GHS)"))
    b_gal.setObjectName("GoldBtn")
    b_gal.clicked.connect(win._open_stretch_gallery)
    g_gall.addWidget(b_gal)
    lbl_g = QLabel(t("Zeigt 6 Varianten nebeneinander – oben im Vergleichsfenster umschaltbar zwischen VeraLux HMS und Arcsinh / Deep / GHS."))
    lbl_g.setWordWrap(True); lbl_g.setStyleSheet("color: #9ea3be; font-size: 9pt;")
    g_gall.addWidget(lbl_g)
    lay.addWidget(g_gal)

    # Manuelles Feintuning: VeraLux HMS & Arcsinh / GHS
    win.stretch_tabs = QTabWidget()

    # Tab 0: VeraLux HMS v1.5.2
    t_hms = QWidget(); f = QFormLayout(t_hms)
    win.chk_hms_live = QCheckBox(t("Live-Vorschau aktiv (Leertaste = Vorher)")); win.chk_hms_live.setChecked(True)
    win.chk_hms_live.toggled.connect(lambda _: win._live_timer.start()); f.addRow(win.chk_hms_live)

    win.cb_hms_mode = QComboBox(); win.cb_hms_mode.addItems(["Ready-to-Use (Aesthetic)", "Scientific (Preserve)"])
    win.cb_hms_mode.currentIndexChanged.connect(win._on_hms_mode); f.addRow(t("Modus:"), win.cb_hms_mode)

    win.cb_hms_prof = QComboBox(); win.cb_hms_prof.addItems(list(SENSOR_PROFILES.keys())); win.cb_hms_prof.setCurrentText(DEFAULT_PROFILE)
    win.cb_hms_prof.currentTextChanged.connect(lambda v: win._set_hms("profile", v)); f.addRow(t("Sensor-Profil:"), win.cb_hms_prof)

    win.sl_hms_bg = FloatSlider(0.05, 0.50, win.hms_params.target_bg, 2); win.sl_hms_bg.valueChanged.connect(lambda v: win._set_hms("target_bg", v))
    f.addRow(t("Ziel-Hintergrund:"), win.sl_hms_bg)
    win.chk_hms_ad = QCheckBox(t("Adaptive Anchor (empfohlen)")); win.chk_hms_ad.setChecked(True)
    win.chk_hms_ad.toggled.connect(lambda v: win._set_hms("adaptive_anchor", v)); f.addRow(win.chk_hms_ad)

    b_solve = QPushButton(t("⚡ Optimalen Log D berechnen")); b_solve.clicked.connect(win._hms_auto_calc)
    f.addRow(b_solve)

    win.sl_hms_d = FloatSlider(0.0, 7.0, win.hms_params.log_d, 2); win.sl_hms_d.valueChanged.connect(lambda v: win._set_hms("log_d", v))
    f.addRow("Log D:", win.sl_hms_d)
    win.sl_hms_b = FloatSlider(0.1, 15.0, win.hms_params.protect_b, 2); win.sl_hms_b.valueChanged.connect(lambda v: win._set_hms("protect_b", v))
    f.addRow("Protect b:", win.sl_hms_b)
    win.sl_hms_cv = FloatSlider(1.0, 10.0, win.hms_params.convergence_power, 1); win.sl_hms_cv.valueChanged.connect(lambda v: win._set_hms("convergence_power", v))
    f.addRow(t("Lichter-Konvergenz:"), win.sl_hms_cv)

    win.hms_rtu_box = QWidget(); rl = QVBoxLayout(win.hms_rtu_box); rl.setContentsMargins(0, 0, 0, 0)
    win.lbl_hms_st = QLabel(t("Farbstrategie: Ausgewogen (0)"))
    win.sl_hms_st = QSlider(Qt.Horizontal); win.sl_hms_st.setRange(-100, 100); win.sl_hms_st.setFocusPolicy(Qt.NoFocus)
    win.sl_hms_st.valueChanged.connect(win._on_hms_strat)
    rl.addWidget(win.lbl_hms_st); rl.addWidget(win.sl_hms_st); f.addRow(win.hms_rtu_box)

    win.hms_sci_box = QWidget(); sf = QFormLayout(win.hms_sci_box); sf.setContentsMargins(0, 0, 0, 0)
    win.sl_hms_le = FloatSlider(0.0, 1.0, 0.0, 2); win.sl_hms_le.valueChanged.connect(lambda v: win._set_hms("linear_expansion", v))
    win.sl_hms_gr = FloatSlider(0.0, 1.0, 1.0, 2); win.sl_hms_gr.valueChanged.connect(lambda v: win._set_hms("color_grip", v))
    win.sl_hms_sh = FloatSlider(0.0, 3.0, 0.0, 2); win.sl_hms_sh.valueChanged.connect(lambda v: win._set_hms("shadow_convergence", v))
    sf.addRow("Linear Expansion:", win.sl_hms_le); sf.addRow("Color Grip:", win.sl_hms_gr); sf.addRow("Shadow Conv.:", win.sl_hms_sh)
    win.hms_sci_box.setVisible(False); f.addRow(win.hms_sci_box)

    row_hb = QHBoxLayout()
    b_apply = QPushButton(t("✔ HMS Stretch anwenden")); b_apply.setObjectName("GreenBtn"); b_apply.clicked.connect(win._apply_hms_full)
    b_def = QPushButton(t("↺ Standard")); b_def.clicked.connect(win._reset_hms)
    row_hb.addWidget(b_apply, 1); row_hb.addWidget(b_def); f.addRow(row_hb)
    win.stretch_tabs.addTab(t_hms, "VeraLux HMS")

    # Tab 1: Arcsinh / GHS (kompakt: Modus, Linked, Faktor bzw. D / b / SP / LP / HP)
    t_alt = QWidget(); fa = QFormLayout(t_alt)
    win.chk_alt_live = QCheckBox(t("Live-Vorschau aktiv (Leertaste = Vorher)")); win.chk_alt_live.setChecked(True)
    win.chk_alt_live.toggled.connect(lambda _: win._live_timer.start()); fa.addRow(win.chk_alt_live)

    win.cb_alt_mode = QComboBox(); win.cb_alt_mode.addItems(["GHS (Hyperbolic)", "Arcsinh"])
    win.cb_alt_mode.currentIndexChanged.connect(win._on_alt_mode)
    fa.addRow(t("Modus:"), win.cb_alt_mode)

    win.chk_alt_linked = QCheckBox(t("Farbkanäle verbunden (Linked)"))
    win.chk_alt_linked.setChecked(win.alt_params.linked)
    win.chk_alt_linked.toggled.connect(lambda v: win._set_alt("linked", v))
    fa.addRow(win.chk_alt_linked)

    # Arcsinh-Parameterbox
    win.alt_arc_box = QWidget(); af = QFormLayout(win.alt_arc_box); af.setContentsMargins(0, 0, 0, 0)
    win.sl_alt_fac = FloatSlider(5.0, 1000.0, win.alt_params.arcsinh_factor, 0)
    win.sl_alt_fac.valueChanged.connect(lambda v: win._set_alt("arcsinh_factor", v))
    af.addRow(t("Faktor:"), win.sl_alt_fac)
    win.alt_arc_box.setVisible(win.alt_params.engine == "arcsinh")
    fa.addRow(win.alt_arc_box)

    # GHS-Parameterbox (D, b, Symmetry Point, Shadow/Highlight Protect)
    win.alt_ghs_box = QWidget(); gf = QFormLayout(win.alt_ghs_box); gf.setContentsMargins(0, 0, 0, 0)
    win.sl_alt_d = FloatSlider(0.0, 10.0, win.alt_params.ghs_d, 2)
    win.sl_alt_d.valueChanged.connect(lambda v: win._set_alt("ghs_d", v))
    gf.addRow("Stretch (D):", win.sl_alt_d)

    win.sl_alt_b = FloatSlider(-2.0, 10.0, win.alt_params.ghs_b, 2)
    win.sl_alt_b.valueChanged.connect(lambda v: win._set_alt("ghs_b", v))
    gf.addRow(t("Form (b):"), win.sl_alt_b)

    r_sp = QHBoxLayout()
    win.sl_alt_sp = FloatSlider(0.0, 0.50, win.alt_params.ghs_sp, 3)
    win.sl_alt_sp.valueChanged.connect(lambda v: win._set_alt("ghs_sp", v))
    b_sp = QPushButton("⚡ SP"); b_sp.setFixedWidth(48); b_sp.setToolTip(t("Symmetry Point automatisch auf Himmel setzen"))
    b_sp.clicked.connect(win._alt_auto_sp)
    r_sp.addWidget(win.sl_alt_sp, 1); r_sp.addWidget(b_sp)
    gf.addRow("Symmetry (SP):", r_sp)

    win.sl_alt_lp = FloatSlider(0.0, 0.50, win.alt_params.ghs_lp, 3)
    win.sl_alt_lp.valueChanged.connect(lambda v: win._set_alt("ghs_lp", v))
    gf.addRow("Shadow Prot. (LP):", win.sl_alt_lp)

    win.sl_alt_hp = FloatSlider(0.50, 1.00, win.alt_params.ghs_hp, 2)
    win.sl_alt_hp.valueChanged.connect(lambda v: win._set_alt("ghs_hp", v))
    gf.addRow("Highl. Prot. (HP):", win.sl_alt_hp)
    win.alt_ghs_box.setVisible(win.alt_params.engine != "arcsinh")
    fa.addRow(win.alt_ghs_box)

    row_ab2 = QHBoxLayout()
    b_alt_ap = QPushButton(t("✔ Arcsinh / GHS anwenden")); b_alt_ap.setObjectName("GreenBtn"); b_alt_ap.clicked.connect(win._apply_alt_full)
    b_alt_def = QPushButton(t("↺ Standard")); b_alt_def.clicked.connect(win._reset_alt)
    row_ab2.addWidget(b_alt_ap, 1); row_ab2.addWidget(b_alt_def); fa.addRow(row_ab2)
    win.stretch_tabs.addTab(t_alt, "Arcsinh / GHS")

    # Tab 2: Statistical Stretch (Seti Astro v3.1.3)
    t_sas = QWidget(); fs = QFormLayout(t_sas)
    win.chk_sas_live = QCheckBox(t("Live-Vorschau aktiv (Leertaste = Vorher)")); win.chk_sas_live.setChecked(True)
    win.chk_sas_live.toggled.connect(lambda _: win._live_timer.start()); fs.addRow(win.chk_sas_live)

    win.sl_sas_med = FloatSlider(0.05, 0.50, win.sas_params.target_median, 2)
    win.sl_sas_med.valueChanged.connect(lambda v: win._set_sas("target_median", v))
    fs.addRow(t("Ziel-Median:"), win.sl_sas_med)

    win.sl_sas_sig = FloatSlider(1.00, 6.00, win.sas_params.blackpoint_sigma, 2)
    win.sl_sas_sig.valueChanged.connect(lambda v: win._set_sas("blackpoint_sigma", v))
    fs.addRow(t("Schwarzpunkt (σ):"), win.sl_sas_sig)

    win.chk_sas_noclip = QCheckBox(t("Kein Schwarzpunkt-Clipping"))
    win.chk_sas_noclip.setChecked(win.sas_params.no_black_clip)
    win.chk_sas_noclip.toggled.connect(lambda v: (win.sl_sas_sig.setEnabled(not v), win._set_sas("no_black_clip", v)))
    fs.addRow(win.chk_sas_noclip)

    win.chk_sas_linked = QCheckBox(t("Farbkanäle verbunden (Linked)"))
    win.chk_sas_linked.setChecked(win.sas_params.linked)
    win.chk_sas_linked.toggled.connect(lambda v: win._set_sas("linked", v))
    fs.addRow(win.chk_sas_linked)

    win.chk_sas_luma = QCheckBox(t("Luminance-Only Blend (farbtreu)"))
    win.chk_sas_luma.setChecked(win.sas_params.luma_only)
    win.chk_sas_luma.toggled.connect(lambda v: (
        win.sl_sas_lblend.setEnabled(v), win.cb_sas_lmode.setEnabled(v),
        win.chk_sas_linked.setEnabled(not v), win._set_sas("luma_only", v)
    ))
    fs.addRow(win.chk_sas_luma)
    win.chk_sas_linked.setEnabled(not win.sas_params.luma_only)

    win.sl_sas_lblend = FloatSlider(0.0, 1.0, win.sas_params.luma_blend, 2)
    win.sl_sas_lblend.setEnabled(win.sas_params.luma_only)
    win.sl_sas_lblend.valueChanged.connect(lambda v: win._set_sas("luma_blend", v))
    fs.addRow(t("Luma-Anteil:"), win.sl_sas_lblend)

    win.cb_sas_lmode = QComboBox(); win.cb_sas_lmode.addItems(["rec709", "rec601", "rec2020", "cie1931", "average"])
    win.cb_sas_lmode.setCurrentText(win.sas_params.luma_mode)
    win.cb_sas_lmode.setEnabled(win.sas_params.luma_only)
    win.cb_sas_lmode.currentTextChanged.connect(lambda v: win._set_sas("luma_mode", v))
    fs.addRow(t("Luma-Profil:"), win.cb_sas_lmode)

    win.chk_sas_hdr = QCheckBox(t("HDR Highlight Compress (Kernschutz)"))
    win.chk_sas_hdr.setChecked(win.sas_params.hdr_compress)
    win.chk_sas_hdr.toggled.connect(lambda v: (
        win.sl_sas_hdr_amt.setEnabled(v), win.sl_sas_hdr_knee.setEnabled(v),
        win._set_sas("hdr_compress", v)
    ))
    fs.addRow(win.chk_sas_hdr)

    win.sl_sas_hdr_amt = FloatSlider(0.0, 1.0, win.sas_params.hdr_amount, 2)
    win.sl_sas_hdr_amt.setEnabled(win.sas_params.hdr_compress)
    win.sl_sas_hdr_amt.valueChanged.connect(lambda v: win._set_sas("hdr_amount", v))
    fs.addRow(t("HDR Stärke:"), win.sl_sas_hdr_amt)

    win.sl_sas_hdr_knee = FloatSlider(0.10, 0.95, win.sas_params.hdr_knee, 2)
    win.sl_sas_hdr_knee.setEnabled(win.sas_params.hdr_compress)
    win.sl_sas_hdr_knee.valueChanged.connect(lambda v: win._set_sas("hdr_knee", v))
    fs.addRow("HDR Knee:", win.sl_sas_hdr_knee)

    win.chk_sas_crv = QCheckBox("Curves Boost")
    win.chk_sas_crv.setChecked(win.sas_params.apply_curves)
    win.chk_sas_crv.toggled.connect(lambda v: (win.sl_sas_crv.setEnabled(v), win._set_sas("apply_curves", v)))
    fs.addRow(win.chk_sas_crv)

    win.sl_sas_crv = FloatSlider(0.0, 0.60, win.sas_params.curves_boost, 2)
    win.sl_sas_crv.setEnabled(win.sas_params.apply_curves)
    win.sl_sas_crv.valueChanged.connect(lambda v: win._set_sas("curves_boost", v))
    fs.addRow(t("Curves Stärke:"), win.sl_sas_crv)

    row_sb = QHBoxLayout()
    b_sas_ap = QPushButton(t("✔ Statistical Stretch anwenden")); b_sas_ap.setObjectName("GreenBtn"); b_sas_ap.clicked.connect(win._apply_sas_full)
    b_sas_def = QPushButton(t("↺ Standard")); b_sas_def.clicked.connect(win._reset_sas)
    row_sb.addWidget(b_sas_ap, 1); row_sb.addWidget(b_sas_def); fs.addRow(row_sb)
    win.stretch_tabs.addTab(t_sas, "Statistical (SAS)")

    win.stretch_tabs.currentChanged.connect(lambda _: win.refresh_view())
    lay.addWidget(win.stretch_tabs)
    lay.addStretch(1)
    return w


def _page_8_polish(win) -> QWidget:
    w = QWidget(); lay = QVBoxLayout(w); lay.setContentsMargins(0, 0, 0, 0)
    win.polish_tabs = QTabWidget()

    # Tab 1: Paletten
    t_pal = QWidget(); fp = QFormLayout(t_pal)
    win.chk_nbn_live = QCheckBox(t("Live-Vorschau aktiv")); win.chk_nbn_live.toggled.connect(lambda _: win._live_timer.start())
    fp.addRow(win.chk_nbn_live)
    win.cb_nbn_pal = QComboBox(); win.cb_nbn_pal.addItems(NBN_PALETTES); win.cb_nbn_pal.currentTextChanged.connect(lambda v: win._set_nbn("palette", v))
    fp.addRow("Palette:", win.cb_nbn_pal)

    row_qp = QHBoxLayout()
    b_q1 = QPushButton(t("Dualband → Hubble (Weich)")); b_q1.setObjectName("GoldBtn")
    b_q1.clicked.connect(lambda: win._quick_nbn("HOO (Ha / OIII)", scnr=0.0, oiii=1.40, sii=1.00, blend=0.60, shadow=0.30, hl=1.15))
    b_q2 = QPushButton("Draco SHO → Hubble")
    b_q2.clicked.connect(lambda: win._quick_nbn("SHO (Hubble-Palette)", scnr=0.80, oiii=1.30, sii=1.20, blend=0.60, shadow=0.30, hl=1.10))
    row_qp.addWidget(b_q1); row_qp.addWidget(b_q2); fp.addRow(row_qp)

    win.cb_nbn_mode = QComboBox(); win.cb_nbn_mode.addItems(NBN_MODES); win.cb_nbn_mode.currentTextChanged.connect(lambda v: win._set_nbn("blend_mode", v))
    fp.addRow(t("Grün-Mischmodus:"), win.cb_nbn_mode)
    win.sl_nbn_blend = FloatSlider(0.0, 1.0, win.nbn_params.blend_amount, 2); win.sl_nbn_blend.valueChanged.connect(lambda v: win._set_nbn("blend_amount", v)); fp.addRow(t("Mischanteil:"), win.sl_nbn_blend)
    win.sl_nbn_oiii = FloatSlider(0.25, 4.0, win.nbn_params.oiii_boost, 2); win.sl_nbn_oiii.valueChanged.connect(lambda v: win._set_nbn("oiii_boost", v)); fp.addRow(t("OIII-Anhebung:"), win.sl_nbn_oiii)
    win.sl_nbn_sii = FloatSlider(0.25, 4.0, win.nbn_params.sii_boost, 2); win.sl_nbn_sii.valueChanged.connect(lambda v: win._set_nbn("sii_boost", v)); fp.addRow(t("SII-Anhebung:"), win.sl_nbn_sii)
    win.sl_nbn_scnr = FloatSlider(0.0, 1.0, win.nbn_params.scnr, 2); win.sl_nbn_scnr.valueChanged.connect(lambda v: win._set_nbn("scnr", v)); fp.addRow(t("SCNR (Grün):"), win.sl_nbn_scnr)
    win.sl_nbn_sh = FloatSlider(0.0, 1.0, win.nbn_params.shadow_point, 2); win.sl_nbn_sh.valueChanged.connect(lambda v: win._set_nbn("shadow_point", v)); fp.addRow(t("Schattenpunkt:"), win.sl_nbn_sh)
    win.sl_nbn_hl = FloatSlider(0.5, 4.0, win.nbn_params.highlight_reduction, 2); win.sl_nbn_hl.valueChanged.connect(lambda v: win._set_nbn("highlight_reduction", v)); fp.addRow(t("Lichter dämpfen:"), win.sl_nbn_hl)
    win.sl_nbn_br = FloatSlider(0.5, 4.0, win.nbn_params.brightness, 2); win.sl_nbn_br.valueChanged.connect(lambda v: win._set_nbn("brightness", v)); fp.addRow(t("Helligkeit:"), win.sl_nbn_br)
    win.cb_nbn_lt = QComboBox(); win.cb_nbn_lt.addItems(NBN_LIGHTNESS); win.cb_nbn_lt.currentTextChanged.connect(lambda v: win._set_nbn("lightness", v)); fp.addRow(t("Luminanz:"), win.cb_nbn_lt)

    row_nb = QHBoxLayout()
    b_ap_nbn = QPushButton(t("✔ Palette anwenden")); b_ap_nbn.setObjectName("GreenBtn"); b_ap_nbn.clicked.connect(win._apply_nbn_full)
    b_nb_def = QPushButton(t("↺ Standard")); b_nb_def.clicked.connect(win._reset_nbn)
    row_nb.addWidget(b_ap_nbn, 1); row_nb.addWidget(b_nb_def); fp.addRow(row_nb)
    win.polish_tabs.addTab(t_pal, t("Paletten"))

    # Tab 2: Feinschliff
    t_pol = QWidget(); lp = QVBoxLayout(t_pol)
    gp1 = QGroupBox(t("Hintergrund && Balance")); gp1l = QVBoxLayout(gp1)
    r_bal = QHBoxLayout()
    b_acb = QPushButton(t("Hintergrund neutralisieren")); b_acb.setObjectName("GoldBtn")
    b_acb.clicked.connect(lambda: win._apply_polish(t("Hintergrund neutralisieren"), lambda im, s: auto_color_balance(im)))
    b_scnr = QPushButton(t("Grünrauschen (SCNR)"))
    b_scnr.clicked.connect(lambda: win._apply_polish(t("Grünrauschen (SCNR)"), lambda im, s: remove_green_scnr(im, min(1.0, s * 2.0))))
    r_bal.addWidget(b_acb); r_bal.addWidget(b_scnr); gp1l.addLayout(r_bal)

    r_sky = QHBoxLayout()
    b_dk = QPushButton(t("Himmel abdunkeln")); b_dk.setObjectName("PrimaryBtn")
    b_dk.clicked.connect(lambda: win._apply_polish(t("Himmel abdunkeln"), lambda im, s: adjust_sky(im, True, s)))
    b_lt = QPushButton(t("Himmel aufhellen")); b_lt.setObjectName("PrimaryBtn")
    b_lt.clicked.connect(lambda: win._apply_polish(t("Himmel aufhellen"), lambda im, s: adjust_sky(im, False, s)))
    r_sky.addWidget(b_dk); r_sky.addWidget(b_lt); gp1l.addLayout(r_sky)
    lp.addWidget(gp1)

    gp2 = QGroupBox(t("Farbe && Struktur (stapelbar)")); gp2l = QVBoxLayout(gp2)
    win.sl_pol_str = FloatSlider(0.10, 1.50, 0.20, 2)
    r_st = QHBoxLayout()
    r_st.addWidget(QLabel(t("Stärke:")))
    r_st.addWidget(win.sl_pol_str, 1)
    b_pdef = QPushButton("↺"); b_pdef.setFixedWidth(34); b_pdef.setToolTip(t("Stärke auf Standard (0,20)"))
    b_pdef.clicked.connect(lambda: win.sl_pol_str.setValue(0.20))
    r_st.addWidget(b_pdef)
    gp2l.addLayout(r_st)

    r_mp = QHBoxLayout()
    b_ms = QPushButton(t("Maskierte Sättigung")); b_ms.setObjectName("PrimaryBtn")
    b_ms.clicked.connect(lambda: win._apply_polish(t("Maskierte Sättigung"), lambda im, s: masked_saturation(im, 0.55 * s)))
    b_pop = QPushButton(t("Lokaler Kontrast")); b_pop.setObjectName("PrimaryBtn")
    b_pop.clicked.connect(lambda: win._apply_polish(t("Lokaler Kontrast"), lambda im, s: make_it_pop(im, 0.45 * s)))
    r_mp.addWidget(b_ms); r_mp.addWidget(b_pop); gp2l.addLayout(r_mp)
    lp.addWidget(gp2)

    gp3 = QGroupBox(t("Farbverschiebungen (stapelbar)")); gp3l = QVBoxLayout(gp3)
    for btn_txt, key in (
        ("Gold- && Kupfertöne (Gelb → Kupfer)", "Yellow to Copper & Gold"),
        ("OIII-Betonung (Blau → Türkis)", "Blue to Teal"),
        ("Kontrast && Farb-Tiefe", "Dynamic Pop"),
        ("Wärmere Farbbalance", "Add Warmth"),
        ("Kühlere Farbbalance", "Cool Down"),
    ):
        txt_tr = t(btn_txt)
        log_tr = txt_tr.replace("&&", "&")
        b = QPushButton(txt_tr)
        b.clicked.connect(lambda _, lb=log_tr, pk=key: win._apply_polish(lb, lambda im, s, p=pk: apply_color_preset(im, p, s)))
        gp3l.addWidget(b)
    lp.addWidget(gp3); lp.addStretch(1)
    win.polish_tabs.addTab(t_pol, t("Feinschliff"))

    # Tab 3: VeraLux Curves
    t_cv = QWidget(); lcv = QVBoxLayout(t_cv)
    g_dom = QGridLayout(); win.cv_grp = QButtonGroup(win); win.cv_radios = {}
    for name, r, c in (("RGB/K", 0, 0), ("R", 0, 1), ("G", 0, 2), ("B", 0, 3), ("L", 1, 0), ("C", 1, 1), ("S", 1, 2)):
        rb = QRadioButton(name); win.cv_grp.addButton(rb); win.cv_radios[name] = rb
        rb.clicked.connect(lambda _, n=name: win._cv_change_channel(n))
        g_dom.addWidget(rb, r, c)
        if name == "RGB/K":
            rb.setChecked(True)
    lcv.addLayout(g_dom)

    win.curve_editor = CurveEditorWidget()
    win.curve_editor.curveChanged.connect(win._cv_on_curve_changed)
    lcv.addWidget(win.curve_editor)

    win.lbl_cv_clip = QLabel("Blacks: 0.00% | Whites: 0.00%"); win.lbl_cv_clip.setStyleSheet("font-size: 9.5pt; color: #a6aac2;")
    lcv.addWidget(win.lbl_cv_clip)

    r_rng = QHBoxLayout()
    win.chk_cv_rng = QCheckBox(t("Luminanz-Range")); win.chk_cv_rng.toggled.connect(win._cv_on_range_toggle)
    win.chk_cv_msk = QCheckBox(t("Maske zeigen")); win.chk_cv_msk.setEnabled(False); win.chk_cv_msk.toggled.connect(win._cv_on_show_mask)
    r_rng.addWidget(win.chk_cv_rng); r_rng.addWidget(win.chk_cv_msk); lcv.addLayout(r_rng)

    f_r = QFormLayout()
    win.sl_cv_min = QSlider(Qt.Horizontal); win.sl_cv_min.setRange(0, 100); win.sl_cv_min.setEnabled(False); win.sl_cv_min.setFocusPolicy(Qt.NoFocus)
    win.sl_cv_max = QSlider(Qt.Horizontal); win.sl_cv_max.setRange(0, 100); win.sl_cv_max.setValue(100); win.sl_cv_max.setEnabled(False); win.sl_cv_max.setFocusPolicy(Qt.NoFocus)
    win.sl_cv_fe = QSlider(Qt.Horizontal); win.sl_cv_fe.setRange(0, 100); win.sl_cv_fe.setValue(25); win.sl_cv_fe.setEnabled(False); win.sl_cv_fe.setFocusPolicy(Qt.NoFocus)
    win.sl_cv_min.valueChanged.connect(win._cv_on_range_sliders); win.sl_cv_max.valueChanged.connect(win._cv_on_range_sliders); win.sl_cv_fe.valueChanged.connect(win._cv_on_feather)
    f_r.addRow("Min:", win.sl_cv_min); f_r.addRow("Max:", win.sl_cv_max); f_r.addRow("Feather:", win.sl_cv_fe)
    lcv.addLayout(f_r)

    r_cvb = QHBoxLayout()
    b_cv_res = QPushButton(t("↺ Standard")); b_cv_res.clicked.connect(win._cv_reset_all)
    b_cv_ap = QPushButton(t("✔ Kurven anwenden")); b_cv_ap.setObjectName("GreenBtn"); b_cv_ap.clicked.connect(win._cv_apply_full)
    r_cvb.addWidget(b_cv_ap, 1); r_cvb.addWidget(b_cv_res); lcv.addLayout(r_cvb)
    win.polish_tabs.addTab(t_cv, t("Kurven"))

    # Tab 4: VeraLux Revela (À Trous Wavelets)
    t_rev = QWidget(); lrev = QVBoxLayout(t_rev)
    gr1 = QGroupBox(t("VeraLux Revela v1.0.2 (Wavelet-Details)")); fr1 = QFormLayout(gr1)
    win.chk_rev_live = QCheckBox(t("Live-Vorschau aktiv (Leertaste = Vorher)"))
    win.chk_rev_live.setChecked(True)
    win.chk_rev_live.toggled.connect(lambda _: win._live_timer.start())
    fr1.addRow(win.chk_rev_live)

    win.sl_rev_tex = FloatSlider(0.0, 1.0, win.rev_params.texture, 2)
    win.sl_rev_tex.valueChanged.connect(lambda v: win._set_rev("texture", v))
    fr1.addRow(t("Textur (Mikro-Kontrast):"), win.sl_rev_tex)

    win.sl_rev_str = FloatSlider(0.0, 1.0, win.rev_params.structure, 2)
    win.sl_rev_str.valueChanged.connect(lambda v: win._set_rev("structure", v))
    fr1.addRow(t("Struktur (3D-Volumen):"), win.sl_rev_str)
    lrev.addWidget(gr1)

    gr2 = QGroupBox(t("Schutz (Noise Gate && Sterne)")); fr2 = QFormLayout(gr2)
    win.sl_rev_shad = FloatSlider(0.0, 100.0, win.rev_params.shadow_authority, 0)
    win.sl_rev_shad.valueChanged.connect(lambda v: win._set_rev("shadow_authority", v))
    fr2.addRow("Shadow Authority:", win.sl_rev_shad)

    win.chk_rev_mask = QCheckBox(t("Schutzmaske anzeigen (Weiß = aktiv, Schwarz = geschützt)"))
    win.chk_rev_mask.toggled.connect(lambda _: win._live_timer.start())
    fr2.addRow(win.chk_rev_mask)

    win.chk_rev_star = QCheckBox(t("Sterne isolieren (keine dunklen Ringe)"))
    win.chk_rev_star.setChecked(win.rev_params.isolate_stars)
    win.chk_rev_star.toggled.connect(lambda v: win._set_rev("isolate_stars", v))
    fr2.addRow(win.chk_rev_star)

    lbl_rev = QLabel(t("Tipp: Maske einschalten und Shadow Authority so einstellen, bis der Hintergrund schwarz bleibt."))
    lbl_rev.setWordWrap(True); lbl_rev.setStyleSheet("color: #9ea3be; font-size: 9pt;")
    fr2.addRow(lbl_rev)

    r_rev = QHBoxLayout()
    b_rev_ap = QPushButton(t("✔ Revela anwenden")); b_rev_ap.setObjectName("GreenBtn")
    b_rev_ap.clicked.connect(win._apply_rev_full)
    b_rev_res = QPushButton(t("↺ Standard")); b_rev_res.clicked.connect(win._reset_rev)
    r_rev.addWidget(b_rev_ap, 1); r_rev.addWidget(b_rev_res)
    fr2.addRow(r_rev)
    lrev.addWidget(gr2); lrev.addStretch(1)
    win.polish_tabs.addTab(t_rev, "Revela")

    # Tab 5: KI Nach-Entrauschen & Nachschärfen (RC-Astro & Free: Cosmic Clarity / GraXpert)
    t_rc = QWidget(); lrc = QVBoxLayout(t_rc); lrc.setContentsMargins(4, 4, 4, 4)
    ai_tabs = QTabWidget()
    win.polish_ai_tabs = ai_tabs

    # Sub-Tab 0: RC-Astro (NoiseX / BlurX)
    t_rc_sub = QWidget(); lrcs = QVBoxLayout(t_rc_sub)
    gn = QGroupBox(t("NoiseXTerminator (Nach-Entrauschen)")); fn = QFormLayout(gn)
    win.sl_p_nxt_dn = FloatSlider(0.0, 1.0, 0.55, 2)
    win.sl_p_nxt_dt = FloatSlider(0.0, 1.0, 0.15, 2)
    fn.addRow("Denoise:", win.sl_p_nxt_dn); fn.addRow(t("Detail (falls unterstützt):"), win.sl_p_nxt_dt)
    r_np = QHBoxLayout()
    b_nl = QPushButton(t("Sanft (0.40)")); b_nl.clicked.connect(lambda: win._run_nxt(0.40, 0.15, "Polish NoiseX (0.40)", 7))
    b_nm = QPushButton(t("Mittel (0.65)")); b_nm.setObjectName("PrimaryBtn"); b_nm.clicked.connect(lambda: win._run_nxt(0.65, 0.15, "Polish NoiseX (0.65)", 7))
    r_np.addWidget(b_nl); r_np.addWidget(b_nm); fn.addRow(r_np)
    b_ngo = QPushButton(t("▶ NoiseX mit Reglerwerten starten"))
    b_ngo.clicked.connect(lambda: win._run_nxt(win.sl_p_nxt_dn.value(), win.sl_p_nxt_dt.value(), "Polish NoiseX", 7))
    fn.addRow(b_ngo); lrcs.addWidget(gn)

    gb = QGroupBox(t("BlurXTerminator (Nebel-Nachschärfung)")); fb = QFormLayout(gb)
    win.sl_p_bxt_ns = FloatSlider(0.0, 1.0, 0.35, 2); fb.addRow(t("Nicht-Sterne schärfen:"), win.sl_p_bxt_ns)
    b_bgo = QPushButton(t("▶ BlurX auf Nebel anwenden")); b_bgo.setObjectName("PrimaryBtn")
    b_bgo.clicked.connect(lambda: win._run_bxt(0.0, 0.0, win.sl_p_bxt_ns.value(), True, 2.0, "Polish BlurX", 7))
    fb.addRow(b_bgo); lrcs.addWidget(gb); lrcs.addStretch(1)
    ai_tabs.addTab(t_rc_sub, "RC-Astro")

    # Sub-Tab 1: Free (Cosmic Clarity AI4 & GraXpert AI)
    t_fr_sub = QWidget(); lfrs = QVBoxLayout(t_fr_sub)
    gf_dn = QGroupBox(t("Cosmic Clarity AI4 Denoise (Nach-Entrauschen)")); ff_dn = QFormLayout(gf_dn)
    win.grp_p_ccd = gf_dn
    win.sl_p_ccd_luma = FloatSlider(0.0, 1.0, 0.45, 2); ff_dn.addRow(t("Luma-Stärke:"), win.sl_p_ccd_luma)
    win.sl_p_ccd_col = FloatSlider(0.0, 1.0, 0.45, 2); ff_dn.addRow(t("Farb-Stärke:"), win.sl_p_ccd_col)
    win.cb_p_ccd_var = QComboBox(); win.cb_p_ccd_var.addItems(["Full", t("Lite (schneller, weniger VRAM)"), "Walking Noise"])
    ff_dn.addRow(t("Modell-Variante:"), win.cb_p_ccd_var)
    b_p_ccd = QPushButton(t("▶ Cosmic Clarity Denoise anwenden")); b_p_ccd.setObjectName("GoldBtn")
    b_p_ccd.clicked.connect(win._run_polish_cc_denoise); ff_dn.addRow(b_p_ccd)
    lfrs.addWidget(gf_dn)

    gf_gx = QGroupBox(t("GraXpert AI Denoise (extern)")); ff_gx = QFormLayout(gf_gx)
    win.grp_p_grax = gf_gx
    win.sl_p_grax_dn = FloatSlider(0.0, 1.0, 0.50, 2); ff_gx.addRow(t("Denoise-Stärke:"), win.sl_p_grax_dn)
    b_p_gx = QPushButton(t("▶ GraXpert Denoise anwenden"))
    b_p_gx.clicked.connect(win._run_polish_graxpert_denoise); ff_gx.addRow(b_p_gx)
    lfrs.addWidget(gf_gx)

    gf_sh = QGroupBox(t("Cosmic Clarity AI4 Sharpen (Nebel-Nachschärfung)")); ff_sh = QFormLayout(gf_sh)
    win.grp_p_ccs = gf_sh
    win.sl_p_ccs_ns = FloatSlider(0.0, 1.0, 0.35, 2); ff_sh.addRow(t("Nicht-Sterne schärfen:"), win.sl_p_ccs_ns)
    b_p_ccs = QPushButton(t("▶ Cosmic Clarity auf Nebel anwenden")); b_p_ccs.setObjectName("PrimaryBtn")
    b_p_ccs.clicked.connect(win._run_polish_cc_sharpen); ff_sh.addRow(b_p_ccs)
    lfrs.addWidget(gf_sh); lfrs.addStretch(1)
    ai_tabs.addTab(t_fr_sub, "Cosmic Clarity / GraXpert (Free)")

    lrc.addWidget(ai_tabs)
    win.polish_tabs.addTab(t_rc, "AI Denoise / Sharpen")

    win.polish_tabs.currentChanged.connect(lambda _: win.refresh_view())
    lay.addWidget(win.polish_tabs)
    return w


def _page_9_starcomposer(win) -> QWidget:
    w = QWidget(); lay = QVBoxLayout(w)
    g1 = QGroupBox("VeraLux StarComposer v2.1.1"); f = QFormLayout(g1)
    win.sc_view_cb = QComboBox(); win.sc_view_cb.addItems([t("Final (Nebel + Sterne)"), t("Nur Sterne"), t("Nur Sternlos")])
    win.sc_view_cb.currentIndexChanged.connect(lambda _: win._live_timer.start()); f.addRow(t("Ansicht:"), win.sc_view_cb)

    win.cb_sc_prof = QComboBox(); win.cb_sc_prof.addItems(list(SENSOR_PROFILES.keys())); win.cb_sc_prof.setCurrentText(DEFAULT_PROFILE)
    win.cb_sc_prof.currentTextChanged.connect(lambda v: win._set_sc("profile", v)); f.addRow(t("Sensor-Profil:"), win.cb_sc_prof)
    win.cb_sc_cm = QComboBox(); win.cb_sc_cm.addItems(["Planck (PSCM)", "Original"])
    win.cb_sc_cm.currentIndexChanged.connect(lambda idx: win._set_sc("color_mode", "Planck (PSCM)" if idx == 0 else "Beibehalten"))
    f.addRow(t("Sternfarben:"), win.cb_sc_cm)
    win.sl_sc_sat = FloatSlider(0.0, 2.5, win.sc_params.pscm_saturation, 2); win.sl_sc_sat.valueChanged.connect(lambda v: win._set_sc("pscm_saturation", v)); f.addRow(t("PSCM Sättigung:"), win.sl_sc_sat)
    win.sl_sc_logd = FloatSlider(1.0, 21.0, win.sc_params.log_d, 2); win.sl_sc_logd.valueChanged.connect(lambda v: win._set_sc("log_d", v)); f.addRow(t("Stern-Intensität (Log D):"), win.sl_sc_logd)
    win.sl_sc_hb = FloatSlider(1.0, 100.0, win.sc_params.hardness, 1); win.sl_sc_hb.valueChanged.connect(lambda v: win._set_sc("hardness", v)); f.addRow(t("Profil-Härte (b):"), win.sl_sc_hb)
    win.chk_sc_ad = QCheckBox("Adaptive Anchor"); win.chk_sc_ad.setChecked(True); win.chk_sc_ad.toggled.connect(lambda v: win._set_sc("adaptive_anchor", v)); f.addRow(win.chk_sc_ad)
    win.sl_sc_gr = FloatSlider(0.0, 1.0, win.sc_params.color_grip, 2); win.sl_sc_gr.valueChanged.connect(lambda v: win._set_sc("color_grip", v)); f.addRow("Color Grip:", win.sl_sc_gr)
    win.sl_sc_sh = FloatSlider(0.0, 3.0, win.sc_params.shadow_convergence, 2); win.sl_sc_sh.valueChanged.connect(lambda v: win._set_sc("shadow_convergence", v)); f.addRow("Shadow Conv.:", win.sl_sc_sh)
    win.sl_sc_lsr = FloatSlider(0.0, 1.0, win.sc_params.lsr, 2); win.sl_sc_lsr.valueChanged.connect(lambda v: win._set_sc("lsr", v)); f.addRow("Core Rejection (LSR):", win.sl_sc_lsr)
    win.sl_sc_red = FloatSlider(0.0, 1.0, win.sc_params.star_reduction, 2); win.sl_sc_red.valueChanged.connect(lambda v: win._set_sc("star_reduction", v)); f.addRow(t("Stern-Reduktion:"), win.sl_sc_red)
    win.sl_sc_hl = FloatSlider(0.0, 20.0, win.sc_params.optical_healing, 1); win.sl_sc_hl.valueChanged.connect(lambda v: win._set_sc("optical_healing", v)); f.addRow("Optical Healing:", win.sl_sc_hl)
    win.cb_sc_bl = QComboBox(); win.cb_sc_bl.addItems(["Screen", "Linear Add"]); win.cb_sc_bl.currentTextChanged.connect(lambda v: win._set_sc("blend", v)); f.addRow(t("Mischmodus:"), win.cb_sc_bl)

    r_ext = QHBoxLayout()
    b_ext_sl = QPushButton(t("Externes Sternlos…")); b_ext_sl.clicked.connect(win._sc_load_ext_starless)
    b_ext_st = QPushButton(t("Lineare Sterne…")); b_ext_st.clicked.connect(win._sc_load_ext_stars)
    b_def = QPushButton(t("↺ Standard")); b_def.clicked.connect(win._reset_sc)
    r_ext.addWidget(b_ext_sl); r_ext.addWidget(b_ext_st); r_ext.addWidget(b_def); f.addRow(r_ext)
    lay.addWidget(g1); lay.addStretch(1)
    return w


def _page_10_export(win) -> QWidget:
    w = QWidget(); lay = QVBoxLayout(w)
    g1 = QGroupBox(t("Feinzuschnitt & Rotation vor dem Export")); g1l = QVBoxLayout(g1)
    win.btn_exp_crop = QPushButton(t("✂ Freien Zuschnitt im Bild aufziehen"))
    win.btn_exp_crop.setCheckable(True); win.btn_exp_crop.setObjectName("PrimaryBtn")
    win.btn_exp_crop.toggled.connect(win._toggle_free_crop)
    g1l.addWidget(win.btn_exp_crop)

    f_ec = QFormLayout()
    win.cb_exp_lock = QComboBox()
    for lbl, val in ((t("Frei"), None), ("1:1", 1.0), ("3:2", 1.5), ("4:3", 4.0 / 3.0),
                     ("16:9", 16.0 / 9.0), ("4:5", 0.8), ("9:16", 9.0 / 16.0)):
        win.cb_exp_lock.addItem(lbl, val)
    win.cb_exp_lock.currentIndexChanged.connect(lambda _: win._on_crop_lock_changed(win.cb_exp_lock.currentData()))
    f_ec.addRow(t("Verhältnis-Sperre:"), win.cb_exp_lock)

    r_eang = QHBoxLayout()
    win.sl_exp_angle = FloatSlider(-45.0, 45.0, 0.0, 1)
    win.sl_exp_angle.valueChanged.connect(lambda v: win._set_pending_angle(v, from_ui=True))
    b_eang0 = QPushButton("↺"); b_eang0.setFixedWidth(34); b_eang0.setToolTip(t("Drehwinkel auf 0° zurücksetzen"))
    b_eang0.clicked.connect(lambda: win._set_pending_angle(0.0, from_ui=False))
    r_eang.addWidget(win.sl_exp_angle, 1); r_eang.addWidget(b_eang0)
    f_ec.addRow(t("Drehwinkel (°):"), r_eang)
    g1l.addLayout(f_ec)

    r_ar = QHBoxLayout()
    for txt, rw, rh in (("1:1", 1, 1), ("16:9", 16, 9), ("4:5", 4, 5), ("3:2", 3, 2)):
        b = QPushButton(txt); b.clicked.connect(lambda _, a=rw, c=rh: win._crop_aspect(a, c, step_idx=9))
        r_ar.addWidget(b)
    g1l.addLayout(r_ar)

    r_ca = QHBoxLayout()
    b_ok = QPushButton(t("✔ Auswahl anwenden")); b_ok.setObjectName("GreenBtn"); b_ok.clicked.connect(lambda: win._apply_pending_crop(step_idx=9))
    b_cl = QPushButton(t("✕ Verwerfen")); b_cl.clicked.connect(win._clear_pending_crop)
    r_ca.addWidget(b_ok); r_ca.addWidget(b_cl); g1l.addLayout(r_ca)
    lay.addWidget(g1)

    gb = QGroupBox(t("Letzter Schliff (Schärfen)")); gbl = QVBoxLayout(gb)
    win.grp_exp_sharpen = gb
    exp_tabs = QTabWidget()
    win.exp_sharp_tabs = exp_tabs

    t_ebxt = QWidget(); fb = QFormLayout(t_ebxt)
    win.sl_exp_bxt_st = FloatSlider(0.0, 0.50, 0.15, 2)
    win.sl_exp_bxt_ha = FloatSlider(-0.50, 0.50, 0.00, 2)
    win.sl_exp_bxt_ns = FloatSlider(0.0, 0.80, 0.25, 2)
    fb.addRow(t("Sterne schärfen:"), win.sl_exp_bxt_st)
    fb.addRow(t("Sternhalos (− / +):"), win.sl_exp_bxt_ha)
    fb.addRow(t("Nebel / Detail:"), win.sl_exp_bxt_ns)
    r_bp = QHBoxLayout()
    b_bs = QPushButton(t("Sanft")); b_bs.clicked.connect(lambda: win._run_final_bxt(0.10, 0.0, 0.15))
    b_bn = QPushButton(t("▶ Mit Reglern anwenden")); b_bn.setObjectName("GoldBtn")
    b_bn.clicked.connect(lambda: win._run_final_bxt(win.sl_exp_bxt_st.value(), win.sl_exp_bxt_ha.value(), win.sl_exp_bxt_ns.value()))
    r_bp.addWidget(b_bs); r_bp.addWidget(b_bn); fb.addRow(r_bp)
    exp_tabs.addTab(t_ebxt, "BlurXTerminator")

    t_ecc = QWidget(); fc = QFormLayout(t_ecc)
    win.sl_exp_cc_st = FloatSlider(0.0, 0.80, 0.20, 2)
    win.sl_exp_cc_ns = FloatSlider(0.0, 0.80, 0.25, 2)
    fc.addRow(t("Sterne schärfen:"), win.sl_exp_cc_st)
    fc.addRow(t("Nebel / Detail:"), win.sl_exp_cc_ns)
    r_cp = QHBoxLayout()
    b_cs = QPushButton(t("Sanft")); b_cs.clicked.connect(lambda: win._run_final_cc_sharpen(0.15, 0.15))
    b_cn = QPushButton(t("▶ Mit Reglern anwenden")); b_cn.setObjectName("GoldBtn")
    b_cn.clicked.connect(lambda: win._run_final_cc_sharpen(win.sl_exp_cc_st.value(), win.sl_exp_cc_ns.value()))
    r_cp.addWidget(b_cs); r_cp.addWidget(b_cn); fc.addRow(r_cp)
    exp_tabs.addTab(t_ecc, "Cosmic Clarity (Free)")

    gbl.addWidget(exp_tabs)
    lay.addWidget(gb)

    g2 = QGroupBox(t("Fertiges Bild speichern")); g2l = QGridLayout(g2)
    for i, (txt, ext) in enumerate((("💾 16-Bit TIFF", "tif"), ("💾 32-Bit FITS", "fits"),
                                    ("💾 PNG (Web)", "png"), ("💾 JPEG (95%)", "jpg"))):
        b = QPushButton(txt)
        if i == 0:
            b.setObjectName("GreenBtn")
        b.clicked.connect(lambda _, e=ext: win._export_image("final", e))
        g2l.addWidget(b, i // 2, i % 2)
    lay.addWidget(g2)

    g3 = QGroupBox(t("Einzel-Ebenen speichern")); g3l = QVBoxLayout(g3)
    b_sl = QPushButton(t("Sternlose Version speichern (16-Bit TIFF)…")); b_sl.clicked.connect(lambda: win._export_image("starless", "tif"))
    b_st = QPushButton(t("Nur gestretchte Sterne speichern (16-Bit TIFF)…")); b_st.clicked.connect(lambda: win._export_image("stars", "tif"))
    g3l.addWidget(b_sl); g3l.addWidget(b_st)
    lay.addWidget(g3)

    g4 = QGroupBox(t("Projekt abschließen")); g4l = QVBoxLayout(g4)
    b_new = QPushButton(t("🔄 Neues Bild bearbeiten (Startzustand)"))
    b_new.setObjectName("PrimaryBtn")
    b_new.clicked.connect(win._new_project)
    g4l.addWidget(b_new)
    lay.addWidget(g4); lay.addStretch(1)
    return w