# SmartStretch — Cosmic Clarity AI4 Engine (Sharpen & Denoise via ONNX Runtime)
# Based on Cosmic Clarity AI4 for Siril by Adrian Knagg-Baugh (2026)
# Original AI models & engine design © Franklin Marek / SetiAstro
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations
from dataclasses import dataclass
import math
import os
from pathlib import Path
import shutil
import tempfile
import time
from typing import Any, Callable, Dict, List, Optional, Tuple
import urllib.request
import zipfile

import cv2
import numpy as np

from core.astro_core import AstroImage

HF_MODELS_URL = "https://huggingface.co/ajekb78/cc_models_mirror/resolve/main/models.zip"

CC_ONNX_FILES: Dict[str, str] = {
    "sharpen_stellar":     "deep_sharp_stellar_AI4.onnx",
    "sharpen_nonstellar":  "deep_nonstellar_sharp_conditional_psf_AI4.onnx",
    "denoise_mono":        "deep_denoise_mono_AI4.onnx",
    "denoise_color":       "deep_denoise_color_AI4.onnx",
    "denoise_mono_lite":   "deep_denoise_mono_AI4_lite.onnx",
    "denoise_color_lite":  "deep_denoise_color_AI4_lite.onnx",
    "denoise_mono_1w":     "deep_denoise_mono_AI4_1w.onnx",
    "denoise_color_1w":    "deep_denoise_color_AI4_1w.onnx",
}

_SESSION_CACHE: Dict[Tuple[str, bool], Any] = {}


@dataclass
class CCSharpenParams:
    mode: str = "Both"                 # "Both" | "Stellar Only" | "Non-Stellar Only"
    stellar_amount: float = 0.50
    nonstellar_amount: float = 0.50
    auto_psf: bool = True
    nonstellar_psf: float = 3.0
    separate_channels: bool = False
    temp_stretch: bool = False
    chunk_size: int = 512
    overlap: int = 64
    use_gpu: bool = True


@dataclass
class CCDenoiseParams:
    mode: str = "full"                 # "full" | "luminance" | "separate"
    strength: float = 0.50
    color_strength: float = 0.50
    variant: str = "full"              # "full" | "lite" | "walking"
    temp_stretch: bool = False
    chunk_size: int = 512
    overlap: int = 64
    use_gpu: bool = True


# =============================================================================
# Modell-Ordner, Status & Download
# =============================================================================

def default_cc_models_dir() -> Path:
    """Erkennt automatisch einen vorhandenen Siril-Cosmic-Clarity-Ordner, sonst lokalen SmartStretch-Ordner."""
    local = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local")))
    siril_cc = local / "siril" / "cosmic_clarity"
    if siril_cc.is_dir() and any(siril_cc.glob("*.onnx")):
        return siril_cc
    return local / "SmartStretch" / "cosmic_clarity"


def _get_ort():
    try:
        import onnxruntime as ort
        return ort
    except ImportError:
        return None


def clear_cc_cache() -> None:
    _SESSION_CACHE.clear()


def inspect_cc_status(models_dir: Path, use_gpu: bool = True) -> Dict[str, Any]:
    """Prüft ONNX Runtime, GPU-Provider und Verfügbarkeit der AI4-Modelle."""
    ort = _get_ort()
    providers: List[str] = []
    active_ep = "None"
    if ort is not None:
        avail = ort.get_available_providers()
        if use_gpu:
            for ep in ("CUDAExecutionProvider", "DmlExecutionProvider", "CoreMLExecutionProvider"):
                if ep in avail:
                    providers.append(ep)
        if "CPUExecutionProvider" in avail:
            providers.append("CPUExecutionProvider")
        active_ep = providers[0] if providers else "CPUExecutionProvider"

    present = {k: (models_dir / fn).is_file() for k, fn in CC_ONNX_FILES.items()}
    return {
        "ort_ok": ort is not None,
        "provider": active_ep,
        "sharpen_ok": present["sharpen_stellar"] and present["sharpen_nonstellar"],
        "denoise_full_ok": present["denoise_mono"] and present["denoise_color"],
        "denoise_lite_ok": present["denoise_mono_lite"] and present["denoise_color_lite"],
        "denoise_1w_ok": present["denoise_mono_1w"] and present["denoise_color_1w"],
        "present": present,
    }


