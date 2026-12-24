# SmartStretch — Workflow Actions Mixin (Steps 1–6 & 10: I/O, Crop/Rotate, Gradient, AI & Export)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations
import copy
import math
from pathlib import Path
from typing import Callable, List, Optional
import numpy as np

from PySide6.QtGui import QImage
from PySide6.QtWidgets import QFileDialog, QMessageBox

from core.astro_core import (
    AstroImage, CropRect, apply_crop, read_any_image, read_fits,
    render_rgb8, resize_proxy, scan_fits_hdus, union_crop, write_fits, write_tiff16,
)
from core.autocrop_engine import hybrid_auto_crop
from core.cosmic_clarity_engine import (
    CCDenoiseParams, CCSharpenParams, cc_denoise, cc_sharpen,
    download_cc_models, inspect_cc_status, mtf_pre_stretch, mtf_unstretch,
)
from core.external_tools import (
    build_bxt_args, build_nxt_args, inspect_rc_params, run_astap_solve,
    run_graxpert, run_graxpert_denoise, run_rc_astro, run_starnet,
)
from core.gradient_engine import run_auto_gradient
from core.srgc_engine import inspect_wcs, run_srgc
from core.veralux_engines import (
    crop_by_aspect, field_white_balance, largest_rotated_crop,
    linear_background_neutralize, linear_star_white_balance,
    render_star_composer, rotate_free,
)
from utils.i18n import t

DISPLAY_SIDE = 2400
LIVE_PROXY_SIDE = 1200


def to_hwc3(img: AstroImage) -> np.ndarray:
    """Wandelt 1-Kanal- oder 3-Kanal-AstroImage sicher in float32 (H, W, 3) um."""
    if img.channels >= 3:
        return np.ascontiguousarray(img.data[:3].transpose(1, 2, 0), dtype=np.float32)
    return np.ascontiguousarray(np.dstack([img.data[0]] * 3), dtype=np.float32)


