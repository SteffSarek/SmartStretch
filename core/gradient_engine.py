# Nebulastretch — AutoGradientRemoval Engine
# Derived from AutoGradientRemoval v1.1.0 for Siril by Cyril Richard (2026)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations
from dataclasses import dataclass
from typing import Callable, Tuple
import concurrent.futures
import threading
import numpy as np

from core.astro_core import AstroImage


@dataclass
class AGRParams:
    scale: float = 5.0
    smoothness: float = 1.0
    protect: bool = True
    protect_threshold: float = 0.05
    protect_amount: float = 0.5
    simplified: bool = False
    degree: int = 1
    downsample: int = 4
    mode: str = "subtract"   # "subtract" | "divide"


def _box1d(a: np.ndarray, r: int, axis: int) -> np.ndarray:
    if r < 1:
        return a
    n = a.shape[axis]
    w = 2 * r + 1
    pad = [(0, 0)] * a.ndim
    pad[axis] = (r, r)
    ap = np.pad(a, pad, mode="edge")
    cs = np.cumsum(ap, axis=axis)
    z = np.zeros_like(np.take(cs, [0], axis=axis))
    cs = np.concatenate([z, cs], axis=axis)
    hi = [slice(None)] * a.ndim
    lo = [slice(None)] * a.ndim
    hi[axis] = slice(w, w + n)
    lo[axis] = slice(0, n)
    return (cs[tuple(hi)] - cs[tuple(lo)]) / w


def _lowpass(img: np.ndarray, r: int, passes: int = 3) -> np.ndarray:
    a = img.astype(np.float64, copy=False)
    for _ in range(passes):
        a = _box1d(a, r, axis=1)
        a = _box1d(a, r, axis=0)
    return a


def _mad_sigma(x: np.ndarray) -> Tuple[float, float]:
    med = float(np.median(x))
    mad = float(np.median(np.abs(x - med)))
    return med, 1.4826 * mad + 1e-12


def _poly_basis(h: int, w: int, degree: int):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    xn = xx / max(1, w - 1) * 2.0 - 1.0
    yn = yy / max(1, h - 1) * 2.0 - 1.0
    return [(xn ** i) * (yn ** j) for i in range(degree + 1) for j in range(degree + 1 - i)]


def _poly_fit(ch: np.ndarray, mask: np.ndarray, terms) -> np.ndarray:
    A = np.stack([t[mask] for t in terms], axis=1)
    coef, *_ = np.linalg.lstsq(A, ch[mask], rcond=None)
    model = np.zeros(ch.shape, dtype=np.float64)
    for c, t in zip(coef, terms):
        model += c * t
    return model


def _inpaint_lowpass(img: np.ndarray, mask: np.ndarray, radius: int, n_fill: int = 10, passes: int = 2) -> np.ndarray:
    if not mask.any():
        return np.zeros(img.shape, dtype=np.float64)
    if mask.all():
        return _lowpass(img, radius, passes)
    known_mean = float(img[mask].mean())
    filled = np.where(mask, img, known_mean).astype(np.float64)
    for _ in range(n_fill):
        sm = _lowpass(filled, radius, passes)
        filled = np.where(mask, img, sm)
    return _lowpass(filled, radius, passes)


def _structure_mask(residual: np.ndarray, model_radius: int, thr: float, amount: float) -> np.ndarray:
    det = (residual > thr).astype(np.float64)
    if det.max() == 0:
        return np.zeros(residual.shape, dtype=bool)
    grow_r = max(1, int(round(model_radius * (0.5 + amount))))
    grown = _lowpass(det, grow_r, passes=2)
    return grown > ((1.0 - amount) * 0.5 + 1e-3)