def _get_session(model_file: Path, use_gpu: bool):
    ort = _get_ort()
    if ort is None:
        raise RuntimeError(
            "onnxruntime ist nicht installiert.\n"
            "Bitte installieren mit: pip install onnxruntime-directml"
        )
    if not model_file.is_file():
        raise FileNotFoundError(
            f"Cosmic-Clarity-Modell fehlt:\n{model_file}\n\n"
            "Bitte in den Einstellungen (⚙) den Modell-Ordner wählen oder Modelle herunterladen."
        )
    key = (str(model_file.resolve()), bool(use_gpu))
    if key in _SESSION_CACHE:
        return _SESSION_CACHE[key]

    avail = ort.get_available_providers()
    providers: List[str] = []
    if use_gpu:
        for ep in ("CUDAExecutionProvider", "DmlExecutionProvider", "CoreMLExecutionProvider"):
            if ep in avail:
                providers.append(ep)
    providers.append("CPUExecutionProvider")
    providers = [p for p in providers if p in avail]

    so = ort.SessionOptions()
    so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    so.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    so.enable_mem_pattern = True
    so.enable_cpu_mem_arena = True
    if providers and providers[0] == "DmlExecutionProvider":
        so.intra_op_num_threads = 1
        so.inter_op_num_threads = 1

    sess = ort.InferenceSession(str(model_file), sess_options=so, providers=providers)
    _SESSION_CACHE[key] = sess
    return sess