class WorkflowActionsMixin:
    """Kapselt alle Verarbeitungs-Aktionen der Schritte 1–6 & 10 für MainWindow."""

    # =========================================================================
    # SCHRITT 1: LADEN & PROJEKT-RESET
    # =========================================================================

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

    # =========================================================================
    # SCHRITT 2: ZUSCHNITT, FREIE ROTATION & GEOMETRIE
    # =========================================================================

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
        if self.ho_img is not None and abs(ang) >= 0.1 and self.pending_crop.is_empty:
            self._set_crop_spins(largest_rotated_crop(self.ho_img.width, self.ho_img.height, ang))

    def _toggle_free_crop(self, on: bool) -> None:
        self.viewer.set_free_crop_mode(on)
        if on:
            self.log("Free crop active: drag to draw, pull corners/edges to resize, drag outside to rotate.")

    def _on_free_crop_drawn(self, l: int, t_px: int, r: int, b: int) -> None:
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

    # =========================================================================
    # SCHRITT 3: AUTOGRADIENT, SRGC, ASTAP PLATE-SOLVE, FARBBALANCE & GRAXPERT
    # =========================================================================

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
        fov = float(self.sp_astap_fov.value())
        if fov <= 0.0 and ho.header is not None:
            try:
                fl = float(ho.header.get("FOCALLEN", 0) or 0)
                px = float(ho.header.get("XPIXSZ", ho.header.get("PIXSIZE1", 0)) or 0)
                if fl > 10.0 and px > 0.1:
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
                self.log(f"✔ ASTAP WCS saved: {info}")

        self._run_async(work, done)

    def _run_linear_bg_neutralize(self) -> None:
        if self.ho_img is None:
            return
        ho, so = self.ho_img, self.so_img
        self._run_async(
            lambda log, prog, c: (log("Neutralizing linear background (2–18% sky luminance)…"),
                                  (linear_background_neutralize(ho), linear_background_neutralize(so) if so is not None else None))[1],
            lambda res: self._set_workspace_images(res[0], res[1], "Linear Background Neutralize", 2),
        )

    def _run_linear_star_wb(self) -> None:
        if self.ho_img is None:
            return
        ho, so = self.ho_img, self.so_img
        self._run_async(
            lambda log, prog, c: (log("Calibrating white balance on unsaturated field stars…"),
                                  (linear_star_white_balance(ho), linear_star_white_balance(so) if so is not None else None))[1],
            lambda res: self._set_workspace_images(res[0], res[1], "Star White Balance (Linear)", 2),
        )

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

    # =========================================================================
    # SCHRITTE 4–6, 8 & 10: RC-ASTRO, COSMIC CLARITY AI4, GRAXPERT & STARNET++
    # =========================================================================

    def _log_rc_flags(self, product: str) -> None:
        params = inspect_rc_params(self.rc_astro_path, product)
        if not params:
            self.log(f"Could not read flags from rc-astro {product} --json (check path).")
            return
        self.log(f"Detected {product.upper()} flags: " + ", ".join(f"{p['flag']} ({p.get('type')})" for p in params if p.get("flag")))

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
            src = render_star_composer(ho, stars, bal, sp)[0] if (stars is not None and stars.width == ho.width and stars.height == ho.height) else ho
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

    def _download_cc_models(self) -> None:
        target = Path(self.cc_models_dir)
        if QMessageBox.question(
            self, t("Cosmic Clarity AI4 Modelle herunterladen"),
            t("Möchtest du das Cosmic-Clarity-AI4-Archiv (~2.4 GB von HuggingFace) herunterladen und die Sharpen-/Denoise-Modelle hier installieren?\n\n{path}\n\n"
              "(Tipp: Falls du Cosmic Clarity bereits in Siril nutzt, kannst du den Ordner einfach direkt in ⚙ Einstellungen auswählen!)", path=str(target))
        ) != QMessageBox.Yes:
            return
        self._run_async(
            lambda log, prog, c: download_cc_models(target, log=log, progress=prog, is_cancelled=c),
            lambda count: (self._refresh_cc_status(), self.log(f"✔ Cosmic Clarity AI4: {count} ONNX models installed in {target}"),
                           QMessageBox.information(self, "Cosmic Clarity AI4", t("{n} ONNX-Modelle erfolgreich installiert!", n=count))),
        )

    def _run_cc_sharpen(self) -> None:
        if self.ho_img is None:
            return
        p = CCSharpenParams(
            mode=self.cb_ccs_mode.currentText(), stellar_amount=self.sl_ccs_st.value(),
            nonstellar_amount=self.sl_ccs_ns.value(), auto_psf=self.chk_ccs_auto.isChecked(),
            nonstellar_psf=self.sl_ccs_psf.value(), separate_channels=self.chk_ccs_sep.isChecked(),
            temp_stretch=self.chk_ccs_str.isChecked(), use_gpu=self.cc_use_gpu,
        )
        mdir, ho, so = Path(self.cc_models_dir), self.ho_img, self.so_img
        self._run_async(
            lambda log, prog, c: (
                cc_sharpen(ho, p, mdir, progress=lambda x: prog(x * (0.5 if so else 1.0)), log=log, is_cancelled=c),
                cc_sharpen(so, p, mdir, progress=lambda x: prog(0.5 + 0.5 * x), log=log, is_cancelled=c) if so is not None else None,
            ),
            lambda res: self._set_workspace_images(res[0], res[1], f"Cosmic Clarity Sharpen ({p.mode})", 3),
        )

    def _run_cc_denoise(self) -> None:
        if self.ho_img is None:
            return
        var_map = {0: "full", 1: "lite", 2: "walking"}
        p = CCDenoiseParams(
            mode=self.cb_ccd_mode.currentText(), strength=self.sl_ccd_luma.value(),
            color_strength=self.sl_ccd_col.value(), variant=var_map.get(self.cb_ccd_var.currentIndex(), "full"),
            temp_stretch=self.chk_ccd_str.isChecked(), use_gpu=self.cc_use_gpu,
        )
        mdir, ho, so = Path(self.cc_models_dir), self.ho_img, self.so_img
        self._run_async(
            lambda log, prog, c: (
                cc_denoise(ho, p, mdir, progress=lambda x: prog(x * (0.5 if so else 1.0)), log=log, is_cancelled=c),
                cc_denoise(so, p, mdir, progress=lambda x: prog(0.5 + 0.5 * x), log=log, is_cancelled=c) if so is not None else None,
            ),
            lambda res: self._set_workspace_images(res[0], res[1], f"Cosmic Clarity Denoise ({p.variant})", 4),
        )

    def _run_graxpert_denoise(self, strength: float) -> None:
        if self.ho_img is None or self.work_dir is None:
            return
        exe, wd, ho, so = self.graxpert_path, self.work_dir, self.ho_img, self.so_img

        def work(log, prog, cancelled):
            wd.mkdir(parents=True, exist_ok=True)
            in_ho = wd / "tmp_grax_dn_ho.fits"; write_fits(ho, in_ho)
            ho_c = read_fits(run_graxpert_denoise(exe, in_ho, wd / "tmp_grax_dn_ho_out", strength, log, cancelled))
            so_c = None
            if so is not None:
                in_so = wd / "tmp_grax_dn_so.fits"; write_fits(so, in_so)
                so_c = read_fits(run_graxpert_denoise(exe, in_so, wd / "tmp_grax_dn_so_out", strength, log, cancelled))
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
            hwc = to_hwc3(img)
            need_st = float(np.median(hwc - float(hwc.min()))) < 0.125
            st_hwc, omin, omeds = mtf_pre_stretch(hwc, 0.25) if need_st else (hwc, 0.0, [])
            in_tif, out_tif = wd / f"tmp_sn_in_{tag}.tif", wd / f"tmp_sn_out_{tag}.tif"
            write_tiff16(AstroImage(data=np.ascontiguousarray(st_hwc.transpose(2, 0, 1)), header=img.header), in_tif)
            run_starnet(exe, in_tif, out_tif, stride, log, cancelled)
            sl_hwc = to_hwc3(read_any_image(out_tif))
            if need_st:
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
            mode="full", strength=self.sl_p_ccd_luma.value(), color_strength=self.sl_p_ccd_col.value(),
            variant=var_map.get(self.cb_p_ccd_var.currentIndex(), "full"), temp_stretch=False, use_gpu=self.cc_use_gpu,
        )
        mdir, img = Path(self.cc_models_dir), self.ho_img
        self._run_async(
            lambda log, prog, c: cc_denoise(img, p, mdir, progress=prog, log=log, is_cancelled=c),
            lambda res: (self.chk_nbn_live.setChecked(False) if self.chk_nbn_live.isChecked() else None,
                         self._set_workspace_images(res, None, f"Polish Cosmic Clarity Denoise ({p.variant})", 7),
                         self._cv_refresh_histograms()),
        )

    def _run_polish_graxpert_denoise(self) -> None:
        if self.ho_img is None or self.work_dir is None:
            return
        exe, wd, img, strength = self.graxpert_path, self.work_dir, self.ho_img, self.sl_p_grax_dn.value()

        def work(log, prog, cancelled):
            wd.mkdir(parents=True, exist_ok=True)
            in_p = wd / "tmp_p_grax_dn_in.fits"; write_fits(img, in_p)
            return read_fits(run_graxpert_denoise(exe, in_p, wd / "tmp_p_grax_dn_out", strength, log, cancelled))

        self._run_async(
            work,
            lambda res: (self.chk_nbn_live.setChecked(False) if self.chk_nbn_live.isChecked() else None,
                         self._set_workspace_images(res, None, f"Polish GraXpert Denoise ({strength:.2f})", 7),
                         self._cv_refresh_histograms()),
        )

    def _run_polish_cc_sharpen(self) -> None:
        if self.ho_img is None:
            return
        ns = self.sl_p_ccs_ns.value()
        p = CCSharpenParams(mode="Non-Stellar Only", stellar_amount=0.0, nonstellar_amount=ns,
                            auto_psf=True, temp_stretch=False, use_gpu=self.cc_use_gpu)
        mdir, img = Path(self.cc_models_dir), self.ho_img
        self._run_async(
            lambda log, prog, c: cc_sharpen(img, p, mdir, progress=prog, log=log, is_cancelled=c),
            lambda res: (self.chk_nbn_live.setChecked(False) if self.chk_nbn_live.isChecked() else None,
                         self._set_workspace_images(res, None, f"Polish Cosmic Clarity Sharpen ({ns:.2f})", 7),
                         self._cv_refresh_histograms()),
        )

    def _run_final_cc_sharpen(self, st: float, ns: float) -> None:
        if self.ho_img is None:
            return
        mdir = Path(self.cc_models_dir)
        ho, stars, bal, sp = self.ho_img, self.linear_stars, self.stars_balance, copy.deepcopy(self.sc_params)
        mode = "Both" if (st > 0.005 and ns > 0.005) else ("Stellar Only" if st > 0.005 else "Non-Stellar Only")
        p = CCSharpenParams(mode=mode, stellar_amount=st, nonstellar_amount=ns,
                            auto_psf=True, temp_stretch=False, use_gpu=self.cc_use_gpu)

        def work(log, prog, cancelled):
            src = render_star_composer(ho, stars, bal, sp)[0] if (stars is not None and stars.width == ho.width and stars.height == ho.height) else ho
            return cc_sharpen(src, p, mdir, progress=prog, log=log, is_cancelled=cancelled)

        def done(res):
            self.linear_stars = self.linear_stars_display = self.linear_stars_small = None
            self._stars_ver += 1
            self._set_workspace_images(res, None, f"Final Cosmic Clarity ({st:.2f}/{ns:.2f})", 9)

        self._run_async(work, done)

    # =========================================================================
    # SCHRITT 10 & QUICK-SAVE EXPORT
    # =========================================================================

    def _save_image_via_dialog(self, img_or_fn, suggested_stem: str, prefer_fits: bool, tag: str) -> None:
        filters = ["32-Bit FITS (*.fits)", "16-Bit TIFF (*.tif)", "PNG (*.png)", "JPEG 95% (*.jpg)"]
        if not prefer_fits:
            filters = [filters[1], filters[0], filters[2], filters[3]]
        default_ext = "fits" if prefer_fits else "tif"
        start_dir = Path(self.last_export_dir) if Path(self.last_export_dir).is_dir() else (self.output_dir or Path.home())
        p, sel_filter = QFileDialog.getSaveFileName(self, t("Stand speichern"), str(start_dir / f"{suggested_stem}.{default_ext}"), ";;".join(filters))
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
                    f"{self.output_name}_step{step_num:02d}_final", False, f"step {step_num}",
                )
                return
        src = self.so_img if use_so else self.ho_img
        suffix = f"_step{step_num:02d}_SO" if use_so else f"_step{step_num:02d}"
        self._save_image_via_dialog(src, f"{self.output_name}{suffix}", not self.is_stretched, f"step {step_num}")

    def _export_history_entry(self, idx: int) -> None:
        if not (0 <= idx < len(self.history.entries)):
            return
        entry = self.history.entries[idx]
        stem = f"{self.output_name}_h{idx:02d}_s{entry.step_idx + 1:02d}"
        self._save_image_via_dialog(
            lambda p=entry.ho_path: read_fits(p), stem, not entry.is_stretched, f"state #{idx} ({entry.label})",
        )

    def _export_image(self, what: str, ext: str) -> None:
        if self.ho_img is None:
            return
        if what == "stars" and self.linear_stars is None:
            QMessageBox.information(self, t("Hinweis"), t("Keine separaten linearen Sterne vorhanden (evtl. schon durch Final BlurX eingebacken)."))
            return
        suffix = {"final": "_final", "starless": "_starless", "stars": "_stars"}[what]
        filt_map = {"tif": "16-Bit TIFF (*.tif)", "fits": "32-Bit FITS (*.fits)", "png": "PNG (*.png)", "jpg": "JPEG (*.jpg)"}
        start_dir = Path(self.last_export_dir) if Path(self.last_export_dir).is_dir() else (self.output_dir or Path.home())
        p, _ = QFileDialog.getSaveFileName(self, t("Bild speichern"), str(start_dir / f"{self.output_name}{suffix}.{ext}"), filt_map[ext])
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