# SmartStretch — Arcsinh, Two-Point Deep & Generalised Hyperbolic Stretch (GHS) Engine
# Independent implementation based on published astro stretching equations
# (Lupton/PixInsight Arcsinh, Two-Point Percentile Anchoring & Payne's GHS).
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations
from dataclasses import dataclass
from typing import List, Optional, Tuple
import math
import numpy as np

from core.astro_core import AstroImage


@dataclass
class AltStretchParams:
    engine: str = "ghs"            # "ghs" | "arcsinh"
    linked: bool = True
    # Arcsinh-Parameter
    arcsinh_factor: float = 150.0
    # GHS-Parameter (Generalised Hyperbolic Stretch)
    ghs_d: float = 3.5
    ghs_b: float = 1.0
    ghs_sp: float = 0.05
    ghs_lp: float = 0.0
    ghs_hp: float = 1.0


ALT_STRETCH_PRESETS: List[Tuple[str, str, str, bool]] = [
    ("alt_arcsinh_gentle", "Arcsinh Sanft (150)", "Zurückhaltend, volle Lichter- & Sternreserven", False),
    ("alt_arcsinh_normal", "Arcsinh Normal (350)", "Ausgewogener Allrounder für Galaxien & Nebel", False),
    ("alt_arcsinh_strong", "Arcsinh Kräftig (700)", "Holt schwache Ausläufer & Staub deutlich hoch", False),
    ("alt_deep_linked", "Two-Point Deep (Linked)", "Himmel 0.13, p99 0.59 + Soft Shoulder – volle Farbtreue", True),
    ("alt_deep_unlinked", "Two-Point Deep (Unlinked)", "Himmel 0.13, p99 0.59 getrennt – neutraler Hintergrund", False),
    ("alt_ghs_balanced", "GHS Kräftig (D=6.5, b=2.0)", "Generalised Hyperbolic Stretch für lineare Daten", False),
]