def download_cc_models(
    target_dir: Path,
    log: Callable[[str], None] = lambda _: None,
    progress: Callable[[float], None] = lambda _: None,
    is_cancelled: Callable[[], bool] = lambda: False,
) -> int:
    """Lädt das Cosmic-Clarity-AI4-Archiv von HuggingFace und installiert alle Sharpen/Denoise-ONNX-Modelle."""
    target_dir.mkdir(parents=True, exist_ok=True)
    needed = set(CC_ONNX_FILES.values())
    tmp_zip = target_dir / "cc_models.zip.part"
    tmp_zip.unlink(missing_ok=True)

    log("Verbinde mit HuggingFace (Cosmic Clarity AI4 Modelle ~2.4 GB)…")
    req = urllib.request.Request(HF_MODELS_URL, headers={"User-Agent": "SmartStretch/0.6"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp, open(tmp_zip, "wb") as fh:
            total = int(resp.headers.get("Content-Length") or 0)
            done = 0
            t_last = time.time()
            while True:
                if is_cancelled():
                    raise InterruptedError("Download abgebrochen.")
                chunk = resp.read(1024 * 1024)
                if not chunk:
                    break
                fh.write(chunk)
                done += len(chunk)
                if total > 0:
                    progress(min(0.90, (done / total) * 0.90))
                now = time.time()
                if now - t_last >= 1.0:
                    t_last = now
                    if total > 0:
                        log(f"Download: {done * 100 // total}% ({done // (1024*1024)} / {total // (1024*1024)} MB)")
                    else:
                        log(f"Download: {done // (1024*1024)} MB…")

        log("Entpacke benötigte Sharpen- & Denoise-ONNX-Modelle…")
        installed = 0
        with zipfile.ZipFile(tmp_zip, "r") as zf:
            members = [m for m in zf.infolist() if not m.is_dir() and Path(m.filename).name in needed]
            if not members:
                raise RuntimeError("Im Archiv wurden keine passenden AI4-ONNX-Modelle gefunden.")
            for idx, info in enumerate(members, 1):
                if is_cancelled():
                    raise InterruptedError("Abgebrochen.")
                out_p = target_dir / Path(info.filename).name
                with zf.open(info, "r") as src, open(out_p, "wb") as dst:
                    shutil.copyfileobj(src, dst)
                installed += 1
                progress(0.90 + 0.10 * (idx / len(members)))
                log(f"Installiert: {out_p.name}")
        clear_cc_cache()
        return installed
    finally:
        tmp_zip.unlink(missing_ok=True)


# =============================================================================
# Exakter invertierbarer MTF Pre-Stretch / Unstretch (auch für StarNet++!)
# =============================================================================

def mtf_pre_stretch(hwc_or_2d: np.ndarray, target_median: float = 0.25) -> Tuple[np.ndarray, float, List[float]]:
    """Invertierbarer Midtone-Stretch für lineare Astrodaten vor KI-Modellen."""
    x = hwc_or_2d.astype(np.float32, copy=True)
    omin = float(np.min(x))
    x -= omin
    t = float(target_median)

    if x.ndim == 2:
        m0 = float(np.median(x))
        om = [m0]
        if m0 > 0.0:
            den = m0 * (t + x - 1.0) - t * x
            x = np.where(np.abs(den) > 1e-12, (m0 - 1.0) * t * x / den, x)
    else:
        om = []
        for c in range(x.shape[2]):
            m0 = float(np.median(x[..., c]))
            om.append(m0)
            if m0 > 0.0:
                ch = x[..., c]
                den = m0 * (t + ch - 1.0) - t * ch
                x[..., c] = np.where(np.abs(den) > 1e-12, (m0 - 1.0) * t * ch / den, ch)
    return np.clip(x, 0.0, 1.0).astype(np.float32, copy=False), omin, om


def mtf_unstretch(hwc_or_2d: np.ndarray, orig_meds: List[float], orig_min: float,
                  target_median: float = 0.25) -> np.ndarray:
    """Exakte Umkehrung von mtf_pre_stretch zurück in den linearen Raum."""
    y = hwc_or_2d.astype(np.float32, copy=True)
    t = float(target_median)

    def _inv(yc: np.ndarray, m0: float) -> np.ndarray:
        den = t * (m0 - 1.0 + yc) - yc * m0
        return np.where(np.abs(den) > 1e-12, yc * m0 * (t - 1.0) / den, yc)

    if y.ndim == 2:
        if orig_meds[0] > 0.0:
            y = _inv(y, orig_meds[0])
    else:
        for c in range(y.shape[2]):
            if orig_meds[c] > 0.0:
                y[..., c] = _inv(y[..., c], orig_meds[c])
    y += float(orig_min)
    return np.clip(y, 0.0, 1.0).astype(np.float32, copy=False)


# =============================================================================
# Tiling, YCbCr, Auto-PSF & ONNX-Inferenz
# =============================================================================

_M_FWD = np.array([[0.299, 0.587, 0.114], [-0.168736, -0.331264, 0.5], [0.5, -0.418688, -0.081312]], np.float32)
_M_INV = np.array([[1.0, 0.0, 1.402], [1.0, -0.344136, -0.714136], [1.0, 1.772, 0.0]], np.float32)


def _extract_luma(rgb: np.ndarray):
    ycbcr = rgb @ _M_FWD.T
    return ycbcr[..., 0], ycbcr[..., 1] + 0.5, ycbcr[..., 2] + 0.5


def _merge_luma(y: np.ndarray, cb: np.ndarray, cr: np.ndarray) -> np.ndarray:
    ycbcr = np.stack([np.clip(y, 0, 1), np.clip(cb, 0, 1) - 0.5, np.clip(cr, 0, 1) - 0.5], axis=-1)
    return np.clip(ycbcr @ _M_INV.T, 0.0, 1.0).astype(np.float32, copy=False)


def _add_border(arr: np.ndarray, b: int = 16) -> np.ndarray:
    if arr.ndim == 2:
        return np.pad(arr, ((b, b), (b, b)), mode="constant", constant_values=float(np.median(arr)))
    meds = np.median(arr, axis=(0, 1)).astype(np.float32)
    return np.stack([np.pad(arr[..., c], ((b, b), (b, b)), mode="constant", constant_values=float(meds[c])) for c in range(3)], axis=-1)


def _split_tiles(img: np.ndarray, chunk_size: int, overlap: int):
    H, W = img.shape[:2]
    step = max(1, chunk_size - overlap)
    return [(img[i:min(i + chunk_size, H), j:min(j + chunk_size, W)], i, j)
            for i in range(0, H, step) for j in range(0, W, step)]


def _stitch_tiles(tiles, shape: tuple, border: int = 16) -> np.ndarray:
    is_rgb = len(shape) == 3
    out = np.zeros(shape, np.float32)
    wts = np.zeros(shape[:2], np.float32)
    H, W = shape[:2]
    for tile, i, j in tiles:
        h, w = tile.shape[:2]
        bh, bw = min(border, h // 2), min(border, w // 2)
        y0, y1, x0, x1 = i + bh, i + h - bh, j + bw, j + w - bw
        if y1 <= y0 or x1 <= x0:
            continue
        inner = tile[bh:h - bh, bw:w - bw]
        yy0, yy1, xx0, xx1 = max(0, y0), min(H, y1), max(0, x0), min(W, x1)
        if yy1 <= yy0 or xx1 <= xx0:
            continue
        sy0, sx0 = yy0 - y0, xx0 - x0
        sub = inner[sy0:sy0 + yy1 - yy0, sx0:sx0 + xx1 - xx0]
        if is_rgb:
            out[yy0:yy1, xx0:xx1, :] += sub
        else:
            out[yy0:yy1, xx0:xx1] += sub
        wts[yy0:yy1, xx0:xx1] += 1.0
    return out / (np.maximum(wts[:, :, None], 1.0) if is_rgb else np.maximum(wts, 1.0))


def _estimate_psf_radius(tile2d: np.ndarray, default: float = 3.0) -> float:
    """Schnelle, robuste Stern-PSF-Radius-Schätzung (FWHM/2 in px) per OpenCV ohne sep."""
    try:
        t = tile2d.astype(np.float32, copy=False)
        bg = cv2.GaussianBlur(t, (0, 0), 7.0)
        hp = t - bg
        med = float(np.median(hp))
        sigma = 1.4826 * float(np.median(np.abs(hp - med)))
        if sigma < 1e-6:
            return default
        mask = ((hp > med + 6.0 * sigma) & (t < 0.92)).astype(np.uint8)
        n, _, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
        radii = []
        for idx in range(1, n):
            area = int(stats[idx, cv2.CC_STAT_AREA])
            w = int(stats[idx, cv2.CC_STAT_WIDTH])
            h = int(stats[idx, cv2.CC_STAT_HEIGHT])
            if 4 <= area <= 180 and max(w, h) <= 2.2 * max(1, min(w, h)):
                radii.append(math.sqrt(area / math.pi) * 0.85)
        if len(radii) >= 3:
            return float(np.clip(np.median(radii), 1.0, 8.0))
    except Exception:
        pass
    return default


def _ort_pad32(nchw: np.ndarray) -> Tuple[np.ndarray, int, int]:
    h, w = nchw.shape[2], nchw.shape[3]
    ph, pw = (-h) % 32, (-w) % 32
    if ph or pw:
        nchw = np.pad(nchw, ((0, 0), (0, 0), (0, ph), (0, pw)), mode="reflect")
    return nchw, h, w


def _pick_io(sess):
    ins = sess.get_inputs()
    out_name = sess.get_outputs()[0].name
    img_name = psf_name = None
    for i in ins:
        rank = len(i.shape) if i.shape else 0
        if rank == 4:
            img_name = i.name
        elif rank in (1, 2):
            psf_name = i.name
    img_name = img_name or ins[0].name
    if len(ins) > 1 and psf_name is None:
        psf_name = ins[1].name
    return img_name, psf_name, out_name


def _run_2d(sess, tile2d: np.ndarray, psf01: Optional[float] = None) -> np.ndarray:
    t = np.asarray(tile2d, np.float32)
    nchw = np.tile(t[None, None, :, :], (1, 3, 1, 1))
    nchw, h0, w0 = _ort_pad32(nchw)
    img_n, psf_n, out_n = _pick_io(sess)
    feed = {img_n: nchw}
    if psf01 is not None and psf_n is not None:
        feed[psf_n] = np.array([[float(psf01)]], dtype=np.float32)
    raw = sess.run([out_n], feed)[0]
    return raw[0, 0, :h0, :w0].astype(np.float32, copy=False)


def _run_rgb(sess, tile_rgb: np.ndarray) -> np.ndarray:
    nchw = np.ascontiguousarray(np.transpose(np.asarray(tile_rgb, np.float32), (2, 0, 1))[None, ...])
    nchw, h0, w0 = _ort_pad32(nchw)
    img_n, _, out_n = _pick_io(sess)
    raw = sess.run([out_n], {img_n: nchw})[0]
    return np.transpose(raw[0], (1, 2, 0))[:h0, :w0].astype(np.float32, copy=False)


# =============================================================================
# Öffentliche SmartStretch-Funktionen (AstroImage -> AstroImage)
# =============================================================================

def cc_sharpen(
    img: AstroImage, p: CCSharpenParams, models_dir: Path,
    progress: Callable[[float], None] = lambda _: None,
    log: Callable[[str], None] = lambda _: None,
    is_cancelled: Callable[[], bool] = lambda: False,
) -> AstroImage:
    """Cosmic Clarity AI4 Sharpen (Stellar & Non-Stellar mit Auto-PSF)."""
    st_sess = _get_session(models_dir / CC_ONNX_FILES["sharpen_stellar"], p.use_gpu) if p.mode in ("Both", "Stellar Only") else None
    ns_sess = _get_session(models_dir / CC_ONNX_FILES["sharpen_nonstellar"], p.use_gpu) if p.mode in ("Both", "Non-Stellar Only") else None
    ep = (st_sess or ns_sess).get_providers()[0]
    log(f"Cosmic Clarity Sharpen ({p.mode}, Backend: {ep})…")

    is_mono = img.channels == 1
    hwc = np.repeat(img.data[0][..., None], 3, axis=2) if is_mono else np.ascontiguousarray(img.data[:3].transpose(1, 2, 0), np.float32)
    hwc = np.clip(hwc, 0.0, 1.0)
    b = _add_border(hwc, 16)

    stretch_needed = p.temp_stretch or float(np.median(b - float(b.min()))) < 0.08
    if stretch_needed:
        b, omin, omeds = mtf_pre_stretch(b, 0.25)
    else:
        omin, omeds = 0.0, []

    psf_ref, _, _ = _extract_luma(b)

    def _proc_plane(plane: np.ndarray, p_start: float, p_span: float) -> np.ndarray:
        passes = 2 if p.mode == "Both" else 1
        step_span = p_span / passes
        cur_p = p_start

        if st_sess is not None:
            tiles = _split_tiles(plane, p.chunk_size, p.overlap)
            out = []
            for k, (ch, i, j) in enumerate(tiles, 1):
                if is_cancelled():
                    raise InterruptedError("Abgebrochen.")
                y = _run_2d(st_sess, ch)
                out.append(((1.0 - p.stellar_amount) * ch + p.stellar_amount * y, i, j))
                progress(cur_p + step_span * (k / max(1, len(tiles))))
            plane = _stitch_tiles(out, plane.shape)
            cur_p += step_span

        if ns_sess is not None:
            tiles = _split_tiles(plane, p.chunk_size, p.overlap)
            out = []
            for k, (ch, i, j) in enumerate(tiles, 1):
                if is_cancelled():
                    raise InterruptedError("Abgebrochen.")
                r = _estimate_psf_radius(psf_ref[i:i + ch.shape[0], j:j + ch.shape[1]], p.nonstellar_psf) if p.auto_psf else p.nonstellar_psf
                psf01 = float(np.clip(math.log2(max(r, 1.0)) / 3.0, 0.0, 1.0))
                y = _run_2d(ns_sess, ch, psf01=psf01)
                out.append(((1.0 - p.nonstellar_amount) * ch + p.nonstellar_amount * y, i, j))
                progress(cur_p + step_span * (k / max(1, len(tiles))))
            plane = _stitch_tiles(out, plane.shape)
        return plane

    if is_mono:
        y2 = _proc_plane(b[..., 0], 0.0, 1.0)
        res = np.repeat(y2[..., None], 3, axis=2)
    elif p.separate_channels:
        res = np.empty_like(b)
        for c in range(3):
            res[..., c] = _proc_plane(b[..., c], c / 3.0, 1.0 / 3.0)
    else:
        y, cb, cr = _extract_luma(b)
        res = _merge_luma(_proc_plane(y, 0.0, 1.0), cb, cr)

    if stretch_needed:
        res = mtf_unstretch(res, omeds, omin, 0.25)
    res = np.clip(res[16:-16, 16:-16, :], 0.0, 1.0).astype(np.float32, copy=False)
    out_chw = res[..., 0][None, :, :] if is_mono else res.transpose(2, 0, 1)
    return AstroImage(data=np.ascontiguousarray(out_chw, dtype=np.float32), header=img.header)


def cc_denoise(
    img: AstroImage, p: CCDenoiseParams, models_dir: Path,
    progress: Callable[[float], None] = lambda _: None,
    log: Callable[[str], None] = lambda _: None,
    is_cancelled: Callable[[], bool] = lambda: False,
) -> AstroImage:
    """Cosmic Clarity AI4 Denoise (Full / Lite / Walking Noise)."""
    suffix = "_lite" if p.variant == "lite" else ("_1w" if p.variant == "walking" else "")
    mono_sess = _get_session(models_dir / CC_ONNX_FILES[f"denoise_mono{suffix}"], p.use_gpu)
    color_sess = _get_session(models_dir / CC_ONNX_FILES[f"denoise_color{suffix}"], p.use_gpu) if (img.channels >= 3 and p.mode == "full") else None
    ep = mono_sess.get_providers()[0]
    log(f"Cosmic Clarity Denoise ({p.mode}, {p.variant}, Backend: {ep})…")

    is_mono = img.channels == 1
    if is_mono:
        m0 = np.clip(img.data[0].astype(np.float32, copy=False), 0.0, 1.0)
        sn = p.temp_stretch or float(np.median(m0 - float(m0.min()))) < 0.05
        ms, omin, omeds = mtf_pre_stretch(m0, 0.25) if sn else (m0, 0.0, [])
        mb = _add_border(ms, 16)
        tiles = _split_tiles(mb, p.chunk_size, p.overlap)
        out = []
        for k, (ch, i, j) in enumerate(tiles, 1):
            if is_cancelled():
                raise InterruptedError("Abgebrochen.")
            out.append((_run_2d(mono_sess, ch), i, j))
            progress(k / max(1, len(tiles)))
        dm = _stitch_tiles(out, mb.shape)
        res = np.clip((1.0 - p.strength) * mb + p.strength * dm, 0.0, 1.0)
        if sn:
            res = mtf_unstretch(res, omeds, omin, 0.25)
        res = np.clip(res[16:-16, 16:-16], 0.0, 1.0).astype(np.float32)
        return AstroImage(data=np.ascontiguousarray(res[None, :, :]), header=img.header)

    rgb = np.clip(np.ascontiguousarray(img.data[:3].transpose(1, 2, 0), np.float32), 0.0, 1.0)
    sn = p.temp_stretch or float(np.median(rgb - float(rgb.min()))) < 0.05
    rs, omin, omeds = mtf_pre_stretch(rgb, 0.25) if sn else (rgb, 0.0, [])
    rb = _add_border(rs, 16)

    if p.mode == "separate":
        out_ch = []
        for c in range(3):
            tiles = _split_tiles(rb[..., c], p.chunk_size, p.overlap)
            out = []
            for k, (ch, i, j) in enumerate(tiles, 1):
                if is_cancelled():
                    raise InterruptedError("Abgebrochen.")
                out.append((_run_2d(mono_sess, ch), i, j))
                progress((c + k / max(1, len(tiles))) / 3.0)
            dc = _stitch_tiles(out, rb[..., c].shape)
            out_ch.append((1.0 - p.strength) * rb[..., c] + p.strength * dc)
        den = np.stack(out_ch, axis=-1)
    elif p.mode == "luminance":
        y, cb, cr = _extract_luma(rb)
        tiles = _split_tiles(y, p.chunk_size, p.overlap)
        out = []
        for k, (ch, i, j) in enumerate(tiles, 1):
            if is_cancelled():
                raise InterruptedError("Abgebrochen.")
            out.append((_run_2d(mono_sess, ch), i, j))
            progress(k / max(1, len(tiles)))
        dy = _stitch_tiles(out, y.shape)
        den = _merge_luma((1.0 - p.strength) * y + p.strength * dy, cb, cr)
    else:  # full: Luma via mono + Chroma via color
        y, cb, cr = _extract_luma(rb)
        tiles_l = _split_tiles(y, p.chunk_size, p.overlap)
        out_l = []
        for k, (ch, i, j) in enumerate(tiles_l, 1):
            if is_cancelled():
                raise InterruptedError("Abgebrochen.")
            out_l.append((_run_2d(mono_sess, ch), i, j))
            progress(0.5 * (k / max(1, len(tiles_l))))
        dy = _stitch_tiles(out_l, y.shape)
        y2 = (1.0 - p.strength) * y + p.strength * dy

        tiles_c = _split_tiles(rb, p.chunk_size, p.overlap)
        out_c = []
        assert color_sess is not None
        for k, (ch, i, j) in enumerate(tiles_c, 1):
            if is_cancelled():
                raise InterruptedError("Abgebrochen.")
            out_c.append((_run_rgb(color_sess, ch), i, j))
            progress(0.5 + 0.5 * (k / max(1, len(tiles_c))))
        den_rgb = _stitch_tiles(out_c, rb.shape)
        _, cb_d, cr_d = _extract_luma(den_rgb)
        den = _merge_luma(y2, (1.0 - p.color_strength) * cb + p.color_strength * cb_d,
                          (1.0 - p.color_strength) * cr + p.color_strength * cr_d)

    den = np.clip(den, 0.0, 1.0)
    if sn:
        den = mtf_unstretch(den, omeds, omin, 0.25)
    den = np.clip(den[16:-16, 16:-16, :], 0.0, 1.0).astype(np.float32, copy=False)
    return AstroImage(data=np.ascontiguousarray(den.transpose(2, 0, 1), dtype=np.float32), header=img.header)