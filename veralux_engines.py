# Nebulastretch — Processing Engines (VeraLux HMS, Curves, StarComposer + NBN & Polish)
# Derived from VeraLux scripts (Copyright 2025 Riccardo Paterniti) & Nebulist (GPL-3.0-or-later)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
import math
import numpy as np
import cv2
from scipy.interpolate import Akima1DInterpolator
from scipy.special import expit
from astropy.io import fits

from astro_core import AstroImage, CropRect, StretchParams, apply_stretch, channel_stats, mtf, rgb_to_lab, lab_to_rgb

STRETCH_PRESETS = [
    ("soft", "Sanft (MTF 0.14)"),
    ("balanced", "Ausgewogen (MTF 0.20)"),
    ("deep_core", "Tief + Kernschutz"),
    ("strong", "Kräftig (MTF 0.27)"),
    ("hms_soft", "VeraLux HMS Weich (Bg 0.15)"),
    ("hms_contrast", "VeraLux HMS Tief (Bg 0.20)"),
]

def linear_neutralize(img: AstroImage) -> AstroImage:
    if img.channels < 3:
        return img
    meds = [s[0] for s in channel_stats(img)]
    ref = min(meds)
    out = img.data.copy()
    for c in range(3):
        out[c] = np.clip(out[c] - (meds[c] - ref), 0.0, 1.0)
    return AstroImage(data=out, header=img.header)

def apply_stretch_preset(img: AstroImage, key: str, profile: str = DEFAULT_PROFILE) -> AstroImage:
    if key == "soft":
        return apply_stretch(img, StretchParams(target_background=0.14))[0]
    if key == "balanced":
        return apply_stretch(img, StretchParams(target_background=0.20))[0]
    if key == "strong":
        return apply_stretch(img, StretchParams(target_background=0.27))[0]
    if key == "deep_core":
        p = HMSParams(mode="ready_to_use", profile=profile, target_bg=0.20, protect_b=8.0)
        p.log_d = hms_auto_solve(img, p)
        x = hms_stretch(img, p).data.copy()
        over = x > 0.55
        if np.any(over):
            t = (x[over] - 0.55) / 0.45
            x[over] = 0.55 + 0.28 * (t / (0.65 + 0.35 * t))
        return AstroImage(data=np.clip(x, 0.0, 1.0).astype(np.float32), header=img.header)
    bg = 0.15 if key == "hms_soft" else 0.20
    pb = 8.0 if key == "hms_soft" else 6.0
    p = HMSParams(mode="ready_to_use", profile=profile, target_bg=bg, protect_b=pb)
    p.log_d = hms_auto_solve(img, p)
    return hms_stretch(img, p)


SENSOR_PROFILES: Dict[str, Tuple[float, float, float]] = {
    "Rec.709 (Recommended)": (0.2126, 0.7152, 0.0722),
    "Sony IMX571 (ASI2600/QHY268)": (0.2944, 0.5021, 0.2035),
    "Sony IMX455 (ASI6200/QHY600)": (0.2987, 0.5001, 0.2013),
    "Sony IMX410 (ASI2400)": (0.3015, 0.5050, 0.1935),
    "Sony IMX269 (Altair/ToupTek)": (0.3040, 0.5010, 0.1950),
    "Sony IMX294 (ASI294)": (0.3068, 0.5008, 0.1925),
    "Sony IMX533 (ASI533)": (0.2910, 0.5072, 0.2018),
    "Sony IMX676 (ASI676)": (0.2880, 0.5100, 0.2020),
    "Sony IMX585 (ASI585) - STARVIS 2": (0.3431, 0.4822, 0.1747),
    "Sony IMX662 (ASI662) - STARVIS 2": (0.3430, 0.4821, 0.1749),
    "Sony IMX678 (ASI678) - STARVIS 2": (0.3426, 0.4825, 0.1750),
    "Sony IMX462 (ASI462)": (0.3333, 0.4866, 0.1801),
    "Sony IMX715 (ASI715)": (0.3410, 0.4840, 0.1750),
    "Sony IMX482 (ASI482)": (0.3150, 0.4950, 0.1900),
    "Sony IMX183 (ASI183)": (0.2967, 0.4983, 0.2050),
    "Sony IMX178 (ASI178)": (0.2346, 0.5206, 0.2448),
    "Sony IMX224 (ASI224)": (0.3402, 0.4765, 0.1833),
    "Canon EOS (Modern - 60D/600D/500D)": (0.2600, 0.5200, 0.2200),
    "Canon EOS (Legacy - 300D/40D/20D)": (0.2450, 0.5350, 0.2200),
    "Nikon DSLR (Modern - D5100/D7200)": (0.2650, 0.5100, 0.2250),
    "Nikon DSLR (Legacy - D3/D300/D90)": (0.2500, 0.5300, 0.2200),
    "Fujifilm X-Trans 5 HR": (0.2800, 0.5100, 0.2100),
    "Panasonic MN34230 (ASI1600)": (0.2650, 0.5250, 0.2100),
    "ZWO Seestar S50": (0.3333, 0.4866, 0.1801),
    "ZWO Seestar S30": (0.2928, 0.5053, 0.2019),
    "Narrowband HOO": (0.5000, 0.2500, 0.2500),
    "Narrowband SHO": (0.3333, 0.3400, 0.3267),
}

DEFAULT_PROFILE = "Rec.709 (Recommended)"


# =============================================================================
# GEOMETRIE
# =============================================================================

def flip_image(img: AstroImage, horizontal: bool) -> AstroImage:
    d = img.data[:, :, ::-1] if horizontal else img.data[:, ::-1, :]
    return AstroImage(data=np.ascontiguousarray(d), header=img.header)


def rotate_image(img: AstroImage, clockwise: bool) -> AstroImage:
    k = -1 if clockwise else 1
    d = np.rot90(img.data, k=k, axes=(1, 2))
    return AstroImage(data=np.ascontiguousarray(d), header=img.header)


