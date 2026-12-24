# SmartStretch — Seti Astro Statistical Stretch Engine (v3.1.3 Port)
# Derived from Statistical Stretch (Copyright 2026 Cyril Richard / Seti Astro)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations
from dataclasses import dataclass
from typing import List, Tuple
import numpy as np

from core.astro_core import AstroImage


LUMA_WEIGHTS = {
    "rec709": np.array([0.2126, 0.7152, 0.0722], dtype=np.float32),
    "rec601": np.array([0.2990, 0.5870, 0.1140], dtype=np.float32),
    "rec2020": np.array([0.2627, 0.6780, 0.0593], dtype=np.float32),
    "cie1931": np.array([0.176204, 0.812985, 0.0108109], dtype=np.float32),
    "average": np.array([0.3333, 0.3333, 0.3334], dtype=np.float32),
}


@dataclass
class StatStretchParams:
    target_median: float = 0.25
    blackpoint_sigma: float = 5.0
    no_black_clip: bool = False
    linked: bool = True
    normalize: bool = False
    luma_only: bool = True
    luma_mode: str = "rec709"
    luma_blend: float = 0.60
    hdr_compress: bool = True
    hdr_amount: float = 0.25
    hdr_knee: float = 0.55
    apply_curves: bool = False
    curves_boost: float = 0.15


STAT_STRETCH_PRESETS: List[Tuple[str, str, str, bool]] = [
    ("stat_balanced", "SAS Ausgewogen", "Target 0.24, Luma-Blend 0.60, weiches HDR (0.20)", True),
    ("stat_gentle", "SAS Sanft (Dunkel)", "Dunkler Himmel (0.17), σ 5.2, Luma-Blend 0.65", False),
    ("stat_hdr_core", "SAS HDR (Kernschutz)", "Target 0.26, starkes HDR (0.55, Knee 0.45) für helle Kerne", False),
    ("stat_deep", "SAS Tief + Curves", "Target 0.30, Curves +0.20, HDR 0.30 – holt Ausläufer hervor", False),
    ("stat_unlinked", "SAS Unlinked (Neutral)", "Target 0.24, Kanäle getrennt (neutraler Hintergrund)", False),
    ("stat_pure_luma", "SAS Luma 100% (Farbtreu)", "Target 0.24, Luma-Blend 1.00 – max. lineare Stern-/Nebelfarben", False),
]


