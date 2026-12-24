# SmartStretch — Stretch, Polish, Curves, Revela & StarComposer Mixin (Steps 7–9)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations
import copy
from pathlib import Path
from typing import Callable, Tuple
import cv2
import numpy as np

from PySide6.QtGui import QColor
from PySide6.QtWidgets import QFileDialog, QMessageBox

from core.arcsinh_stretch_engine import ALT_STRETCH_PRESETS, alt_stretch, apply_alt_preset, estimate_ghs_sp
from core.astro_core import AstroImage, read_any_image, read_fits, resize_proxy
from core.revela_engine import revela_process
from core.stat_stretch_engine import stat_stretch
from core.veralux_engines import (
    STRETCH_PRESETS, CurvesCore, analyze_core_hdr, apply_nbn, apply_stretch_preset,
    extract_sho_lines, field_white_balance, hms_auto_solve, hms_stretch, tame_core_hdr,
)
from gui.workflow_actions import DISPLAY_SIDE, LIVE_PROXY_SIDE, to_hwc3
from utils.i18n import t


class StretchPolishActionsMixin:
    """Kapselt alle Aktionen der Schritte 7 (Stretch/HDR), 8 (Farbe/Curves/Revela) & 9 (StarComposer)."""

    # =========================================================================
    # SCHRITT 7: CORE HDR, 6ER GALERIE, VERALUX HMS, ARCSINH/GHS & SAS
    # =========================================================================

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
                self.chk_hdr_live.blockSignals(True); self.chk_hdr_live.setChecked(True); self.chk_hdr_live.blockSignals(False)
            self._live_timer.start()

    def _on_hdr_toggled(self) -> None:
        if self.current_step == 6:
            self._live_timer.start()

    def _apply_hdr_core(self) -> None:
        if self.ho_img is None:
            return
        if self.is_stretched and QMessageBox.question(
            self, t("Bild ist schon gestreckt"),
            t("Kern zähmen (HDR) wirkt am besten vor dem Stretch auf linearen Daten. Trotzdem anwenden?")
        ) != QMessageBox.Yes:
            return
        p, ho, so = copy.deepcopy(self.hdr_params), self.ho_img, self.so_img

        def work(log, prog, cancelled):
            log(f"Core HDR ({p.strength:.0f}%, core area {p.core_pct:.1f}%)…")
            return tame_core_hdr(ho, p), (tame_core_hdr(so, p) if so is not None else None)

        def done(res):
            self.chk_hdr_live.blockSignals(True); self.chk_hdr_live.setChecked(False); self.chk_hdr_live.blockSignals(False)
            self.lines_full = self.lines_display = self.lines_small = None
            self._set_workspace_images(res[0], res[1], f"Core HDR ({p.strength:.0f}%)", 6)
            if not self.is_stretched:
                self.completed_steps.discard(6)
                self._update_pills()

        self._run_async(work, done)

    def _open_stretch_gallery(self) -> None:
        if self.ho_small is None:
            return
        if self.is_stretched and QMessageBox.question(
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
        for chk in (self.chk_hdr_live, self.chk_hms_live, self.chk_alt_live, self.chk_sas_live):
            chk.blockSignals(True); chk.setChecked(False); chk.blockSignals(False)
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
                return apply_alt_preset(ho_in, preset_id, linked=eff_linked), (apply_alt_preset(so_in, preset_id, linked=eff_linked) if so_in is not None else None)
            return apply_stretch_preset(ho_in, preset_id, linked=eff_linked, profile=prof), (apply_stretch_preset(so_in, preset_id, linked=eff_linked, profile=prof) if so_in is not None else None)

        lbl = f"HDR + Stretch: {title}" if use_hdr else f"Stretch: {title}"
        self._run_async(work, lambda res: self._finish_stretch(res[0], res[1], lbl))

    def _set_hms(self, name: str, val) -> None:
        setattr(self.hms_params, name, val)
        if self.current_step == 6 and self.stretch_tabs.currentIndex() == 0 and self.chk_hms_live.isChecked():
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

    def _set_sas(self, name: str, val) -> None:
        setattr(self.sas_params, name, val)
        if self.current_step == 6 and self.stretch_tabs.currentIndex() == 2 and self.chk_sas_live.isChecked():
            self._live_timer.start()

    def _ask_hdr_before_stretch(self) -> Tuple[bool, bool]:
        if self.chk_hdr_live.isChecked() and self.hdr_params.strength > 0.5:
            ans = QMessageBox.question(
                self, t("Aktive Kern-Zähmung mit anwenden?"),
                t("Die Live-Vorschau für „Kern zähmen (HDR)“ ist noch aktiv.\n\n"
                  "Soll die Kern-Zähmung vor dem Stretch in voller Auflösung mit angewendet werden?"),
                QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel, QMessageBox.Yes,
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
            ho_in, so_in = (tame_core_hdr(ho, hdr_p), tame_core_hdr(so, hdr_p) if so is not None else None) if use_hdr else (ho, so)
            log(f"Applying VeraLux HMS (Log D={p.log_d:.2f}, b={p.protect_b:.2f}) at full resolution…")
            ho_s = hms_stretch(ho_in, p)
            so_s = None
            if so_in is not None:
                p_so = copy.deepcopy(p); p_so.log_d = hms_auto_solve(so_in, p_so)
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
            ho_in, so_in = (tame_core_hdr(ho, hdr_p), tame_core_hdr(so, hdr_p) if so is not None else None) if use_hdr else (ho, so)
            log(f"Applying {p.engine.upper()} stretch at full resolution…")
            return alt_stretch(ho_in, p), (alt_stretch(so_in, p) if so_in is not None else None)

        desc = f"Arcsinh ({p.arcsinh_factor:.0f})" if p.engine == "arcsinh" else f"GHS (D={p.ghs_d:.2f}, b={p.ghs_b:.2f})"
        lbl = f"HDR + {desc}" if use_hdr else desc
        self._run_async(work, lambda res: self._finish_stretch(res[0], res[1], lbl))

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
            ho_in, so_in = (tame_core_hdr(ho, hdr_p), tame_core_hdr(so, hdr_p) if so is not None else None) if use_hdr else (ho, so)
            log(f"Applying Statistical Stretch (Median={p.target_median:.2f}, Luma={p.luma_blend:.2f})…")
            return stat_stretch(ho_in, p), (stat_stretch(so_in, p) if so_in is not None else None)

        lbl = f"HDR + Statistical (M {p.target_median:.2f})" if use_hdr else f"Statistical Stretch (M {p.target_median:.2f})"
        self._run_async(work, lambda res: self._finish_stretch(res[0], res[1], lbl))

    # =========================================================================
    # SCHRITT 8: PALETTEN, FEINSCHLIFF, VERALUX CURVES & REVELA
    # =========================================================================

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
        p = self.nbn_params
        p.palette, p.blend_mode, p.scnr, p.oiii_boost, p.sii_boost = palette, "Mode1 (Linear)", scnr, oiii, sii
        p.blend_amount, p.shadow_point, p.highlight_reduction = blend, shadow, hl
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
            self.chk_rev_live.blockSignals(True); self.chk_rev_live.setChecked(True); self.chk_rev_live.blockSignals(False)
        if self.current_step == 7 and self.polish_tabs.currentIndex() == 3:
            self._live_timer.start()

    def _apply_rev_full(self) -> None:
        if self.ho_img is None:
            return
        if self.rev_params.texture <= 1e-4 and self.rev_params.structure <= 1e-4:
            self.log("Revela: Texture and Structure are both 0 – nothing to apply.")
            return
        img, p = self.ho_img, copy.deepcopy(self.rev_params)

        def done(res):
            self.chk_rev_mask.blockSignals(True); self.chk_rev_mask.setChecked(False); self.chk_rev_mask.blockSignals(False)
            self.rev_params.texture = 0.0; self.rev_params.structure = 0.0; self._sync_rev_ui()
            self._set_workspace_images(res, None, f"VeraLux Revela (T {p.texture:.2f} / S {p.structure:.2f})", 7)
            self._cv_refresh_histograms()

        self._run_async(lambda log, prog, c: (log(f"Rendering VeraLux Revela…"), revela_process(img, p, return_mask=False))[1], done)

    def _apply_polish(self, label: str, fn: Callable) -> None:
        if self.ho_img is None:
            return
        img, strength = self.ho_img, self.sl_pol_str.value()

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
        hwc = to_hwc3(self.ho_small)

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
        p = [float(self.ho_small.data[c, iy, ix]) for c in range(3)] if self.ho_small.channels >= 3 else [float(self.ho_small.data[0, iy, ix])] * 3
        c = self.cv_chan
        if c == "RGB/K": val = sum(p) / 3.0
        elif c in ("R", "G", "B"): val = p[("R", "G", "B").index(c)]
        elif c == "L": val = 0.2126 * p[0] + 0.7152 * p[1] + 0.0722 * p[2]
        elif c == "S": val = (max(p) - min(p)) / max(p) if max(p) > 0 else 0.0
        else: val = max(p) - min(p)
        self.curve_editor.set_pipette(val)

    # =========================================================================
    # SCHRITT 9: STARCOMPOSER
    # =========================================================================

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