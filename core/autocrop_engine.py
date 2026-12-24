# Nebulastretch — Hybrid AutoCrop Engine (Contour + LIR + Noise Refinement)
# Contour & Largest-Interior-Rectangle approach inspired by AutoCrop v1.1
# Copyright (c) 2025 Gottfried Rotter (MIT License), combined with local
# neighbor-difference noise edge refinement.
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations
from dataclasses import dataclass
from typing import Tuple
import math
import numpy as np
import cv2

from core.astro_core import AstroImage, CropRect


@dataclass
class AutoCropParams:
    refine_noise: bool = True
    noise_tolerance: float = 1.25   # kleiner = strenger (1.05 .. 2.50)
    margin: int = 8                 # Sicherheitsrand in Pixeln


def _largest_interior_rect(mask_bool: np.ndarray) -> Tuple[int, int, int, int]:
    """Exaktes Largest Interior Rectangle (x, y, w, h) in einer 2D-Bool-Maske (ohne numba)."""
    mh, mw = mask_bool.shape
    heights = np.zeros(mw + 1, dtype=np.int32)
    best_area = 0
    best_rect = (0, 0, mw, mh)
    for y in range(mh):
        heights[:mw] = np.where(mask_bool[y], heights[:mw] + 1, 0)
        h_list = heights.tolist()
        stack = []  # (start_x, height)
        for x in range(mw + 1):
            h_cur = h_list[x]
            start = x
            while stack and stack[-1][1] > h_cur:
                sx, sh = stack.pop()
                area = sh * (x - sx)
                if area > best_area:
                    best_area = area
                    best_rect = (sx, y - sh + 1, x - sx, sh)
                start = sx
            if h_cur > 0 and (not stack or stack[-1][1] < h_cur):
                stack.append((start, h_cur))
    return best_rect