def _estimate_bg(ch: np.ndarray, radius: int, smoothness: float, protect: bool,
                 protect_thr: float, protect_amt: float, use_poly: bool, degree: int,
                 log: Callable[[str], None]) -> np.ndarray:
    radius = max(1, int(round(radius)))
    terms = _poly_basis(ch.shape[0], ch.shape[1], degree) if use_poly else None

    def fit(keep: np.ndarray) -> np.ndarray:
        return _poly_fit(ch, keep, terms) if use_poly else _inpaint_lowpass(ch, keep, radius, passes=3)

    keep = np.ones(ch.shape, dtype=bool)
    model = fit(keep)
    prev = int(keep.sum())
    min_keep = max(16, int(0.02 * keep.size))

    for it in range(20):
        res = ch - model
        med, sigma = _mad_sigma(res[keep] if keep.any() else res.ravel())
        new_keep = (res <= med + 2.0 * sigma) & (res >= med - 4.0 * sigma)
        if protect:
            new_keep &= ~_structure_mask(res - med, radius, protect_thr, protect_amt)
        if int(new_keep.sum()) < min_keep:
            thr = float(np.percentile(res, 100.0 * min_keep / res.size))
            new_keep = res <= thr
        model = fit(new_keep)
        kept = int(new_keep.sum())
        change = abs(kept - prev) / keep.size
        keep, prev = new_keep, kept
        if it > 0 and change < 1e-4:
            log(f"konvergiert nach {it + 1} Iterationen ({100.0 * kept / keep.size:.1f}% Hintergrund)")
            break
    if smoothness > 0 and not use_poly:
        model = _lowpass(model, max(1, int(round(radius * smoothness))), passes=3)
    return model


def _downsample_2d(img: np.ndarray, f: int) -> np.ndarray:
    if f <= 1:
        return img.astype(np.float64, copy=True)
    h, w = img.shape
    hh, ww = (h // f) * f, (w // f) * f
    return img[:hh, :ww].reshape(hh // f, f, ww // f, f).mean(axis=(1, 3))


def _resize_bilinear(img: np.ndarray, oh: int, ow: int) -> np.ndarray:
    h, w = img.shape
    if (h, w) == (oh, ow):
        return img.astype(np.float64, copy=True)
    ys = np.linspace(0, h - 1, oh)
    xs = np.linspace(0, w - 1, ow)
    y0 = np.floor(ys).astype(int)
    y1 = np.minimum(y0 + 1, h - 1)
    x0 = np.floor(xs).astype(int)
    x1 = np.minimum(x0 + 1, w - 1)
    wy = (ys - y0)[:, None]
    wx = (xs - x0)[None, :]
    top = img[np.ix_(y0, x0)] * (1 - wx) + img[np.ix_(y0, x1)] * wx
    bot = img[np.ix_(y1, x0)] * (1 - wx) + img[np.ix_(y1, x1)] * wx
    return top * (1 - wy) + bot * wy


def _correct_channel(ch: np.ndarray, p: AGRParams, log: Callable[[str], None]) -> Tuple[np.ndarray, np.ndarray]:
    h, w = ch.shape
    small = _downsample_2d(ch, p.downsample)
    radius = max(1, int(round(p.scale / 100.0 * min(small.shape))))
    if p.simplified:
        poly = _estimate_bg(small, radius, 0.0, p.protect, p.protect_threshold, p.protect_amount, True, p.degree, log)
        model_small = poly + _estimate_bg(small - poly, radius, p.smoothness, p.protect, p.protect_threshold, p.protect_amount, False, p.degree, log)
    else:
        model_small = _estimate_bg(small, radius, p.smoothness, p.protect, p.protect_threshold, p.protect_amount, False, p.degree, log)
    bg = _resize_bilinear(model_small, h, w)
    level = float(np.median(bg))
    if p.mode == "divide":
        corr = ch / np.maximum(bg, 1e-6) * level
    else:
        corr = ch - bg + level
    return corr, bg


def run_auto_gradient(img: AstroImage, p: AGRParams, log: Callable[[str], None] = lambda _: None) -> Tuple[AstroImage, AstroImage]:
    """Führt AutoGradientRemoval parallel über alle Kanäle aus. Gibt (korrigiert, hintergrundmodell) zurück."""
    c_count = img.channels
    out = np.empty_like(img.data, dtype=np.float32)
    bg_out = np.empty_like(img.data, dtype=np.float32)
    lock = threading.Lock()

    def work(c: int):
        def clog(msg: str) -> None:
            with lock:
                log(f"AutoGradient [Kanal {c + 1}/{c_count}]: {msg}")
        corr, bg = _correct_channel(img.data[c].astype(np.float64), p, clog)
        return c, corr, bg

    with concurrent.futures.ThreadPoolExecutor(max_workers=c_count) as ex:
        for c, corr, bg in ex.map(work, range(c_count)):
            out[c] = np.clip(corr, 0.0, 1.0).astype(np.float32)
            bg_out[c] = np.clip(bg, 0.0, 1.0).astype(np.float32)

    return AstroImage(data=out, header=img.header), AstroImage(data=bg_out, header=img.header)