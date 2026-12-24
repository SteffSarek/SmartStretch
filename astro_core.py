# SmartStretch — Core FITS/TIFF I/O, Statistics, Stretch, Lab & Proxy Scaling
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from typing import Any, List, Optional, Tuple
import math
import numpy as np
from astropy.io import fits
import tifffile

try:
    import cv2
except ImportError:
    cv2 = None


def _safe_int(val: Any, default: Optional[int] = None) -> Optional[int]:
    if val is None:
        return default
    try:
        return int(float(str(val).strip()))
    except (ValueError, TypeError):
        return default


def _safe_float(val: Any, default: Optional[float] = None) -> Optional[float]:
    if val is None:
        return default
    try:
        v = float(str(val).strip())
        return v if math.isfinite(v) else default
    except (ValueError, TypeError):
        return default


@dataclass
class AstroImage:
    """Planar float32 image with shape (C, H, W), values in [0, 1], top-down rows."""
    data: np.ndarray
    header: fits.Header

    @property
    def channels(self) -> int:
        return int(self.data.shape[0])

    @property
    def height(self) -> int:
        return int(self.data.shape[1])

    @property
    def width(self) -> int:
        return int(self.data.shape[2])


@dataclass
class HDUInfo:
    index: int
    width: int
    height: int
    channels: int
    filter_name: str
    extname: str
    frames: Optional[int]
    exposure: Optional[float]

    @property
    def role(self) -> Optional[str]:
        for raw in (self.filter_name, self.extname):
            t = raw.upper().replace(" ", "")
            if not t:
                continue
            if t.startswith("SO") or "SII" in t or "S2" in t:
                return "SO"
            if t.startswith("HO") or "HA" in t or "H-ALPHA" in t:
                return "HO"
        return None

    @property
    def label(self) -> str:
        parts = [f"#{self.index + 1}"]
        if self.filter_name:
            parts.append(f"FILTER {self.filter_name}")
        if self.extname:
            parts.append(f"EXT {self.extname}")
        if self.frames:
            parts.append(f"{self.frames} Frames")
        if self.exposure:
            parts.append(f"{self.exposure / 60:.0f} min")
        return " · ".join(parts)


# ---------------------------------------------------------------------------
# FITS / TIFF I/O
# ---------------------------------------------------------------------------

def scan_fits_hdus(path: Path) -> List[HDUInfo]:
    """Liest alle Bild-HDUs einer FITS-Datei (nur Header, keine Pixel)."""
    out: List[HDUInfo] = []
    with fits.open(path, memmap=True) as hdul:
        for i, hdu in enumerate(hdul):
            hdr = hdu.header
            naxis = _safe_int(hdr.get("NAXIS"), 0) or 0
            if naxis < 2 or "TABLE" in str(hdr.get("XTENSION", "")).upper():
                continue
            w = _safe_int(hdr.get("NAXIS1"), 0) or 0
            h = _safe_int(hdr.get("NAXIS2"), 0) or 0
            c = (_safe_int(hdr.get("NAXIS3"), 1) or 1) if naxis >= 3 else 1
            if w <= 0 or h <= 0:
                continue
            filt = str(hdr.get("FILTER", "")).strip()
            ext = str(hdr.get("EXTNAME", "")).strip()
            frames = _safe_int(hdr.get("STACKCNT"), None)
            exp = _safe_float(hdr.get("EXPTIME"), None)
            out.append(HDUInfo(
                index=i, width=w, height=h, channels=c,
                filter_name=filt, extname=ext,
                frames=frames, exposure=exp,
            ))
    return out