def _detect_lir_bounds(gray: np.ndarray) -> Tuple[int, int, int, int]:
    """Stufe 1: Findet das größte gültige Innenrechteck (x0, y0, x1, y1) innerhalb der Außenkontur."""
    h, w = gray.shape
    sample = gray[::max(1, h // 400), ::max(1, w // 400)]
    valid = sample[sample > 1e-5]
    if valid.size < 100:
        return 0, 0, w, h

    # Schwelle an den dunkelsten 15 % des echten Himmels ausrichten (robust gegen große Nebel)
    p15 = float(np.percentile(valid, 15))
    thr = max(1e-5, p15 * 0.35)
    mask = ((gray > 1e-5) & (gray >= thr)).astype(np.uint8) * 255

    # Wenn fast das gesamte Bild gültig ist (>99.8 %), sparen wir uns Kontur/LIR
    if float(np.count_nonzero(mask)) / mask.size > 0.998:
        return 0, 0, w, h

    # Für schnelles & exaktes LIR auf max. 360 px verkleinern
    scale = min(1.0, 360.0 / float(max(w, h)))
    if scale < 1.0:
        mw, mh = max(16, int(round(w * scale))), max(16, int(round(h * scale)))
        small = cv2.resize(mask, (mw, mh), interpolation=cv2.INTER_AREA)
        small = (small >= 200).astype(np.uint8) * 255
    else:
        small = mask
        mh, mw = h, w

    # Kleine interne Lücken schließen, ohne äußere schwarze Dreiecke zu überbrücken
    ker = np.ones((3, 3), np.uint8)
    small = cv2.morphologyEx(small, cv2.MORPH_CLOSE, ker)

    contours, _ = cv2.findContours(small, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return 0, 0, w, h

    best_cnt = max(contours, key=cv2.contourArea)
    filled = np.zeros_like(small, dtype=np.uint8)
    cv2.drawContours(filled, [best_cnt], -1, 255, thickness=cv2.FILLED)

    lx, ly, lw, lh = _largest_interior_rect(filled > 0)
    if lw < 8 or lh < 8:
        return 0, 0, w, h

    # Konservativ nach innen auf Originalauflösung zurückskalieren
    sx, sy = w / float(mw), h / float(mh)
    x0 = min(w - 2, max(0, int(math.ceil(lx * sx))))
    y0 = min(h - 2, max(0, int(math.ceil(ly * sy))))
    x1 = max(x0 + 2, min(w, int(math.floor((lx + lw) * sx))))
    y1 = max(y0 + 2, min(h, int(math.floor((ly + lh) * sy))))
    return x0, y0, x1, y1


def _refine_noise_edges(gray: np.ndarray, tolerance: float) -> Tuple[int, int, int, int]:
    """Stufe 2: Iterativer Rausch-Feinschnitt ('Pac-Man') mit lokaler Nachbar-Differenz (sternen- & nebelrobust)."""
    h, w = gray.shape
    if h < 120 or w < 120:
        return 0, 0, 0, 0

    # Sterne über 90. Perzentil der Nachbar-Differenzen abschneiden
    sub = gray[::max(1, h // 350), ::max(1, w // 350)]
    diffs = np.abs(np.diff(sub, axis=1))
    clip = float(np.percentile(diffs, 90)) if diffs.size else 1.0
    clip = max(clip, 1e-6)

    def strip_noise(region: np.ndarray, horiz: bool) -> float:
        d = np.abs(np.diff(region, axis=1 if horiz else 0))
        if d.size == 0:
            return 0.0
        n_val = float(np.minimum(clip, d).mean())
        lvl = max(1e-5, float(np.median(region)))
        # Durch sqrt(level) teilen: hellerer Nebel hat mehr Photonenrauschen, ist aber kein Stacking-Rand!
        return n_val / math.sqrt(lvl)

    step_y = max(2, int(round(h * 0.008)))
    step_x = max(2, int(round(w * 0.008)))
    max_y, max_x = int(h * 0.16), int(w * 0.16)

    # Lokale Referenz je Kante (10–18 % innen, nicht die helle Bildmitte)
    ref_top = strip_noise(gray[int(h * 0.10):int(h * 0.18), int(w * 0.10):int(w * 0.90)], True)
    ref_bot = strip_noise(gray[int(h * 0.82):int(h * 0.90), int(w * 0.10):int(w * 0.90)], True)
    ref_lft = strip_noise(gray[int(h * 0.10):int(h * 0.90), int(w * 0.10):int(w * 0.18)], False)
    ref_rgt = strip_noise(gray[int(h * 0.10):int(h * 0.90), int(w * 0.82):int(w * 0.90)], False)

    top = bottom = left = right = 0
    while top + step_y <= max_y and strip_noise(gray[top:top + step_y, left:w - right], True) > ref_top * tolerance:
        top += step_y
    while bottom + step_y <= max_y and strip_noise(gray[h - bottom - step_y:h - bottom, left:w - right], True) > ref_bot * tolerance:
        bottom += step_y
    while left + step_x <= max_x and strip_noise(gray[top:h - bottom, left:left + step_x], False) > ref_lft * tolerance:
        left += step_x
    while right + step_x <= max_x and strip_noise(gray[top:h - bottom, w - right - step_x:w - right], False) > ref_rgt * tolerance:
        right += step_x

    return left, top, right, bottom


def hybrid_auto_crop(img: AstroImage, p: AutoCropParams) -> Tuple[CropRect, str]:
    """Kombiniert Kontur+LIR (schwarze/gedrehte Ränder) mit optionalem Rausch-Feinschnitt."""
    if img.channels >= 3:
        gray = (0.299 * img.data[0] + 0.587 * img.data[1] + 0.114 * img.data[2]).astype(np.float32)
    else:
        gray = img.data[0].astype(np.float32)

    h, w = gray.shape
    x0, y0, x1, y1 = _detect_lir_bounds(gray)
    lir_l, lir_t, lir_r, lir_b = x0, y0, w - x1, h - y1

    fl = ft = fr = fb = 0
    if p.refine_noise:
        fl, ft, fr, fb = _refine_noise_edges(gray[y0:y1, x0:x1], max(1.02, p.noise_tolerance))

    m = max(0, int(p.margin))
    left = min(w // 3, lir_l + fl + m)
    top = min(h // 3, lir_t + ft + m)
    right = min(w // 3, lir_r + fr + m)
    bottom = min(h // 3, lir_b + fb + m)

    rect = CropRect(left=left, top=top, right=right, bottom=bottom)
    nw, nh = max(1, w - left - right), max(1, h - top - bottom)
    kept_pct = 100.0 * (nw * nh) / max(1, w * h)
    summary = (f"LIR: L={lir_l}/T={lir_t}/R={lir_r}/B={lir_b}"
               + (f" · Rausch-Feinschnitt: +{fl}/+{ft}/+{fr}/+{fb}" if p.refine_noise else "")
               + f" · Rand +{m} px → {nw}×{nh} px ({kept_pct:.1f}% Fläche)")
    return rect, summary