def _sample_valid(arr: np.ndarray, max_n: int = 400_000) -> np.ndarray:
    """Nimmt ein flaches Sample und ignoriert komplett leere schwarze Ränder (0.0)."""
    flat = np.asarray(arr, dtype=np.float32).reshape(-1)
    if flat.size > max_n:
        flat = flat[::max(1, flat.size // max_n)]
    pos = flat[flat > 1e-6]
    return pos if pos.size >= 128 else flat


def _robust_bw(arr: np.ndarray) -> Tuple[float, float]:
    """Stern-robuste Schwarz-/Weißpunkte (0.05% .. 99.99%, Weißpunkt gedeckelt gegen helle Feldsterne)."""
    s = _sample_valid(arr)
    b, p999, p9999 = np.percentile(s, (0.05, 99.9, 99.99))
    cap = float(b) + 4.0 * float(p999 - b)
    w = min(float(p9999), cap)
    if w <= float(b):
        w = float(b) + 1e-4
    return float(b), float(w)


def _solve_arcsinh_factor(med_norm: float, target_sky: float) -> float:
    lo, hi = 1.0, 200_000.0
    if math.asinh(med_norm * lo) / math.asinh(lo) >= target_sky:
        return lo
    for _ in range(48):
        mid = math.sqrt(lo * hi)
        val = math.asinh(med_norm * mid) / math.asinh(mid)
        if val > target_sky:
            hi = mid
        else:
            lo = mid
    return float(math.sqrt(lo * hi))


def _soft_shoulder(y: np.ndarray, top: float, knee: float = 0.80) -> np.ndarray:
    """Rollt Lichter über `knee` sanft auf 1.0 ab, statt Sterne/Kerne hart abzuschneiden."""
    if top <= 1.001:
        return np.clip(y, 0.0, 1.0).astype(np.float32, copy=False)
    hi = y > knee
    if not np.any(hi):
        return np.clip(y, 0.0, 1.0).astype(np.float32, copy=False)
    out = y.copy()
    s = (top - knee) / (1.0 - knee)
    t = (out[hi].astype(np.float64) - knee) / max(1e-9, top - knee)
    out[hi] = knee + (1.0 - knee) * (s * t) / (1.0 + (s - 1.0) * t)
    return np.clip(out, 0.0, 1.0).astype(np.float32, copy=False)


def apply_arcsinh_stretch(img: AstroImage, factor: float = 150.0, linked: bool = True) -> AstroImage:
    """Klassischer robuster Arcsinh-Stretch."""
    arr = np.nan_to_num(img.data.astype(np.float32, copy=False), nan=0.0, posinf=1.0, neginf=0.0)
    f = float(np.clip(factor, 1.0, 2000.0))
    inv_af = 1.0 / math.asinh(f)
    out = np.empty_like(arr, dtype=np.float32)

    if linked or arr.shape[0] == 1:
        b, w = _robust_bw(arr)
        inv_span = 1.0 / max(1e-6, w - b)
        for c in range(arr.shape[0]):
            dn = np.maximum((arr[c] - b) * inv_span + 0.0015, 0.0)
            out[c] = np.clip(np.arcsinh(dn * f) * inv_af, 0.0, 1.0)
    else:
        for c in range(arr.shape[0]):
            b, w = _robust_bw(arr[c])
            inv_span = 1.0 / max(1e-6, w - b)
            dn = np.maximum((arr[c] - b) * inv_span + 0.0015, 0.0)
            out[c] = np.clip(np.arcsinh(dn * f) * inv_af, 0.0, 1.0)

    return AstroImage(data=np.ascontiguousarray(out, dtype=np.float32), header=img.header)


def _solve_deep_channel(ch: np.ndarray, sky_target: float = 0.13, p99_target: float = 0.59, ped_mult: float = 0.42):
    s = _sample_valid(ch)
    b = float(np.percentile(s, 0.05))
    med = float(np.percentile(s, 50.0))
    p99 = float(np.percentile(s, 99.0))
    lo_w = p99
    hi_w = max(p99 + 1e-5, float(np.percentile(s, 99.99)))
    w, ped, f = hi_w, 0.0, 50.0

    for _ in range(36):
        w = 0.5 * (lo_w + hi_w)
        if w <= b:
            w = b + 1e-4
        dn_med = max((med - b) / (w - b), 1e-7)
        ped = ped_mult * dn_med
        f = _solve_arcsinh_factor(dn_med + ped, sky_target)
        out99 = math.asinh(((p99 - b) / (w - b) + ped) * f) / math.asinh(f)
        if out99 > p99_target:
            lo_w = w
        else:
            hi_w = w

    peak = float(np.max(ch))
    top = math.asinh((max(peak - b, 0.0) / max(w - b, 1e-7) + ped) * f) / math.asinh(f)
    return b, w, ped, f, top


def apply_deep_stretch(img: AstroImage, linked: bool = True,
                       sky_target: float = 0.13, p99_target: float = 0.59) -> AstroImage:
    """Two-Point-Anchored Arcsinh mit rationaler Highlight-Schulter."""
    arr = np.nan_to_num(img.data.astype(np.float32, copy=False), nan=0.0, posinf=1.0, neginf=0.0)
    out = np.empty_like(arr, dtype=np.float32)

    if linked or arr.shape[0] == 1:
        b, w, ped, f, top = _solve_deep_channel(arr, sky_target=sky_target, p99_target=p99_target)
        inv_span = 1.0 / max(1e-7, w - b)
        inv_af = 1.0 / math.asinh(f)
        for c in range(arr.shape[0]):
            dn = np.maximum((arr[c] - b) * inv_span, 0.0) + ped
            out[c] = _soft_shoulder((np.arcsinh(dn * f) * inv_af).astype(np.float32), top)
    else:
        for c in range(arr.shape[0]):
            b, w, ped, f, top = _solve_deep_channel(arr[c], sky_target=sky_target, p99_target=p99_target)
            inv_span = 1.0 / max(1e-7, w - b)
            inv_af = 1.0 / math.asinh(f)
            dn = np.maximum((arr[c] - b) * inv_span, 0.0) + ped
            out[c] = _soft_shoulder((np.arcsinh(dn * f) * inv_af).astype(np.float32), top)

    return AstroImage(data=np.ascontiguousarray(out, dtype=np.float32), header=img.header)


def _ghs_lut(D: float, b: float, sp: float, lp: float, hp: float, n: int = 8193) -> Tuple[np.ndarray, np.ndarray]:
    """Berechnet die Generalised-Hyperbolic-Stretch-LUT (Payne) über Integration des Kernels."""
    u = np.linspace(0.0, 1.0, n, dtype=np.float64)
    D = max(0.0, float(D))
    if D <= 1e-9:
        return u, u
    sp = float(np.clip(sp, 0.0, 1.0))
    lp = float(np.clip(min(lp, sp), 0.0, 1.0))
    hp = float(np.clip(max(hp, sp), 0.0, 1.0))

    def kernel(dist: np.ndarray) -> np.ndarray:
        ad = np.abs(dist)
        if b > 0.02:
            return np.power(1.0 + b * D * ad, -(1.0 + 1.0 / b))
        if b >= -0.02:
            return np.exp(-D * ad)
        bb = -float(b)
        return np.power(1.0 + bb * D * ad, -1.0 / bb)

    k = kernel(u - sp)
    if lp > 0.0:
        k_lp = float(kernel(np.array([lp - sp]))[0])
        k = np.where(u < lp, k_lp, k)
    if hp < 1.0:
        k_hp = float(kernel(np.array([hp - sp]))[0])
        k = np.where(u > hp, k_hp, k)

    T = np.empty(n, dtype=np.float64)
    T[0] = 0.0
    T[1:] = np.cumsum(0.5 * (k[1:] + k[:-1]) * (1.0 / (n - 1)))
    T /= max(float(T[-1]), 1e-12)
    return u, T


def estimate_ghs_sp(img: AstroImage) -> float:
    """Schätzt den optimalen Symmetry Point (SP) auf das 15%-Himmels-Perzentil nach Schwarzpunkt-Abzug."""
    arr = np.nan_to_num(img.data.astype(np.float32, copy=False), nan=0.0, posinf=1.0, neginf=0.0)
    b, w = _robust_bw(arr)
    s = _sample_valid(arr)
    p15 = float(np.percentile(s, 15.0))
    sp = (p15 - b) / max(1e-6, w - b) + 0.0015
    return round(float(np.clip(sp, 0.005, 0.40)), 3)


def apply_ghs_stretch(img: AstroImage, p: AltStretchParams) -> AstroImage:
    """Generalised Hyperbolic Stretch (GHS) auf Basis robuster Schwarz-/Weißpunkte."""
    arr = np.nan_to_num(img.data.astype(np.float32, copy=False), nan=0.0, posinf=1.0, neginf=0.0)
    u, T = _ghs_lut(p.ghs_d, p.ghs_b, p.ghs_sp, p.ghs_lp, p.ghs_hp)
    out = np.empty_like(arr, dtype=np.float32)

    if p.linked or arr.shape[0] == 1:
        b, w = _robust_bw(arr)
        inv_span = 1.0 / max(1e-7, w - b)
        for c in range(arr.shape[0]):
            dn = np.clip((arr[c] - b) * inv_span + 0.0015, 0.0, 1.0)
            out[c] = np.interp(dn, u, T).astype(np.float32)
    else:
        for c in range(arr.shape[0]):
            b, w = _robust_bw(arr[c])
            inv_span = 1.0 / max(1e-7, w - b)
            dn = np.clip((arr[c] - b) * inv_span + 0.0015, 0.0, 1.0)
            out[c] = np.interp(dn, u, T).astype(np.float32)

    return AstroImage(data=np.ascontiguousarray(out, dtype=np.float32), header=img.header)


def alt_stretch(img: AstroImage, p: AltStretchParams) -> AstroImage:
    if p.engine == "arcsinh":
        return apply_arcsinh_stretch(img, factor=p.arcsinh_factor, linked=p.linked)
    return apply_ghs_stretch(img, p)


def apply_alt_preset(img: AstroImage, preset_key: str, linked: Optional[bool] = None) -> AstroImage:
    """Wendet eines der 6 Galerie-Presets (Arcsinh / Two-Point Deep / GHS) an."""
    if preset_key == "alt_arcsinh_gentle":
        return apply_arcsinh_stretch(img, factor=150.0, linked=True if linked is None else linked)
    if preset_key == "alt_arcsinh_normal":
        return apply_arcsinh_stretch(img, factor=350.0, linked=True if linked is None else linked)
    if preset_key == "alt_arcsinh_strong":
        return apply_arcsinh_stretch(img, factor=700.0, linked=True if linked is None else linked)
    if preset_key == "alt_deep_linked":
        return apply_deep_stretch(img, linked=True if linked is None else linked)
    if preset_key == "alt_deep_unlinked":
        return apply_deep_stretch(img, linked=False if linked is None else linked)
    # alt_ghs_balanced
    sp = estimate_ghs_sp(img)
    return apply_ghs_stretch(img, AltStretchParams(
        engine="ghs", linked=True if linked is None else linked,
        ghs_d=6.5, ghs_b=2.0, ghs_sp=sp, ghs_lp=0.0, ghs_hp=1.0,
    ))