def read_fits(path: Path, hdu_index: int = 0) -> AstroImage:
    """Liest ein Bild-HDU als normiertes float32 (C, H, W), Top-Down."""
    with fits.open(path, memmap=False) as hdul:
        if hdu_index >= len(hdul):
            raise ValueError(f"{path.name} hat kein HDU #{hdu_index + 1}")
        hdu = hdul[hdu_index]
        if hdu.data is None and hdu_index == 0:
            for alt in hdul:
                if alt.data is not None:
                    hdu = alt
                    break
        if hdu.data is None:
            raise ValueError(f"Keine Bilddaten in {path.name}")

        hdr = hdu.header.copy()
        if hdu_index > 0 and len(hdul) > 0:
            # Primär-Header-Infos (z. B. OBJECT, RA, DEC, TELESCOP) mitnehmen
            prim = hdul[0].header
            for k in ("OBJECT", "RA", "DEC", "OBJCTRA", "OBJCTDEC", "TELESCOP",
                      "FOCALLEN", "XPIXSZ", "PIXSIZE1", "DATE-OBS", "GAIN"):
                if k not in hdr and k in prim:
                    hdr[k] = prim[k]

        raw = np.asarray(hdu.data, dtype=np.float32)
        bitpix = _safe_int(hdu.header.get("BITPIX"), -32) or -32

        if raw.ndim == 2:
            raw = raw[np.newaxis, :, :]
        elif raw.ndim == 3:
            # Manche Tools schreiben (H, W, 3) statt (3, H, W)
            if raw.shape[0] not in (1, 3) and raw.shape[2] in (1, 3):
                raw = np.transpose(raw, (2, 0, 1))
        else:
            raise ValueError(f"Nicht unterstützte Dimensionen {raw.shape} in {path.name}")

        raw = np.nan_to_num(raw, nan=0.0, posinf=1.0, neginf=0.0)
        max_v = float(np.max(raw)) if raw.size else 0.0
        if bitpix > 0 and max_v > 1.0:
            full_scale = float((1 << bitpix) - 1)
            scale = full_scale if max_v <= full_scale else max_v
            raw = raw / scale
        elif max_v > 1.0:
            raw = raw / max_v
        raw = np.clip(raw, 0.0, 1.0).astype(np.float32, copy=False)

        roworder = str(hdr.get("ROWORDER", "")).upper()
        if "TOP" not in roworder:
            raw = np.ascontiguousarray(raw[:, ::-1, :])
        else:
            raw = np.ascontiguousarray(raw)

        return AstroImage(data=raw, header=hdr)