def crop_by_aspect(width: int, height: int, ratio_w: float, ratio_h: float) -> CropRect:
    target = ratio_w / ratio_h
    cur = width / max(1.0, float(height))
    if abs(cur - target) < 1e-4:
        return CropRect()
    if cur > target:
        new_w = int(round(height * target))
        cut = max(0, width - new_w)
        return CropRect(left=cut // 2, right=cut - cut // 2, top=0, bottom=0)
    new_h = int(round(width / target))
    cut = max(0, height - new_h)
    return CropRect(left=0, right=0, top=cut // 2, bottom=cut - cut // 2)


# =============================================================================
# 1. VERALUX HYPERMETRIC STRETCH (HMS v1.5.2)
# =============================================================================

@dataclass
class HMSParams:
    mode: str = "ready_to_use"
    profile: str = DEFAULT_PROFILE
    target_bg: float = 0.20
    adaptive_anchor: bool = True
    log_d: float = 2.0
    protect_b: float = 6.0
    convergence_power: float = 3.5
    color_strategy: int = 0
    linear_expansion: float = 0.0
    color_grip: float = 1.0
    shadow_convergence: float = 0.0

    def effective_color_params(self) -> Tuple[float, float, float]:
        if self.mode == "ready_to_use":
            v = self.color_strategy
            if v < 0:
                return 1.0, (abs(v) / 100.0) * 3.0, 0.0
            return 1.0 - (v / 100.0) * 0.6, 0.0, 0.0
        return self.color_grip, self.shadow_convergence, self.linear_expansion


def _hms_anchor_stat(data: np.ndarray) -> float:
    if (data.ndim == 3 or data.ndim == 2) and data.shape[0] == 3:
        stride = max(1, data.size // 500_000)
        floors = [float(np.percentile(data[c].ravel()[::stride], 0.5)) for c in range(3)]
        return max(0.0, min(floors) - 0.00025)
    base = data[0] if (data.ndim == 3 and data.shape[0] == 1) else data
    stride = max(1, base.size // 200_000)
    return max(0.0, float(np.percentile(base.ravel()[::stride], 0.5)) - 0.00025)


def _hms_anchor_adaptive(data: np.ndarray, weights: Tuple[float, float, float]) -> float:
    rw, gw, bw = weights
    if (data.ndim == 3 or data.ndim == 2) and data.shape[0] == 3:
        base = rw * data[0] + gw * data[1] + bw * data[2]
    elif data.ndim == 3 and data.shape[0] == 1:
        base = data[0]
    else:
        base = data
    stride = max(1, base.size // 2_000_000)
    sample = base.ravel()[::stride]
    hist, bin_edges = np.histogram(sample, bins=65536, range=(0.0, 1.0))
    hist_smooth = np.convolve(hist, np.ones(50) / 50.0, mode="same")
    search_start = 0 if np.max(hist_smooth[:100]) > 0 else 100
    peak_idx = int(np.argmax(hist_smooth[search_start:]) + search_start)
    target_val = float(hist_smooth[peak_idx]) * 0.06
    cands = np.where(hist_smooth[:peak_idx] < target_val)[0]
    anchor = float(bin_edges[cands[-1]]) if len(cands) > 0 else float(np.percentile(sample, 0.5))
    return max(0.0, anchor)


def _hms_extract_luma(data: np.ndarray, anchor: float, weights: Tuple[float, float, float]):
    rw, gw, bw = weights
    anchored = np.maximum(data - anchor, 0.0)
    if (data.ndim == 3 or data.ndim == 2) and data.shape[0] == 3:
        return rw * anchored[0] + gw * anchored[1] + bw * anchored[2], anchored
    if data.ndim == 3 and data.shape[0] == 1:
        return anchored[0], anchored[0]
    return anchored, anchored


def _hms_ihs(data: np.ndarray | float, D: float, b: float):
    D, b = max(float(D), 0.1), max(float(b), 0.1)
    t2 = math.asinh(b)
    norm = math.asinh(D + b) - t2
    return (np.arcsinh(D * data + b) - t2) / (norm if abs(norm) >= 1e-12 else 1e-6)


def hms_auto_solve(img: AstroImage, p: HMSParams) -> float:
    weights = SENSOR_PROFILES.get(p.profile, SENSOR_PROFILES[DEFAULT_PROFILE])
    arr = img.data
    step = max(1, (img.height * img.width) // 100_000)
    sub = np.vstack([arr[c].ravel()[::step] for c in range(3)]) if arr.shape[0] == 3 else arr[0].ravel()[::step]
    anchor = _hms_anchor_adaptive(sub, weights) if p.adaptive_anchor else _hms_anchor_stat(sub)
    L_anc, _ = _hms_extract_luma(sub, anchor, weights)
    valid = L_anc[L_anc > 1e-7]
    if valid.size < 100:
        return 2.0
    p999, p9999 = float(np.percentile(valid, 99.9)), float(np.percentile(valid, 99.99))
    star_pressure = float(np.clip(
        0.7 * ((np.clip(p9999 / (p999 + 1e-9), 1.0, 5.0) - 1.0) / 4.0)
        + 0.3 * np.clip((np.count_nonzero(valid > p999) / valid.size) * 200.0, 0.0, 1.0), 0.0, 1.0))

    med_in = float(np.median(valid))
    target_temp = p.target_bg
    best_log_d = 2.0
    for _ in range(15):
        lo, hi = 0.0, 7.0
        for _ in range(40):
            mid = 0.5 * (lo + hi)
            val = float(_hms_ihs(med_in, 10.0 ** mid, p.protect_b))
            best_log_d = mid
            if abs(val - target_temp) < 0.0001:
                break
            if val < target_temp:
                lo = mid
            else:
                hi = mid
        if star_pressure > 0.6:
            target_temp *= (1.0 - 0.15 * star_pressure)
        if p.mode != "ready_to_use":
            break
        vs = _hms_ihs(valid, 10.0 ** best_log_d, p.protect_b)
        if max(float(np.min(vs)), float(np.median(vs)) - 2.7 * float(np.std(vs))) <= 0.001:
            break
        target_temp -= 0.015
        if target_temp < 0.05:
            break
    return round(float(best_log_d), 2)


def _hms_linear_expansion(L: np.ndarray, factor: float) -> np.ndarray:
    if factor <= 0.001:
        return L
    factor = float(np.clip(factor, 0.0, 1.0))
    abs_max = float(np.max(L))
    use_abs = False
    if abs_max > 0.001:
        ym, xm = np.unravel_index(int(np.argmax(L)), L.shape)
        win = L[max(0, ym - 1): min(L.shape[0], ym + 2), max(0, xm - 1): min(L.shape[1], xm + 2)]
        nb = win[win < abs_max]
        if nb.size > 0 and float(np.max(nb)) >= abs_max * 0.20:
            use_abs = True
    sample = L.ravel()[::max(1, L.size // 500_000)]
    low = float(np.percentile(sample, 0.001))
    high = abs_max if use_abs else float(np.percentile(sample, 99.999))
    if high <= low:
        return L
    return L * (1.0 - factor) + np.clip((L - low) / (high - low), 0.0, 1.0) * factor


def hms_stretch(img: AstroImage, p: HMSParams) -> AstroImage:
    weights = SENSOR_PROFILES.get(p.profile, SENSOR_PROFILES[DEFAULT_PROFILE])
    rw, gw, bw = weights
    arr = np.nan_to_num(img.data.astype(np.float32, copy=True), nan=0.0, posinf=1.0, neginf=0.0)
    is_rgb = arr.shape[0] == 3
    anchor = _hms_anchor_adaptive(arr, weights) if p.adaptive_anchor else _hms_anchor_stat(arr)
    L_anc, img_anc = _hms_extract_luma(arr, anchor, weights)

    D_val = 10.0 ** p.log_d
    L_str = np.clip(_hms_ihs(L_anc, D_val, p.protect_b), 0.0, 1.0).astype(np.float32)

    grip, shadow, lin_exp = p.effective_color_params()
    if p.mode != "ready_to_use" and lin_exp > 0.001:
        L_str = np.clip(_hms_linear_expansion(L_str, lin_exp), 0.0, 1.0).astype(np.float32)

    if is_rgb:
        L_safe = L_anc + 1e-9
        k = np.power(L_str, p.convergence_power)
        final = np.empty_like(arr)
        for c in range(3):
            final[c] = L_str * ((img_anc[c] / L_safe) * (1.0 - k) + k)
        if grip < 1.0 or shadow > 0.01:
            scalar = np.stack([np.clip(_hms_ihs(img_anc[c], D_val, p.protect_b), 0.0, 1.0) for c in range(3)], axis=0)
            grip_map = np.full_like(L_str, grip)
            if shadow > 0.01:
                grip_map = grip_map * np.power(L_str, shadow)
            final = final * grip_map + scalar * (1.0 - grip_map)
    else:
        final = L_str[np.newaxis, :, :]

    final = np.clip(final * 0.995 + 0.005, 0.0, 1.0).astype(np.float32)
    if p.mode == "ready_to_use":
        L_raw = (rw * final[0] + gw * final[1] + bw * final[2]) if is_rgb else final[0]
        med_L, std_L, min_L = float(np.median(L_raw)), float(np.std(L_raw)), float(np.min(L_raw))
        global_floor = max(min_L, med_L - 2.7 * std_L)
        abs_max = float(np.max(L_raw))
        valid_max = True
        if abs_max > 0.001:
            ym, xm = np.unravel_index(int(np.argmax(L_raw)), L_raw.shape)
            win = L_raw[max(0, ym - 1): min(L_raw.shape[0], ym + 2), max(0, xm - 1): min(L_raw.shape[1], xm + 2)]
            nb = win[win < abs_max]
            if nb.size > 0 and float(np.max(nb)) < abs_max * 0.20:
                valid_max = False
        stride = max(1, L_raw.size // 500_000)
        soft_ceil = max(float(np.percentile(final[c].ravel()[::stride], 99.0)) for c in range(3)) if is_rgb else float(np.percentile(L_raw.ravel()[::stride], 99.0))
        soft_ceil = max(soft_ceil, global_floor + 1e-6)
        abs_max = max(abs_max, soft_ceil + 1e-6)
        sc = (0.98 - 0.001) / (soft_ceil - global_floor + 1e-9)
        if valid_max:
            sc = min(sc, (1.0 - 0.001) / (abs_max - global_floor + 1e-9))
        final = np.clip((final - global_floor) * sc + 0.001, 0.0, 1.0)
        L = (rw * final[0] + gw * final[1] + bw * final[2]) if is_rgb else final[0]
        cur_bg = float(np.median(L))
        if 0.0 < cur_bg < 1.0 and abs(cur_bg - p.target_bg) > 1e-3:
            m = (cur_bg * (p.target_bg - 1.0)) / (cur_bg * (2.0 * p.target_bg - 1.0) - p.target_bg)
            final = mtf(m, final)
        mask = final > 0.98
        if np.any(mask):
            t = np.clip((final[mask] - 0.98) / 0.02, 0.0, 1.0)
            final[mask] = 0.98 + 0.02 * (1.0 - np.power(1.0 - t, 2.0))
        final = np.clip(final, 0.0, 1.0).astype(np.float32)

    return AstroImage(data=np.ascontiguousarray(final, dtype=np.float32), header=img.header)


# =============================================================================
# 1b. LINEARE HINTERGRUND-NEUTRALISIERUNG & 6ER STRETCH-PRESETS (MIT KERNSCHUTZ)
# =============================================================================

def linear_background_neutralize(img: AstroImage) -> AstroImage:
    """Gleicht R, G und B auf linearen Daten verlustfrei auf das gemeinsame Hintergrund-Niveau an."""
    if img.channels < 3:
        return img
    st = channel_stats(img)
    meds = [s[0] for s in st]
    # Auf das höchste Kanal-Niveau heben → kein Abschneiden dunkler Pixel im linearen Zustand!
    target = max(meds)
    out = img.data.copy()
    for c in range(3):
        out[c] = np.clip(out[c] + (target - meds[c]), 0.0, 1.0)
    return AstroImage(data=out.astype(np.float32), header=img.header)


STRETCH_PRESETS = [
    ("soft", "Sanft (viel Kernschutz)", "Ruhiger Hintergrund, sehr viel Reserve in hellen Nebelkernen.", False),
    ("balanced", "Ausgewogen", "Natürlicher Kontrast mit weicher Lichter-Kompression.", False),
    ("deep_core", "Tief (Kernschutz)", "Zieht schwache Ausläufer stark hoch, schützt den Kern vor Ausbrennen.", True),
    ("deep_color", "Tief (Farb-Erhalt)", "Farbtreuer Hyperbolic-Stretch mit weichem Lichter-Knie.", False),
    ("hms_soft", "VeraLux HMS (Weich)", "HyperMetric Stretch mit sanfter Lichter-Obergrenze.", False),
    ("hms_punch", "VeraLux HMS (Kräftig)", "HyperMetric Stretch Ready-to-Use mit hohem Kontrast.", False),
]


def _soft_highlight_compress(y: np.ndarray, knee: float = 0.55, ceil: float = 0.86) -> np.ndarray:
    """Glatte C1-Lichter-Kompression: Steigung 1 am Knie (kein Knick), komprimiert [knee..1] → [knee..ceil]."""
    over = y > knee
    if not np.any(over):
        return y
    span_in = max(1e-6, 1.0 - knee)
    span_out = max(1e-6, ceil - knee)
    t = (y - knee) / span_in
    a = max(0.0, (span_in / span_out) - 1.0)
    f = (t * (1.0 + a)) / (1.0 + a * t)
    return np.where(over, knee + span_out * f, y).astype(np.float32)


def _mtf_protected_stretch(img: AstroImage, target_bg: float, clip_sigma: float,
                           linked: bool, knee: float, ceil: float) -> AstroImage:
    from astro_core import StretchParams, apply_stretch
    sp = StretchParams(target_background=target_bg, shadows_clipping=clip_sigma, linked=linked, highlights=1.0)
    stretched, _ = apply_stretch(img, sp)
    out = _soft_highlight_compress(stretched.data, knee=knee, ceil=ceil)
    return AstroImage(data=np.clip(out, 0.0, 1.0).astype(np.float32), header=img.header)


def apply_stretch_preset(img: AstroImage, preset_id: str, linked: bool = True) -> AstroImage:
    """Wendet eines der 6 Galerie-Stretch-Presets an."""
    src = img if linked else linear_background_neutralize(img)
    if preset_id == "soft":
        return _mtf_protected_stretch(src, target_bg=0.13, clip_sigma=-2.8, linked=linked, knee=0.52, ceil=0.80)
    if preset_id == "balanced":
        return _mtf_protected_stretch(src, target_bg=0.17, clip_sigma=-2.7, linked=linked, knee=0.55, ceil=0.84)
    if preset_id == "deep_core":
        return _mtf_protected_stretch(src, target_bg=0.22, clip_sigma=-2.5, linked=linked, knee=0.54, ceil=0.83)
    if preset_id == "deep_color":
        p = HMSParams(mode="scientific", target_bg=0.20, protect_b=8.0, convergence_power=4.0,
                      color_grip=0.85, shadow_convergence=0.6, linear_expansion=0.85)
        p.log_d = hms_auto_solve(src, p)
        out = hms_stretch(src, p)
        return AstroImage(data=_soft_highlight_compress(out.data, knee=0.58, ceil=0.85), header=img.header)
    if preset_id == "hms_soft":
        p = HMSParams(mode="ready_to_use", target_bg=0.18, protect_b=8.0, convergence_power=3.5, color_strategy=20)
        p.log_d = hms_auto_solve(src, p)
        out = hms_stretch(src, p)
        return AstroImage(data=_soft_highlight_compress(out.data, knee=0.60, ceil=0.86), header=img.header)
    # hms_punch
    p = HMSParams(mode="ready_to_use", target_bg=0.22, protect_b=5.5, convergence_power=3.5, color_strategy=0)
    p.log_d = hms_auto_solve(src, p)
    return hms_stretch(src, p)


# =============================================================================
# 2. NARROWBAND NORMALIZATION (Paletten-Tuner mit weichem Lichter-Schutz)
# =============================================================================

NBN_PALETTES = [
    "HOO (Ha / OIII)",
    "OSC-Dualband → Hubble (Gold/Blau)",
    "SHO (Hubble-Palette)",
    "Foraxx (Dynamisch)",
    "Realistic 1",
    "HSO",
    "HOS (CFHT)",
]

NBN_MODES = ["Mode1 (Linear)", "Mode2 (Lighten)", "Mode3 (Screen)", "Mode4 (Geometrisch)"]
NBN_LIGHTNESS = ["Off", "Ha", "Original"]


@dataclass
class NBNParams:
    palette: str = "HOO (Ha / OIII)"
    blend_mode: str = "Mode1 (Linear)"
    blend_amount: float = 0.60
    oiii_boost: float = 1.00
    sii_boost: float = 1.00
    scnr: float = 0.00
    shadow_point: float = 0.00
    highlight_reduction: float = 1.00
    brightness: float = 1.00
    lightness: str = "Off"


def extract_sho_lines(ho: AstroImage, so: Optional[AstroImage],
                      green_w: float = 0.7, blue_w: float = 0.3, o1_w: float = 0.8) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    H = ho.data[0].astype(np.float32, copy=False)
    O2 = (ho.data[2] * blue_w + ho.data[1] * green_w).astype(np.float32)
    if so is not None and so.width == ho.width and so.height == ho.height:
        S = so.data[0].astype(np.float32, copy=False)
        O1 = (so.data[2] * blue_w + so.data[1] * green_w).astype(np.float32)
        O = (O1 * o1_w + O2 * (1.0 - o1_w)).astype(np.float32)
        return S, H, O
    return H, H, O2


def _line_stats(plane: np.ndarray) -> Tuple[float, float, float]:
    s = plane.ravel()[::max(1, plane.size // 400_000)]
    med = float(np.median(s))
    peak = float(np.percentile(s, 99.5))
    sigma = 1.4826 * float(np.median(np.abs(s - med)))
    return med, max(1e-6, peak - med), sigma


def _fit_line(plane: np.ndarray, st: Tuple[float, float, float], ref: Tuple[float, float, float],
              boost: float, black: float) -> np.ndarray:
    g = (ref[1] / st[1]) * max(0.05, min(10.0, boost))
    scale = 1.0 / max(1e-6, 1.0 - black)
    return np.clip(((plane - st[0]) * g + ref[0] - black) * scale, 0.0, 6.0).astype(np.float32)


def apply_nbn(S_raw: np.ndarray, H_raw: np.ndarray, O_raw: np.ndarray,
              original: Optional[AstroImage], p: NBNParams) -> AstroImage:
    h_st, s_st, o_st = _line_stats(H_raw), _line_stats(S_raw), _line_stats(O_raw)
    black = max(0.0, min(1.0, p.shadow_point)) * max(0.0, h_st[0] - 2.8 * h_st[2])
    H = _fit_line(H_raw, h_st, h_st, 1.0, black)
    S = _fit_line(S_raw, s_st, h_st, p.sii_boost, black)
    O = _fit_line(O_raw, o_st, h_st, p.oiii_boost, black)

    pal = p.palette
    uses_synth = False
    if pal.startswith("HOO"):
        r, g, b = H, O, O
        uses_synth = True
    elif pal.startswith("OSC-Dualband"):
        # Saubere einmalige Mischung (kein Doppel-Mischen mehr!)
        r = H
        g = np.clip(0.68 * H + 0.32 * O, 0.0, 6.0)
        b = O
    elif pal.startswith("SHO"):
        r, g, b = S, H, O
    elif pal.startswith("Foraxx"):
        Oc, Hc = np.clip(O, 0.0, 1.0), np.clip(H, 0.0, 1.0)
        t = np.power(np.maximum(Oc, 1e-6), 1.0 - Oc)
        ho = Hc * Oc
        u = np.power(np.maximum(ho, 1e-6), 1.0 - ho)
        r, g, b = t * S + (1.0 - t) * H, u * H + (1.0 - u) * O, O
    elif pal.startswith("Realistic"):
        r, g, b = 0.5 * H + 0.5 * S, 0.3 * H + 0.7 * O, O
    elif pal.startswith("HSO"):
        r, g, b = H, S, O
    else:
        r, g, b = H, O, S

    if uses_synth:
        other = r
        if p.blend_mode.startswith("Mode1"):
            blended = other
        elif p.blend_mode.startswith("Mode2"):
            blended = np.maximum(g, other)
        elif p.blend_mode.startswith("Mode3"):
            blended = 1.0 - (1.0 - np.clip(g, 0.0, 1.0)) * (1.0 - np.clip(other, 0.0, 1.0))
        else:
            blended = np.sqrt(np.maximum(0.0, g * other))
        g = g + (blended - g) * float(p.blend_amount)

    if p.scnr > 0.001:
        m_g = np.minimum(g, 0.5 * (r + b))
        g = g + (m_g - g) * float(np.clip(p.scnr, 0.0, 1.0))

    # Sanftes Lichter-Roll-Off bereits ab 0.72 → verhindert grelles Ausbrennen des OIII-Kerns!
    def roll(v: np.ndarray) -> np.ndarray:
        over = v > 0.72
        if not np.any(over):
            return np.clip(v, 0.0, 1.0)
        x = (v - 0.72) / 0.28
        return np.where(over, 0.72 + 0.28 * x / (1.0 + x), np.clip(v, 0.0, 1.0))

    r, g, b = roll(r), roll(g), roll(b)

    if p.lightness != "Off":
        L, A, B = rgb_to_lab(r, g, b, gamma=True)
        if p.lightness == "Ha":
            y_l = np.power(np.clip(H_raw, 0.0, 1.0), 2.2)
            L_new = 116.0 * np.where(y_l > 0.008856, np.cbrt(np.maximum(y_l, 0.0)), 7.787 * y_l + 16.0 / 116.0) - 16.0
            r, g, b = lab_to_rgb(L_new, A, B, gamma=True, knee=0.80)
        elif p.lightness == "Original" and original is not None and original.width == H_raw.shape[1] and original.height == H_raw.shape[0]:
            L_orig, _, _ = rgb_to_lab(original.data[0], original.data[1], original.data[2], gamma=True)
            r, g, b = lab_to_rgb(L_orig, A, B, gamma=True, knee=0.80)

    if abs(p.highlight_reduction - 1.0) > 1e-3:
        m_hl = 0.5 / max(0.05, p.highlight_reduction)
        r, g, b = 1.0 - mtf(m_hl, 1.0 - r), 1.0 - mtf(m_hl, 1.0 - g), 1.0 - mtf(m_hl, 1.0 - b)

    if abs(p.brightness - 1.0) > 1e-3:
        br = max(0.05, p.brightness)
        r = br * r / ((br - 1.0) * r + 1.0)
        g = br * g / ((br - 1.0) * g + 1.0)
        b = br * b / ((br - 1.0) * b + 1.0)

    out = np.clip(np.stack([r, g, b], axis=0), 0.0, 1.0).astype(np.float32)
    return AstroImage(data=np.ascontiguousarray(out), header=original.header if original is not None else fits.Header())


# =============================================================================
# 3. FEINSCHLIFF & FARB-PRESETS (Schatten- & Lichter-geschützt!)
# =============================================================================

def auto_color_balance(img: AstroImage) -> AstroImage:
    if img.channels < 3:
        return img
    st = channel_stats(img)
    meds = [s[0] for s in st]
    target = float(np.median(meds))
    out = img.data.copy()
    for c in range(3):
        out[c] = np.clip(out[c] + (target - meds[c]), 0.0, 1.0)
    return AstroImage(data=out, header=img.header)


def remove_green_scnr(img: AstroImage, amount: float = 0.5) -> AstroImage:
    if img.channels < 3:
        return img
    k = float(np.clip(amount, 0.0, 1.0))
    out = img.data.copy()
    r, g, b = out[0], out[1], out[2]
    out[1] = g + (np.minimum(g, 0.5 * (r + b)) - g) * k
    return AstroImage(data=np.clip(out, 0.0, 1.0).astype(np.float32), header=img.header)


def adjust_sky(img: AstroImage, darker: bool, strength: float = 1.0) -> AstroImage:
    s = max(0.05, min(2.0, float(strength))) * 0.16
    if darker:
        pts = [[0.0, 0.0], [0.22, max(0.02, 0.22 - s * 0.55)], [0.55, max(0.35, 0.55 - s * 0.18)], [1.0, 1.0]]
    else:
        pts = [[0.0, 0.0], [0.22, min(0.45, 0.22 + s * 0.55)], [0.55, min(0.75, 0.55 + s * 0.18)], [1.0, 1.0]]
    lut = CurvesCore.generate_lut(pts, 4096)
    idx = np.clip(img.data * 4095.0, 0.0, 4095.0).astype(np.int32)
    return AstroImage(data=lut[idx].astype(np.float32), header=img.header)


def masked_saturation(img: AstroImage, amount: float = 0.55) -> AstroImage:
    """Sättigt Nebel & Strukturen, schützt aber SOWOHL Hintergrundrauschen als auch sehr helle Kerne."""
    if img.channels < 3:
        return img
    hwc = np.ascontiguousarray(img.data[:3].transpose(1, 2, 0), dtype=np.float32)
    lab = cv2.cvtColor(hwc, cv2.COLOR_RGB2Lab)
    L = lab[:, :, 0] / 100.0
    sample = L.ravel()[::max(1, L.size // 300_000)]
    med = float(np.median(sample))
    sigma = max(1e-4, 1.4826 * float(np.median(np.abs(sample - med))))
    # 1) Schatten-Schutz (Hintergrund bleibt neutral)
    shadow_mask = np.clip((L - (med + 0.35 * sigma)) / (2.0 * sigma + 0.03), 0.0, 1.0)
    # 2) Lichter-Schutz (sehr helle Kerne > 0.70 kippen nicht ins grelle Cyan)
    hl_mask = np.clip((1.05 - L) / 0.35, 0.25, 1.0)
    mask = shadow_mask * hl_mask
    blur_r = max(1.5, min(img.height, img.width) * 0.002)
    mask = cv2.GaussianBlur(mask.astype(np.float32), (0, 0), blur_r)
    boost = 1.0 + float(amount) * mask
    lab[:, :, 1] = np.clip(lab[:, :, 1] * boost, -127.0, 127.0)
    lab[:, :, 2] = np.clip(lab[:, :, 2] * boost, -127.0, 127.0)
    res = np.clip(cv2.cvtColor(lab, cv2.COLOR_Lab2RGB), 0.0, 1.0)
    return AstroImage(data=np.ascontiguousarray(res.transpose(2, 0, 1), dtype=np.float32), header=img.header)


def make_it_pop(img: AstroImage, strength: float = 0.45) -> AstroImage:
    """Lokaler Multiskalen-Kontrast mit Schatten- & Lichterschutz (drückt schwache Ausläufer NICHT weg)."""
    if img.channels < 3:
        return img
    hwc = np.ascontiguousarray(img.data[:3].transpose(1, 2, 0), dtype=np.float32)
    lab = cv2.cvtColor(hwc, cv2.COLOR_RGB2Lab)
    L = lab[:, :, 0]
    Ln = L / 100.0
    sample = Ln.ravel()[::max(1, Ln.size // 300_000)]
    med = float(np.median(sample))
    sigma = max(1e-4, 1.4826 * float(np.median(np.abs(sample - med))))
    shadow_mask = np.clip((Ln - (med + 0.30 * sigma)) / (2.0 * sigma + 0.03), 0.0, 1.0)
    hl_mask = np.clip((0.96 - Ln) / 0.26, 0.15, 1.0)
    mask = shadow_mask * hl_mask

    side = float(min(img.height, img.width))
    blur_fine = cv2.GaussianBlur(L, (0, 0), max(2.0, side * 0.0028))
    blur_mid = cv2.GaussianBlur(L, (0, 0), max(10.0, side * 0.016))
    detail = (L - blur_fine) * 0.55 + (blur_fine - blur_mid) * 1.15
    lab[:, :, 0] = np.clip(L + detail * float(strength) * mask, 0.0, 100.0)
    res = np.clip(cv2.cvtColor(lab, cv2.COLOR_Lab2RGB), 0.0, 1.0)
    return AstroImage(data=np.ascontiguousarray(res.transpose(2, 0, 1), dtype=np.float32), header=img.header)


def apply_color_preset(img: AstroImage, preset: str, strength: float = 1.0) -> AstroImage:
    if img.channels < 3:
        return img
    k = float(strength)
    hwc = np.ascontiguousarray(img.data[:3].transpose(1, 2, 0), dtype=np.float32)

    if preset == "Yellow to Copper & Gold":
        # Sanftes SCNR + leuchtende Kupfer-/Lachs-Verschiebung ohne Abdunkeln des Randes
        r, g, b = hwc[:, :, 0], hwc[:, :, 1], hwc[:, :, 2]
        hwc[:, :, 1] = g + (np.minimum(g, 0.5 * (r + b)) - g) * min(0.6, 0.25 * k)
        lab = cv2.cvtColor(hwc, cv2.COLOR_RGB2Lab)
        a, bb = lab[:, :, 1], lab[:, :, 2]
        C = np.sqrt(a * a + bb * bb)
        h_deg = (np.degrees(np.arctan2(bb, a)) + 360.0) % 360.0
        d = np.minimum(np.abs(h_deg - 80.0), 360.0 - np.abs(h_deg - 80.0))
        w = np.exp(-(d * d) / (2.0 * 48.0 * 48.0)) * np.clip(C / 8.0, 0.0, 1.0)
        new_h = np.radians(h_deg - 22.0 * k * w)
        new_C = C * (1.0 + 0.25 * k * w)
        lab[:, :, 0] = np.clip(lab[:, :, 0] + 1.8 * k * w, 0.0, 100.0)
        lab[:, :, 1] = np.clip(new_C * np.cos(new_h), -127.0, 127.0)
        lab[:, :, 2] = np.clip(new_C * np.sin(new_h), -127.0, 127.0)
        res = np.clip(cv2.cvtColor(lab, cv2.COLOR_Lab2RGB), 0.0, 1.0)

    elif preset == "Blue to Teal":
        lab = cv2.cvtColor(hwc, cv2.COLOR_RGB2Lab)
        a, bb = lab[:, :, 1], lab[:, :, 2]
        C = np.sqrt(a * a + bb * bb)
        h_deg = (np.degrees(np.arctan2(bb, a)) + 360.0) % 360.0
        d = np.minimum(np.abs(h_deg - 275.0), 360.0 - np.abs(h_deg - 275.0))
        w = np.exp(-(d * d) / (2.0 * 50.0 * 50.0)) * np.clip(C / 8.0, 0.0, 1.0)
        new_h = np.radians(h_deg - 24.0 * k * w)
        new_C = C * (1.0 + 0.20 * k * w)
        lab[:, :, 1] = np.clip(new_C * np.cos(new_h), -127.0, 127.0)
        lab[:, :, 2] = np.clip(new_C * np.sin(new_h), -127.0, 127.0)
        res = np.clip(cv2.cvtColor(lab, cv2.COLOR_Lab2RGB), 0.0, 1.0)

    elif preset == "Dynamic Pop":
        return masked_saturation(make_it_pop(img, 0.45 * k), 0.40 * k)

    elif preset == "Add Warmth":
        lut_r = CurvesCore.generate_lut([[0.0, 0.0], [0.5, min(0.95, 0.5 + 0.065 * k)], [1.0, 1.0]], 4096)
        lut_b = CurvesCore.generate_lut([[0.0, 0.0], [0.5, max(0.05, 0.5 - 0.055 * k)], [1.0, 1.0]], 4096)
        res = hwc.copy()
        res[:, :, 0] = lut_r[np.clip(res[:, :, 0] * 4095, 0, 4095).astype(np.int32)]
        res[:, :, 2] = lut_b[np.clip(res[:, :, 2] * 4095, 0, 4095).astype(np.int32)]

    else:
        lut_r = CurvesCore.generate_lut([[0.0, 0.0], [0.5, max(0.05, 0.5 - 0.055 * k)], [1.0, 1.0]], 4096)
        lut_b = CurvesCore.generate_lut([[0.0, 0.0], [0.5, min(0.95, 0.5 + 0.065 * k)], [1.0, 1.0]], 4096)
        res = hwc.copy()
        res[:, :, 0] = lut_r[np.clip(res[:, :, 0] * 4095, 0, 4095).astype(np.int32)]
        res[:, :, 2] = lut_b[np.clip(res[:, :, 2] * 4095, 0, 4095).astype(np.int32)]

    return AstroImage(data=np.ascontiguousarray(res.transpose(2, 0, 1), dtype=np.float32), header=img.header)


# =============================================================================
# 4. VERALUX CURVES (v1.0.1)
# =============================================================================

class CurvesCore:
    @staticmethod
    def generate_lut(points: List[List[float]], size: int = 65536) -> np.ndarray:
        pts = sorted(points, key=lambda p: p[0])
        cleaned: List[Tuple[float, float]] = []
        last_x = -1.0
        for px, py in pts:
            if px <= last_x:
                px = last_x + 1e-6
            cleaned.append((max(0.0, min(1.0, float(px))), max(0.0, min(1.0, float(py)))))
            last_x = cleaned[-1][0]
        x, y = zip(*cleaned)
        dom = np.linspace(0.0, 1.0, size, dtype=np.float32)
        lut = np.zeros_like(dom)
        min_x, max_x = x[0], x[-1]
        inner = (dom >= min_x) & (dom <= max_x)
        if len(cleaned) > 2:
            try:
                lut[inner] = Akima1DInterpolator(x, y)(dom[inner])
            except Exception:
                lut[inner] = np.interp(dom[inner], x, y)
        else:
            lut[inner] = np.interp(dom[inner], x, y)
        if min_x > 0.0:
            lut[dom < min_x] = y[0]
        if max_x < 1.0:
            lut[dom > max_x] = y[-1]
        return np.clip(lut, 0.0, 1.0).astype(np.float32)

    @staticmethod
    def compute_luminance_mask(img_hwc: np.ndarray, lum_min: float, lum_max: float, feather: float = 0.25) -> np.ndarray:
        lum = np.mean(img_hwc, axis=2)
        if feather < 1e-6:
            return ((lum >= lum_min) & (lum <= lum_max)).astype(np.float32)
        mask = np.ones_like(lum, dtype=np.float32)
        if lum_min > 0.0:
            mask = np.minimum(mask, expit(2.5 * (lum - lum_min) / feather))
        if lum_max < 1.0:
            mask = np.minimum(mask, expit(2.5 * (lum_max - lum) / feather))
        return np.clip(mask, 0.0, 1.0).astype(np.float32)

    @staticmethod
    def apply_pipeline_hwc(img_hwc: np.ndarray, channel_states: Dict[str, dict]) -> np.ndarray:
        res = np.clip(img_hwc.astype(np.float32, copy=True), 0.0, 1.0)

        def apply_lut(arr: np.ndarray, lut: np.ndarray) -> np.ndarray:
            idx = np.clip(arr * (lut.size - 1), 0.0, lut.size - 1)
            i0 = idx.astype(np.int32)
            i1 = np.minimum(i0 + 1, lut.size - 1)
            frac = idx - i0
            return (lut[i0] * (1.0 - frac) + lut[i1] * frac).astype(np.float32)

        def apply_masked(data: np.ndarray, st: dict) -> np.ndarray:
            lut = st.get("lut")
            if lut is None:
                lut = CurvesCore.generate_lut(st["points"], 65536)
            out = apply_lut(data, lut)
            if not st.get("lum_range_enabled", False):
                return out
            mask = CurvesCore.compute_luminance_mask(
                res, st.get("lum_min", 0.0), st.get("lum_max", 1.0), st.get("feather_sigma", 0.25)
            )
            if data.ndim == 3:
                mask = mask[:, :, np.newaxis]
            return (data * (1.0 - mask) + out * mask).astype(np.float32)

        if channel_states.get("RGB/K", {}).get("active", False):
            res = np.clip(apply_masked(res, channel_states["RGB/K"]), 0.0, 1.0)
        for i, c in enumerate(("R", "G", "B")):
            if channel_states.get(c, {}).get("active", False):
                res[:, :, i] = apply_masked(res[:, :, i], channel_states[c])
        res = np.clip(res, 0.0, 1.0)
        if channel_states.get("L", {}).get("active", False):
            lab = cv2.cvtColor(res, cv2.COLOR_RGB2Lab)
            lab[:, :, 0] = np.clip(apply_masked(lab[:, :, 0] / 100.0, channel_states["L"]), 0.0, 1.0) * 100.0
            res = np.clip(cv2.cvtColor(lab, cv2.COLOR_Lab2RGB), 0.0, 1.0)
        if channel_states.get("S", {}).get("active", False):
            hsv = cv2.cvtColor(res, cv2.COLOR_RGB2HSV)
            hsv[:, :, 1] = np.clip(apply_masked(hsv[:, :, 1], channel_states["S"]), 0.0, 1.0)
            res = np.clip(cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB), 0.0, 1.0)
        if channel_states.get("C", {}).get("active", False):
            lab = cv2.cvtColor(res, cv2.COLOR_RGB2Lab)
            a, b = lab[:, :, 1], lab[:, :, 2]
            chroma = np.sqrt(a * a + b * b)
            c_new = apply_masked(np.clip(chroma / 128.0, 0.0, 1.0), channel_states["C"]) * 128.0
            mul = np.where(chroma > 1e-6, c_new / np.where(chroma > 1e-6, chroma, 1.0), 1.0)
            lab[:, :, 1] *= mul
            lab[:, :, 2] *= mul
            res = np.clip(cv2.cvtColor(lab, cv2.COLOR_Lab2RGB), 0.0, 1.0)
        return res

    @staticmethod
    def apply_astro(img: AstroImage, channel_states: Dict[str, dict]) -> AstroImage:
        hwc = np.transpose(img.data[:3], (1, 2, 0)) if img.channels == 3 else np.dstack([img.data[0]] * 3)
        res = CurvesCore.apply_pipeline_hwc(np.ascontiguousarray(hwc, dtype=np.float32), channel_states)
        return AstroImage(data=np.ascontiguousarray(res.transpose(2, 0, 1), dtype=np.float32), header=img.header)


# =============================================================================
# 5. VERALUX STARCOMPOSER (v2.1.1) + PSCM
# =============================================================================

@dataclass
class StarComposerParams:
    profile: str = DEFAULT_PROFILE
    color_mode: str = "Planck (PSCM)"
    pscm_saturation: float = 1.0
    pscm_protect_bg: float = 1.5
    log_d: float = 7.0
    hardness: float = 50.0
    adaptive_anchor: bool = True
    color_grip: float = 0.50
    shadow_convergence: float = 0.0
    lsr: float = 0.0
    star_reduction: float = 0.0
    optical_healing: float = 0.0
    blend: str = "Screen"


def field_white_balance(linear_stars: AstroImage) -> Tuple[float, float]:
    if linear_stars.channels < 3:
        return 1.0, 1.0
    S, H, O = linear_stars.data[0], linear_stars.data[1], linear_stars.data[2]
    L = (S + H + O) / 3.0
    thr = float(np.percentile(L.ravel()[::max(1, L.size // 500_000)], 99.5))
    mask = (L > thr) & (np.maximum(S, np.maximum(H, O)) < 0.85)
    if not np.any(mask):
        return 1.0, 1.0
    sum_s, sum_h, sum_o = float(S[mask].sum()), float(H[mask].sum()), float(O[mask].sum())
    return (sum_h / sum_s if sum_s > 0 else 1.0), (sum_h / sum_o if sum_o > 0 else 1.0)


def _planck_ch(dbeta: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    er, eg, eb = dbeta / 622.0, dbeta / 530.0, dbeta / 476.0
    top = np.maximum(er, np.maximum(eg, eb))
    r, g, b = np.exp(er - top), np.exp(eg - top), np.exp(eb - top)
    _, a, bb = rgb_to_lab(r, g, b, gamma=False)
    d = 1.0 - r * g * b
    return np.sqrt(a * a + bb * bb), np.arctan2(bb, a), 1.0 - np.exp(-(d * d) / 1e-12)


def _apply_pscm(linear_stars: AstroImage, p: StarComposerParams) -> AstroImage:
    if p.color_mode != "Planck (PSCM)" or linear_stars.channels < 3:
        return linear_stars
    st = channel_stats(linear_stars)
    med = [s[0] for s in st]
    mad = [max(1e-6, s[1]) for s in st]
    lam = [672.4, 656.3, 500.7]
    pairs = [(a, b) if mad[a] <= mad[b] else (b, a) for a, b in ((0, 2), (1, 2))]
    g_fac = max(0.01, p.pscm_protect_bg / 10.0)
    px = linear_stars.data.astype(np.float64)
    w_all = np.ones(px.shape[1:], dtype=np.float64)
    num, den = np.zeros_like(w_all), np.zeros_like(w_all)
    for i0, i1 in pairs:
        ch0 = np.maximum(px[i0] - med[i0], 1e-12)
        ch1 = px[i1] - med[i1]
        wn = 1.0 - np.exp(-(ch0 * ch0) / (mad[i0] ** 2) / (g_fac * g_fac))
        w_all = np.minimum(w_all, wn)
        R = wn * np.minimum(np.abs(ch1 / ch0), 1e3) + (1.0 - wn)
        lf = lam[i0] * lam[i1] / (lam[i0] - lam[i1])
        var = np.maximum((lf * lf) / np.maximum(R * R, 1e-24) * (mad[i0] ** 2 / (ch0 * ch0) + mad[i1] ** 2 / np.maximum(ch1 * ch1, 1e-24)), 1e-12)
        w = 1.0 / var
        num += np.log(np.maximum(R, 1e-12)) * lf * w
        den += w
    dbeta = np.where(den > 0, num / np.where(den > 0, den, 1.0), 0.0)
    _, pl_h, pl_gate = _planck_ch(dbeta)
    L, a, bb = rgb_to_lab(linear_stars.data[0], linear_stars.data[1], linear_stars.data[2], gamma=False)
    C = np.sqrt(a * a + bb * bb) * pl_gate * max(0.0, p.pscm_saturation) * w_all
    ro, go, bo = lab_to_rgb(L, (C * np.cos(pl_h)).astype(np.float32), (C * np.sin(pl_h)).astype(np.float32), gamma=False, knee=0.98)
    return AstroImage(data=np.stack([ro, go, bo], axis=0), header=linear_stars.header)


def _rational_tonemap(x: np.ndarray, log_d: float, b: float) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0).astype(np.float32)
    sf = max(0.0, min((log_d - 1.0) / 2.0, 12.0))
    k = float(3.0 ** sf)
    u = max(-1.5, min(1.5, (max(0.1, b) - 50.0) / 50.0))
    t = max(1.0 + 0.60 * (u * u * u), 1e-3)
    x_n = np.clip(x / np.maximum(x + t * (1.0 - x), 1e-9), 0.0, 1.0)
    return np.clip((k * x_n) / ((k - 1.0) * x_n + 1.0), 0.0, 1.0).astype(np.float32)


def process_star_pipeline_v21(linear_stars: AstroImage, p: StarComposerParams) -> AstroImage:
    rw, gw, bw = SENSOR_PROFILES.get(p.profile, SENSOR_PROFILES[DEFAULT_PROFILE])
    img = np.clip(linear_stars.data.astype(np.float32, copy=True), 0.0, 1.0)
    if img.shape[0] == 1:
        img = np.repeat(img, 3, axis=0)
    img = cv2.GaussianBlur(np.ascontiguousarray(img.transpose(1, 2, 0)), (0, 0), 0.5).transpose(2, 0, 1)

    anchor = 0.0
    if p.adaptive_anchor:
        L = rw * img[0] + gw * img[1] + bw * img[2]
        sample = L.ravel()[::max(1, L.size // 1_000_000)]
        valid = sample[sample > 0]
        if valid.size >= 0.05 * sample.size and valid.size > 0:
            anchor = max(0.0, float(np.percentile(valid, 5.0)))

    img_anc = np.maximum(img - anchor, 0.0)
    scalar = np.stack([_rational_tonemap(img_anc[c], p.log_d, p.hardness) for c in range(3)], axis=0)

    if p.color_grip > 0.001:
        L_anc = rw * img_anc[0] + gw * img_anc[1] + bw * img_anc[2]
        L_str = _rational_tonemap(L_anc, p.log_d, p.hardness)
        vector = np.clip(np.stack([L_str * (img_anc[c] / (L_anc + 1e-9)) for c in range(3)], axis=0), 0.0, 1.0)
        grip_map = np.full_like(scalar[0], p.color_grip)
        if p.shadow_convergence > 0.01:
            grip_map = grip_map * np.power(np.maximum(0.0, rw * scalar[0] + gw * scalar[1] + bw * scalar[2]), p.shadow_convergence)
        final = vector * grip_map + scalar * (1.0 - grip_map)
    else:
        final = scalar
    final = np.clip(final, 0.0, 1.0).astype(np.float32)

    if p.lsr > 0.001:
        ks = max(3, int(min(final.shape[1], final.shape[2]) / 15.0) | 1)
        hwc = np.ascontiguousarray(final.transpose(1, 2, 0))
        hp = np.maximum(hwc - cv2.GaussianBlur(hwc, (ks, ks), 0), 0.0)
        final = (hwc * (1.0 - p.lsr) + hp * p.lsr).transpose(2, 0, 1)

    if p.optical_healing > 0.05:
        hwc = np.ascontiguousarray(final.transpose(1, 2, 0))
        ycrcb = cv2.cvtColor(hwc, cv2.COLOR_RGB2YCrCb)
        y, cr, cb = cv2.split(ycrcb)
        ks = int(p.optical_healing * 2) + 1
        ks = ks + 1 if ks % 2 == 0 else ks
        cr = cv2.GaussianBlur(cr, (ks, ks), 0)
        cb = cv2.GaussianBlur(cb, (ks, ks), 0)
        final = np.clip(cv2.cvtColor(cv2.merge([y, cr, cb]), cv2.COLOR_YCrCb2RGB), 0.0, 1.0).transpose(2, 0, 1)

    if p.star_reduction > 0.001:
        ks = 3 if p.star_reduction < 0.5 else 5
        ker = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (ks, ks))
        hwc = np.ascontiguousarray(final.transpose(1, 2, 0))
        eroded = cv2.erode(hwc, ker, iterations=1)
        final = (hwc * (1.0 - p.star_reduction) + eroded * p.star_reduction).transpose(2, 0, 1)

    return AstroImage(data=np.ascontiguousarray(final, dtype=np.float32), header=linear_stars.header)


def render_star_composer(starless: AstroImage, linear_stars: AstroImage,
                         balance: Tuple[float, float], p: StarComposerParams) -> Tuple[AstroImage, AstroImage]:
    bal = linear_stars.data.copy()
    if bal.shape[0] >= 3:
        bal[0] *= balance[0]
        bal[2] *= balance[1]
    colored = _apply_pscm(AstroImage(data=np.clip(bal, 0.0, 10.0), header=linear_stars.header), p)
    layer = process_star_pipeline_v21(colored, p)
    if starless.width != layer.width or starless.height != layer.height:
        return starless, layer
    final = (1.0 - (1.0 - starless.data) * (1.0 - layer.data)) if p.blend == "Screen" else np.clip(starless.data + layer.data, 0.0, 1.0)
    return AstroImage(data=np.ascontiguousarray(final, dtype=np.float32), header=starless.header), layer