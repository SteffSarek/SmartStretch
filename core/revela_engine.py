# SmartStretch — VeraLux Revela Engine (À Trous Wavelet Local Contrast & Texture)
# Derived from VeraLux Revela v1.0.2 by Riccardo Paterniti (2025)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations
from dataclasses import dataclass
import numpy as np
import cv2

from core.astro_core import AstroImage


@dataclass
class RevelaParams:
    texture: float = 0.0            # 0.0 .. 1.0 (Mikro-Kontrast: feine Skalen 1–2)
    structure: float = 0.0          # 0.0 .. 1.0 (Volumen: mittlere Skalen 3–5)
    shadow_authority: float = 33.0  # 0 .. 100 (Rausch-Gate)
    isolate_stars: bool = True      # Sterne vor Schärfungs-Ringen schützen


def _atrous_decomposition(img2d: np.ndarray, n_scales: int = 6):
    current = img2d.astype(np.float32, copy=False)
    planes = []
    kernel_1d = np.array([1.0, 4.0, 6.0, 4.0, 1.0], dtype=np.float32) / 16.0
    for s in range(n_scales):
        step = 1 << s
        k_size = 5 + 4 * (step - 1)
        k_dilated = np.zeros((k_size,), dtype=np.float32)
        k_dilated[0::step] = kernel_1d
        smooth = cv2.sepFilter2D(current, -1, k_dilated, k_dilated, borderType=cv2.BORDER_REFLECT)
        planes.append(current - smooth)
        current = smooth
    return planes, current


def _signal_mask(L: np.ndarray, threshold_sigma: float) -> np.ndarray:
    L_norm = L / 100.0
    sample = L_norm.ravel()[::max(1, L_norm.size // 400_000)]
    med = float(np.median(sample))
    mad = float(np.median(np.abs(sample - med)))
    sigma = max(1e-6, 1.4826 * mad)
    noise_floor = med + threshold_sigma * sigma
    mask = np.clip((L_norm - noise_floor) / (2.0 * sigma + 1e-9), 0.0, 1.0).astype(np.float32)
    return cv2.blur(mask, (3, 3), borderType=cv2.BORDER_REFLECT)


def _star_protection(planes) -> np.ndarray:
    e_fine = np.abs(planes[0]) + np.abs(planes[1])
    e_mid = np.abs(planes[2]) + np.abs(planes[3])
    energy = e_fine + 0.5 * e_mid

    sample = energy.ravel()[::max(1, energy.size // 400_000)]
    med = float(np.median(sample))
    mad = float(np.median(np.abs(sample - med)))
    sigma = max(1e-6, 1.4826 * mad)

    thr = med + 4.0 * sigma
    star_map = np.clip((energy - thr) / (2.0 * sigma + 1e-9), 0.0, 1.0).astype(np.float32)
    star_map = cv2.blur(star_map, (5, 5), borderType=cv2.BORDER_REFLECT)
    star_map = np.clip(star_map * 1.5, 0.0, 1.0)
    star_map = cv2.blur(star_map, (5, 5), borderType=cv2.BORDER_REFLECT)
    return np.clip(1.0 - star_map, 0.0, 1.0).astype(np.float32)


def revela_process(img: AstroImage, p: RevelaParams, return_mask: bool = False) -> AstroImage:
    """Wendet VeraLux Revela (À-trous-Wavelets) auf RGB- oder Mono-Bilder an."""
    tex = max(0.0, min(1.0, float(p.texture)))
    str_amt = max(0.0, min(1.0, float(p.structure)))
    if not return_mask and tex <= 1e-4 and str_amt <= 1e-4:
        return img

    is_mono = img.channels < 3
    if is_mono:
        L = np.clip(img.data[0].astype(np.float32, copy=False), 0.0, 1.0) * 100.0
        lab = None
    else:
        hwc = np.clip(np.ascontiguousarray(img.data[:3].transpose(1, 2, 0), dtype=np.float32), 0.0, 1.0)
        lab = cv2.cvtColor(hwc, cv2.COLOR_RGB2Lab)
        L = lab[:, :, 0]

    planes, residual = _atrous_decomposition(L, n_scales=6)
    sigma_thresh = (float(p.shadow_authority) * 0.12) - 3.0
    sig_mask = _signal_mask(L, sigma_thresh)

    if p.isolate_stars:
        star_tex = _star_protection(planes)
        star_str = np.clip(star_tex * star_tex, 0.0, 1.0)
        active_tex = sig_mask * star_tex
        active_str = sig_mask * star_str
    else:
        active_tex = sig_mask
        active_str = sig_mask

    if return_mask:
        return AstroImage(data=np.ascontiguousarray(active_str[np.newaxis, :, :], dtype=np.float32), header=img.header)

    t_gain = 1.0 + tex * 1.5
    planes[0] = planes[0] * (1.0 + (t_gain - 1.0) * active_tex)
    planes[1] = planes[1] * (1.0 + (t_gain - 1.0) * active_tex)

    s_gain = 1.0 + str_amt * 1.0
    for idx in (2, 3, 4):
        planes[idx] = planes[idx] * (1.0 + (s_gain - 1.0) * active_str)

    L_new = np.clip(residual + planes[0] + planes[1] + planes[2] + planes[3] + planes[4] + planes[5], 0.0, 100.0)
    if is_mono:
        out = (L_new / 100.0)[np.newaxis, :, :].astype(np.float32)
        return AstroImage(data=np.ascontiguousarray(out), header=img.header)

    assert lab is not None
    lab[:, :, 0] = L_new
    rgb_out = np.clip(cv2.cvtColor(lab, cv2.COLOR_Lab2RGB), 0.0, 1.0)
    return AstroImage(data=np.ascontiguousarray(rgb_out.transpose(2, 0, 1), dtype=np.float32), header=img.header)