def _sample_flat(x: np.ndarray, max_n: int = 400_000) -> np.ndarray:
    flat = np.asarray(x, dtype=np.float32).reshape(-1)
    if flat.size <= max_n:
        return flat
    return flat[::max(1, flat.size // max_n)]


def _robust_sigma_lower_half(x: np.ndarray) -> float:
    s = _sample_flat(x)
    med = float(np.median(s))
    lo = s[s <= med]
    if lo.size < 16:
        mad = float(np.median(np.abs(s - med)))
    else:
        med_lo = float(np.median(lo))
        mad = float(np.median(np.abs(lo - med_lo)))
    return 1.4826 * mad


def _compute_bp_sigma(img: np.ndarray, sigma: float) -> float:
    s = _sample_flat(img)
    med = float(np.median(s))
    noise = _robust_sigma_lower_half(img)
    bp = med - float(sigma) * noise
    return float(min(0.99, max(float(np.min(img)), bp)))


def _compute_luminance(rgb: np.ndarray, mode: str) -> np.ndarray:
    if rgb.ndim == 2:
        return np.clip(rgb, 0.0, 1.0).astype(np.float32, copy=False)
    if rgb.shape[2] == 1:
        return np.clip(rgb[..., 0], 0.0, 1.0).astype(np.float32, copy=False)
    w = LUMA_WEIGHTS.get(mode, LUMA_WEIGHTS["rec709"])
    return np.clip(np.tensordot(rgb[..., :3], w, axes=([2], [0])), 0.0, 1.0).astype(np.float32, copy=False)


def _apply_curves_boost(img: np.ndarray, target_median: float, boost: float) -> np.ndarray:
    if boost <= 0.0:
        return np.clip(img, 0.0, 1.0).astype(np.float32, copy=False)
    arr = np.clip(img, 0.0, 1.0).astype(np.float32, copy=False)
    tm = float(target_median)
    cb = float(boost)
    p3x = 0.25 * (1.0 - tm) + tm
    p4x = 0.75 * (1.0 - tm) + tm
    p3y = p3x ** (1.0 - cb)
    p4y = (p4x ** (1.0 - cb)) ** (1.0 - cb)
    xvals = np.array([0.0, 0.5 * tm, tm, p3x, p4x, 1.0], dtype=np.float32)
    yvals = np.array([0.0, 0.5 * tm, tm, p3y, p4y, 1.0], dtype=np.float32)
    return np.clip(np.interp(arr, xvals, yvals), 0.0, 1.0).astype(np.float32, copy=False)


def _hdr_compress_highlights(x: np.ndarray, amount: float, knee: float) -> np.ndarray:
    a = float(np.clip(amount, 0.0, 1.0))
    if a <= 0.0:
        return x.astype(np.float32, copy=False)
    k = float(np.clip(knee, 0.05, 0.99))
    y = x.astype(np.float32, copy=False)
    hi = y > k
    if not np.any(hi):
        return np.clip(y, 0.0, 1.0).astype(np.float32, copy=False)
    t = np.clip((y[hi] - k) / (1.0 - k), 0.0, 1.0)
    m1 = float(np.clip(1.0 + 4.0 * a, 1.0, 5.0))
    t2 = t * t
    t3 = t2 * t
    f = (t3 - 2.0 * t2 + t) + (-2.0 * t3 + 3.0 * t2) + (t3 - t2) * m1
    y2 = y.copy()
    y2[hi] = k + (1.0 - k) * np.clip(f, 0.0, 1.0)
    return np.clip(y2, 0.0, 1.0).astype(np.float32, copy=False)


def _recombine_luminance(rgb: np.ndarray, new_L: np.ndarray, mode: str, soft_knee: float = 0.0) -> np.ndarray:
    w = LUMA_WEIGHTS.get(mode, LUMA_WEIGHTS["rec709"])
    Y = rgb[..., 0] * w[0] + rgb[..., 1] * w[1] + rgb[..., 2] * w[2]
    s = new_L / (Y + 1e-6)
    if soft_knee > 0.0:
        k = float(np.clip(soft_knee, 0.0, 1.0))
        s = s / (1.0 + k * (s - 1.0))
    return np.clip(rgb * s[..., None], 0.0, 1.0).astype(np.float32, copy=False)


def _hdr_compress_color(rgb: np.ndarray, amount: float, knee: float, mode: str) -> np.ndarray:
    if amount <= 0.0:
        return rgb
    Y = _compute_luminance(rgb, mode)
    Yc = _hdr_compress_highlights(Y, amount, knee)
    return _recombine_luminance(rgb, Yc, mode, soft_knee=0.25)


def _mtf_stretch_plane(plane: np.ndarray, target_median: float, bp: float) -> np.ndarray:
    rescaled = np.clip((plane - bp) / max(1.0 - bp, 1e-12), 0.0, 1.0)
    med = float(np.median(_sample_flat(rescaled)))
    num = (med - 1.0) * target_median * rescaled
    den = med * (target_median + rescaled - 1.0) - target_median * rescaled
    den = np.where(np.abs(den) < 1e-12, 1e-12, den)
    return np.clip(num / den, 0.0, 1.0).astype(np.float32, copy=False)


def _stretch_mono(mono: np.ndarray, p: StatStretchParams) -> np.ndarray:
    tm = float(np.clip(p.target_median, 0.01, 0.99))
    bp = float(np.min(mono)) if p.no_black_clip else _compute_bp_sigma(mono, p.blackpoint_sigma)
    out = _mtf_stretch_plane(mono, tm, bp)
    if p.apply_curves and p.curves_boost > 0.0:
        out = _apply_curves_boost(out, tm, p.curves_boost)
    if p.hdr_compress and p.hdr_amount > 0.0:
        out = _hdr_compress_highlights(out, p.hdr_amount, p.hdr_knee)
    if p.normalize:
        mx = float(np.max(out))
        if mx > 0.0:
            out = out / mx
    return np.clip(out, 0.0, 1.0).astype(np.float32, copy=False)


def stat_stretch(img: AstroImage, p: StatStretchParams) -> AstroImage:
    """Führt den Seti Astro Statistical Stretch auf AstroImage (C, H, W) aus."""
    arr = np.nan_to_num(img.data.astype(np.float32, copy=False), nan=0.0, posinf=1.0, neginf=0.0)
    if arr.shape[0] == 1:
        out_m = _stretch_mono(arr[0], p)
        return AstroImage(data=np.ascontiguousarray(out_m[np.newaxis, :, :]), header=img.header)

    rgb = np.clip(np.ascontiguousarray(arr[:3].transpose(1, 2, 0), dtype=np.float32), 0.0, 1.0)
    tm = float(np.clip(p.target_median, 0.01, 0.99))

    if p.luma_only:
        b = float(np.clip(p.luma_blend, 0.0, 1.0))
        bp = float(np.min(rgb)) if p.no_black_clip else _compute_bp_sigma(rgb, p.blackpoint_sigma)
        linked_out = _mtf_stretch_plane(rgb, tm, bp)
        if p.apply_curves and p.curves_boost > 0.0:
            linked_out = _apply_curves_boost(linked_out, tm, p.curves_boost)
        if p.hdr_compress and p.hdr_amount > 0.0:
            linked_out = _hdr_compress_color(linked_out, p.hdr_amount, p.hdr_knee, p.luma_mode)
        if p.normalize:
            mx = float(np.max(linked_out))
            if mx > 0.0:
                linked_out = linked_out / mx

        if b <= 0.0:
            out_hwc = linked_out
        else:
            L = _compute_luminance(rgb, p.luma_mode)
            Ls = _stretch_mono(L, StatStretchParams(
                target_median=tm, blackpoint_sigma=p.blackpoint_sigma, no_black_clip=p.no_black_clip,
                apply_curves=p.apply_curves, curves_boost=p.curves_boost,
                hdr_compress=p.hdr_compress, hdr_amount=p.hdr_amount, hdr_knee=p.hdr_knee,
                normalize=False,
            ))
            luma_out = _recombine_luminance(rgb, Ls, p.luma_mode, soft_knee=0.0)
            if p.normalize:
                mx = float(np.max(luma_out))
                if mx > 0.0:
                    luma_out = luma_out / mx
            out_hwc = np.clip((1.0 - b) * linked_out + b * luma_out, 0.0, 1.0).astype(np.float32, copy=False)
    else:
        if p.linked:
            bp = float(np.min(rgb)) if p.no_black_clip else _compute_bp_sigma(rgb, p.blackpoint_sigma)
            out_hwc = _mtf_stretch_plane(rgb, tm, bp)
        else:
            out_hwc = np.empty_like(rgb)
            for c in range(3):
                ch = rgb[..., c]
                bp = float(np.min(ch)) if p.no_black_clip else _compute_bp_sigma(ch, p.blackpoint_sigma)
                out_hwc[..., c] = _mtf_stretch_plane(ch, tm, bp)

        if p.apply_curves and p.curves_boost > 0.0:
            out_hwc = _apply_curves_boost(out_hwc, tm, p.curves_boost)
        if p.hdr_compress and p.hdr_amount > 0.0:
            out_hwc = _hdr_compress_color(out_hwc, p.hdr_amount, p.hdr_knee, p.luma_mode)
        if p.normalize:
            mx = float(np.max(out_hwc))
            if mx > 0.0:
                out_hwc = out_hwc / mx
        out_hwc = np.clip(out_hwc, 0.0, 1.0).astype(np.float32, copy=False)

    return AstroImage(data=np.ascontiguousarray(out_hwc.transpose(2, 0, 1), dtype=np.float32), header=img.header)


def stat_preset_params(preset_key: str, linked: bool = True) -> StatStretchParams:
    if preset_key == "stat_gentle":
        return StatStretchParams(target_median=0.17, blackpoint_sigma=5.2, linked=linked,
                                 luma_only=True, luma_blend=0.65, hdr_compress=True, hdr_amount=0.25, hdr_knee=0.55)
    if preset_key == "stat_hdr_core":
        return StatStretchParams(target_median=0.26, blackpoint_sigma=5.0, linked=linked,
                                 luma_only=True, luma_blend=0.70, hdr_compress=True, hdr_amount=0.55, hdr_knee=0.45)
    if preset_key == "stat_deep":
        return StatStretchParams(target_median=0.30, blackpoint_sigma=4.8, linked=linked,
                                 luma_only=True, luma_blend=0.60, hdr_compress=True, hdr_amount=0.30, hdr_knee=0.50,
                                 apply_curves=True, curves_boost=0.20)
    if preset_key == "stat_unlinked":
        return StatStretchParams(target_median=0.24, blackpoint_sigma=5.0, linked=False,
                                 luma_only=False, hdr_compress=True, hdr_amount=0.20, hdr_knee=0.55)
    if preset_key == "stat_pure_luma":
        return StatStretchParams(target_median=0.24, blackpoint_sigma=5.0, linked=linked,
                                 luma_only=True, luma_blend=1.00, hdr_compress=True, hdr_amount=0.25, hdr_knee=0.55)
    # stat_balanced
    return StatStretchParams(target_median=0.24, blackpoint_sigma=5.0, linked=linked,
                             luma_only=True, luma_blend=0.60, hdr_compress=True, hdr_amount=0.20, hdr_knee=0.55)


def apply_stat_preset(img: AstroImage, preset_key: str, linked: bool = True) -> AstroImage:
    return stat_stretch(img, stat_preset_params(preset_key, linked=linked))