def write_fits(img: AstroImage, path: Path, history: Optional[List[str]] = None) -> None:
    """Schreibt 32-bit Float-FITS (ROWORDER = TOP-DOWN)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    arr = img.data[0] if img.channels == 1 else img.data
    hdu = fits.PrimaryHDU(data=np.ascontiguousarray(arr, dtype=np.float32))
    skip = {"SIMPLE", "BITPIX", "NAXIS", "NAXIS1", "NAXIS2", "NAXIS3", "EXTEND",
            "BZERO", "BSCALE", "ROWORDER", "PCOUNT", "GCOUNT", "XTENSION"}
    for card in img.header.cards:
        k = card.keyword
        if not k or k in skip:
            continue
        try:
            hdu.header.append(card, end=True)
        except Exception:
            pass
    hdu.header["ROWORDER"] = ("TOP-DOWN", "order of rows in the image array")
    for h in (history or []):
        clean = (h.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue")
                  .replace("Ä", "Ae").replace("Ö", "Oe").replace("Ü", "Ue")
                  .replace("ß", "ss").replace("×", "x").replace("→", "->")
                  .replace("°", " deg"))
        clean = "".join(ch if 32 <= ord(ch) <= 126 else "?" for ch in clean)
        hdu.header.add_history(clean[:70])
    hdu.writeto(path, overwrite=True)


def read_any_image(path: Path) -> AstroImage:
    """Liest FITS oder 8/16/32-Bit TIFF (Mono, RGB, RGBA, interleaved oder planar)."""
    ext = path.suffix.lower()
    if ext in (".fits", ".fit", ".fts"):
        return read_fits(path)
    raw = tifffile.imread(path)
    if raw.ndim == 2:
        chw = raw[np.newaxis, :, :]
    elif raw.ndim == 3:
        if raw.shape[0] in (1, 3, 4) and raw.shape[2] > 4:
            # Planar (C, H, W)
            chw = raw[:3] if raw.shape[0] >= 3 else raw[:1]
        else:
            # Interleaved (H, W, C)
            hwc = raw[:, :, :3] if raw.shape[2] >= 3 else raw[:, :, :1]
            chw = np.transpose(hwc, (2, 0, 1))
    else:
        raise ValueError(f"Nicht unterstützte TIFF-Dimensionen {raw.shape} in {path.name}")

    if np.issubdtype(chw.dtype, np.integer):
        arr = chw.astype(np.float32) / float(np.iinfo(chw.dtype).max)
    else:
        arr = np.nan_to_num(chw.astype(np.float32), nan=0.0, posinf=1.0, neginf=0.0)
        mx = float(np.max(arr)) if arr.size else 1.0
        if mx > 1.0:
            arr = arr / mx
    arr = np.clip(arr, 0.0, 1.0)
    return AstroImage(data=np.ascontiguousarray(arr, dtype=np.float32), header=fits.Header())


def write_tiff16(img: AstroImage, path: Path) -> None:
    """Schreibt unkomprimiertes 16-bit TIFF."""
    path.parent.mkdir(parents=True, exist_ok=True)
    q = np.clip(np.round(img.data * 65535.0), 0, 65535).astype(np.uint16)
    if img.channels == 1:
        tifffile.imwrite(path, q[0], photometric="minisblack")
    else:
        tifffile.imwrite(path, np.transpose(q, (1, 2, 0)), photometric="rgb")


def downsample(img: AstroImage, max_side: int = 1400) -> AstroImage:
    """Schnelles Box-Average-Downsampling (ganzzahliger Faktor)."""
    f = max(1, int(math.ceil(max(img.width, img.height) / float(max_side))))
    if f == 1:
        return img
    nh = img.height // f
    nw = img.width // f
    trimmed = img.data[:, : nh * f, : nw * f]
    small = trimmed.reshape(img.channels, nh, f, nw, f).mean(axis=(2, 4), dtype=np.float32)
    return AstroImage(data=np.ascontiguousarray(small), header=img.header)


def resize_proxy(img: Optional[AstroImage], max_side: int) -> Optional[AstroImage]:
    """Hochwertiges, exaktes Area-Downsampling auf max_side (einheitlich für Ansicht & Undo)."""
    if img is None or max(img.width, img.height) <= max_side:
        return img
    if cv2 is None:
        return downsample(img, max_side)
    scale = max_side / float(max(img.width, img.height))
    nw = max(1, int(round(img.width * scale)))
    nh = max(1, int(round(img.height * scale)))
    hwc = np.ascontiguousarray(img.data.transpose(1, 2, 0), dtype=np.float32)
    resized = cv2.resize(hwc, (nw, nh), interpolation=cv2.INTER_AREA)
    if resized.ndim == 2:
        resized = resized[:, :, np.newaxis]
    return AstroImage(data=np.ascontiguousarray(resized.transpose(2, 0, 1), dtype=np.float32), header=img.header)


# ---------------------------------------------------------------------------
# Statistiken & MTF-Stretch
# ---------------------------------------------------------------------------

def channel_stats(img: AstroImage, max_samples: int = 500_000) -> List[Tuple[float, float]]:
    """(median, mad) pro Kanal."""
    n = img.height * img.width
    step = max(1, n // max_samples)
    out = []
    for c in range(img.channels):
        s = img.data[c].ravel()[::step]
        med = float(np.median(s))
        mad = float(np.median(np.abs(s - med)))
        out.append((med, mad))
    return out


def mtf(m: float, x: np.ndarray) -> np.ndarray:
    if abs(m - 0.5) < 1e-7:
        return np.clip(x, 0.0, 1.0)
    x = np.clip(x, 0.0, 1.0)
    num = (m - 1.0) * x
    den = (2.0 * m - 1.0) * x - m
    out = np.where(x <= 0.0, 0.0, np.where(x >= 1.0, 1.0, num / np.where(np.abs(den) < 1e-12, -1e-12, den)))
    return np.clip(out, 0.0, 1.0).astype(np.float32, copy=False)


def mtf_scalar(m: float, x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    if abs(m - 0.5) < 1e-7:
        return x
    return ((m - 1.0) * x) / ((2.0 * m - 1.0) * x - m)


@dataclass
class StretchParams:
    target_background: float = 0.15
    shadows_clipping: float = -2.8
    linked: bool = True
    highlights: float = 1.0


def stretch_curves(stats: List[Tuple[float, float]], p: StretchParams) -> List[Tuple[float, float, float]]:
    """Liefert (c0, m, h) pro Kanal."""
    B = float(p.target_background)
    C = float(p.shadows_clipping)
    h = max(0.05, min(1.0, float(p.highlights)))

    def one(med: float, mad: float) -> Tuple[float, float, float]:
        mad_n = 1.4826 * mad
        c0 = max(0.0, min(med - 1e-6, med + C * mad_n))
        x0 = max(1e-6, (med - c0) / max(1e-6, h - c0))
        return (c0, mtf_scalar(B, x0), h)

    if p.linked:
        med = sum(s[0] for s in stats) / max(1, len(stats))
        mad = sum(s[1] for s in stats) / max(1, len(stats))
        c = one(med, mad)
        return [c] * len(stats)
    return [one(med, mad) for med, mad in stats]


def apply_stretch(img: AstroImage, p: StretchParams,
                  stats: Optional[List[Tuple[float, float]]] = None) -> Tuple[AstroImage, List[Tuple[float, float, float]]]:
    st = stats if stats is not None else channel_stats(img)
    curves = stretch_curves(st, p)
    out = np.empty_like(img.data)
    for c in range(img.channels):
        c0, m, h = curves[c]
        v = (img.data[c] - c0) / max(1e-6, h - c0)
        out[c] = mtf(m, v)
    return AstroImage(data=out, header=img.header), curves


# ---------------------------------------------------------------------------
# Crop-Hilfsfunktionen
# ---------------------------------------------------------------------------

@dataclass
class CropRect:
    left: int = 0
    top: int = 0
    right: int = 0
    bottom: int = 0

    @property
    def is_empty(self) -> bool:
        return self.left == 0 and self.top == 0 and self.right == 0 and self.bottom == 0


def union_crop(a: CropRect, b: CropRect) -> CropRect:
    return CropRect(max(a.left, b.left), max(a.top, b.top), max(a.right, b.right), max(a.bottom, b.bottom))


def apply_crop(img: AstroImage, r: CropRect) -> AstroImage:
    if r.is_empty:
        return img
    y1 = max(r.top + 1, img.height - r.bottom)
    x1 = max(r.left + 1, img.width - r.right)
    cropped = np.ascontiguousarray(img.data[:, r.top:y1, r.left:x1])
    hdr = img.header.copy() if img.header is not None else fits.Header()
    try:
        if "CRPIX1" in hdr:
            hdr["CRPIX1"] = float(hdr["CRPIX1"]) - float(r.left)
        if "CRPIX2" in hdr:
            is_top = "TOP" in str(hdr.get("ROWORDER", "")).upper()
            hdr["CRPIX2"] = float(hdr["CRPIX2"]) - float(r.top if is_top else r.bottom)
    except Exception:
        pass
    return AstroImage(data=cropped, header=hdr)


# ---------------------------------------------------------------------------
# CIE L*a*b*
# ---------------------------------------------------------------------------

def _lab_f(t: np.ndarray) -> np.ndarray:
    return np.where(t > 0.008856, np.cbrt(np.maximum(t, 0.0)), 7.787 * t + 16.0 / 116.0)


def _lab_finv(t: np.ndarray) -> np.ndarray:
    t3 = t * t * t
    return np.where(t3 > 0.008856, t3, (t - 16.0 / 116.0) / 7.787)


def rgb_to_lab(r: np.ndarray, g: np.ndarray, b: np.ndarray, gamma: bool = True) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    r0 = np.maximum(r, 0.0)
    g0 = np.maximum(g, 0.0)
    b0 = np.maximum(b, 0.0)
    if gamma:
        r0 = np.power(r0, 2.2)
        g0 = np.power(g0, 2.2)
        b0 = np.power(b0, 2.2)
    x = (0.4124 * r0 + 0.3576 * g0 + 0.1805 * b0) / 0.95047
    y = (0.2126 * r0 + 0.7152 * g0 + 0.0722 * b0)
    z = (0.0193 * r0 + 0.1192 * g0 + 0.9505 * b0) / 1.08883
    fx, fy, fz = _lab_f(x), _lab_f(y), _lab_f(z)
    return 116.0 * fy - 16.0, 500.0 * (fx - fy), 200.0 * (fy - fz)


def lab_to_rgb(L: np.ndarray, a: np.ndarray, b: np.ndarray, gamma: bool = True, knee: float = 0.85) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    fy = (L + 16.0) / 116.0
    fx = fy + a / 500.0
    fz = fy - b / 200.0
    x = _lab_finv(fx) * 0.95047
    y = _lab_finv(fy)
    z = _lab_finv(fz) * 1.08883
    r = np.maximum(0.0, 3.2406 * x - 1.5372 * y - 0.4986 * z)
    g = np.maximum(0.0, -0.9689 * x + 1.8758 * y + 0.0415 * z)
    bl = np.maximum(0.0, 0.0557 * x - 0.2040 * y + 1.0570 * z)
    if gamma:
        inv_g = 1.0 / 2.2
        r = np.power(r, inv_g)
        g = np.power(g, inv_g)
        bl = np.power(bl, inv_g)
    k = max(0.3, min(0.999, knee))

    def roll(v: np.ndarray) -> np.ndarray:
        over = v > k
        if not np.any(over):
            return np.clip(v, 0.0, 1.0)
        x_val = (v - k) / (1.0 - k)
        return np.where(over, k + (1.0 - k) * x_val / (1.0 + x_val), np.clip(v, 0.0, 1.0))

    return roll(r).astype(np.float32), roll(g).astype(np.float32), roll(bl).astype(np.float32)


# ---------------------------------------------------------------------------
# Anzeige-Rendering (8-Bit RGB für Qt)
# ---------------------------------------------------------------------------

def render_rgb8(img: AstroImage, display: str = "None", channel: str = "RGB",
                live_stretch: Optional[StretchParams] = None) -> np.ndarray:
    """Gibt uint8 (H, W, 3) zurück."""
    shown = img
    if live_stretch is not None:
        shown, _ = apply_stretch(img, live_stretch)
    elif display != "None":
        sp = StretchParams(target_background=0.25, shadows_clipping=-2.8,
                           linked=(display == "Auto (linked)"))
        shown, _ = apply_stretch(img, sp)

    if shown.channels == 1:
        rgb = np.repeat(shown.data[0][:, :, np.newaxis], 3, axis=2)
    else:
        if channel == "R":
            rgb = np.repeat(shown.data[0][:, :, np.newaxis], 3, axis=2)
        elif channel == "G":
            rgb = np.repeat(shown.data[1][:, :, np.newaxis], 3, axis=2)
        elif channel == "B":
            rgb = np.repeat(shown.data[2][:, :, np.newaxis], 3, axis=2)
        else:
            rgb = np.transpose(shown.data[:3], (1, 2, 0))
    return np.ascontiguousarray(np.clip(rgb * 255.0, 0, 255).astype(np.uint8))