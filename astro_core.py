from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple
import math
import numpy as np
from scipy.ndimage import gaussian_filter, grey_erosion
from astropy.io import fits
import tifffile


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
            naxis = int(hdr.get("NAXIS", 0))
            if naxis < 2 or "TABLE" in str(hdr.get("XTENSION", "")).upper():
                continue
            w = int(hdr.get("NAXIS1", 0))
            h = int(hdr.get("NAXIS2", 0))
            c = int(hdr.get("NAXIS3", 1)) if naxis >= 3 else 1
            if w <= 0 or h <= 0:
                continue
            filt = str(hdr.get("FILTER", "")).strip()
            ext = str(hdr.get("EXTNAME", "")).strip()
            frames = hdr.get("STACKCNT")
            exp = hdr.get("EXPTIME")
            out.append(HDUInfo(
                index=i, width=w, height=h, channels=c,
                filter_name=filt, extname=ext,
                frames=int(frames) if frames is not None else None,
                exposure=float(exp) if exp is not None else None,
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
        bitpix = int(hdu.header.get("BITPIX", -32))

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
    """Liest FITS oder 16/8-bit TIFF (z. B. sternlose Bilder aus AstroWizard)."""
    ext = path.suffix.lower()
    if ext in (".fits", ".fit", ".fts"):
        return read_fits(path)
    arr = tifffile.imread(path)
    if arr.ndim == 2:
        arr = arr[:, :, np.newaxis]
    if arr.shape[2] > 3:
        arr = arr[:, :, :3]
    if np.issubdtype(arr.dtype, np.integer):
        arr = arr.astype(np.float32) / float(np.iinfo(arr.dtype).max)
    else:
        arr = arr.astype(np.float32)
        mx = float(np.max(arr)) if arr.size else 1.0
        if mx > 1.0:
            arr = arr / mx
    arr = np.clip(np.transpose(arr, (2, 0, 1)), 0.0, 1.0)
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
    """Schnelles Box-Average-Downsampling für flüssige Live-Vorschauen."""
    f = max(1, int(math.ceil(max(img.width, img.height) / float(max_side))))
    if f == 1:
        return img
    nh = img.height // f
    nw = img.width // f
    trimmed = img.data[:, : nh * f, : nw * f]
    small = trimmed.reshape(img.channels, nh, f, nw, f).mean(axis=(2, 4), dtype=np.float32)
    return AstroImage(data=np.ascontiguousarray(small), header=img.header)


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
# Auto-Crop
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


def detect_crop(img: AstroImage, margin: int = 8) -> CropRect:
    """Erkennt Stacking-/Dithering-Ränder über Null-Pixel, Helligkeitsabfall und Rauschanstieg."""
    lum = img.data.sum(axis=0)
    h, w = lum.shape
    step_x = max(1, w // 1200)
    step_y = max(1, h // 1200)

    # Robustes Clip-Limit für Sterne im Rauschmaß
    diffs = np.abs(np.diff(lum[::max(1, h // 400), ::max(1, w // 400)], axis=1))
    clip = float(np.percentile(diffs, 90)) if diffs.size else 1.0

    def scan_axis(arr: np.ndarray) -> Tuple[int, int]:
        # arr shape: (length, span)
        length = arr.shape[0]
        limit = length // 4
        if limit < 40:
            return 0, 0
        zeros = (arr <= 1e-5).mean(axis=1)
        means = arr.mean(axis=1)
        noise = np.minimum(clip, np.abs(np.diff(arr, axis=1))).mean(axis=1)

        def edge(from_end: bool) -> int:
            z = zeros[::-1] if from_end else zeros
            m = means[::-1] if from_end else means
            ns = noise[::-1] if from_end else noise
            r0 = min(120, limit // 2)
            r1 = min(260, limit)
            ref_m = float(np.median(m[r0:r1]))
            ref_n = float(np.median(ns[r0:r1]))
            last, streak = 0, 0
            for i in range(limit):
                good = (z[i] < 0.01) and (m[i] > 0.6 * ref_m) and (ns[i] < 1.15 * ref_n)
                if good:
                    streak += 1
                    if streak >= 8:
                        break
                else:
                    last = i + 1
                    streak = 0
            return last

        return edge(False), edge(True)

    top, bottom = scan_axis(lum[:, ::step_x])
    left, right = scan_axis(lum[::step_y, :].T)
    return CropRect(left + margin, top + margin, right + margin, bottom + margin)


def union_crop(a: CropRect, b: CropRect) -> CropRect:
    return CropRect(max(a.left, b.left), max(a.top, b.top), max(a.right, b.right), max(a.bottom, b.bottom))


def apply_crop(img: AstroImage, r: CropRect) -> AstroImage:
    if r.is_empty:
        return img
    y1 = max(r.top + 1, img.height - r.bottom)
    x1 = max(r.left + 1, img.width - r.right)
    cropped = np.ascontiguousarray(img.data[:, r.top:y1, r.left:x1])
    return AstroImage(data=cropped, header=img.header)


# ---------------------------------------------------------------------------
# CIE L*a*b* & LRGB-Kombination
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
    # Soft roll-off oberhalb von knee (verhindert hartes Clipping in hellen Kernen)
    k = max(0.3, min(0.999, knee))

    def roll(v: np.ndarray) -> np.ndarray:
        over = v > k
        if not np.any(over):
            return np.clip(v, 0.0, 1.0)
        x_val = (v - k) / (1.0 - k)
        return np.where(over, k + (1.0 - k) * x_val / (1.0 + x_val), np.clip(v, 0.0, 1.0))

    return roll(r).astype(np.float32), roll(g).astype(np.float32), roll(bl).astype(np.float32)


def lrgb_combine(r: np.ndarray, g: np.ndarray, b: np.ndarray,
                 luminance: Optional[np.ndarray],
                 chroma_nr: bool = True, chroma_sigma: float = 1.5,
                 knee: float = 0.85, header: Optional[fits.Header] = None) -> AstroImage:
    L, A, B = rgb_to_lab(r, g, b, gamma=True)
    if luminance is not None:
        yl = np.power(np.maximum(luminance, 0.0), 2.2)
        L = 116.0 * _lab_f(yl) - 16.0
    if chroma_nr and chroma_sigma > 0.3:
        A = gaussian_filter(A, sigma=chroma_sigma)
        B = gaussian_filter(B, sigma=chroma_sigma)
    ro, go, bo = lab_to_rgb(L, A, B, gamma=True, knee=knee)
    out = np.stack([ro, go, bo], axis=0).astype(np.float32)
    return AstroImage(data=out, header=header or fits.Header())


# ---------------------------------------------------------------------------
# Planck Star Color Mapping (PSCM) & VeraLux StarComposer (auf linearen Sternen!)
# ---------------------------------------------------------------------------

@dataclass
class StarComposerParams:
    color_mode: str = "Planck (PSCM)"     # "Planck (PSCM)" | "Beibehalten"
    saturation: float = 1.0
    protect_bg: float = 1.5
    unphysical: bool = False
    spread: float = 1.0
    log_d: float = 7.0
    hardness: float = 50.0
    color_grip: float = 0.5
    shadow_convergence: float = 0.0
    star_reduction: float = 0.0
    optical_healing: float = 0.0
    blend: str = "Screen"                 # "Screen" | "Linear add"


def field_white_balance(linear_stars: AstroImage) -> Tuple[float, float]:
    """Weißabgleich auf den durchschnittlichen hellen Stern (S/H und O/H)."""
    if linear_stars.channels < 3:
        return 1.0, 1.0
    S, H, O = linear_stars.data[0], linear_stars.data[1], linear_stars.data[2]
    L = (S + H + O) / 3.0
    step = max(1, L.size // 500_000)
    thr = float(np.percentile(L.ravel()[::step], 99.5))
    mask = (L > thr) & (np.maximum(S, np.maximum(H, O)) < 0.85)
    if not np.any(mask):
        return 1.0, 1.0
    sum_s = float(S[mask].sum())
    sum_h = float(H[mask].sum())
    sum_o = float(O[mask].sum())
    return (sum_h / sum_s if sum_s > 0 else 1.0), (sum_h / sum_o if sum_o > 0 else 1.0)


def _planck_ch(dbeta: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    er = dbeta / 622.0
    eg = dbeta / 530.0
    eb = dbeta / 476.0
    top = np.maximum(er, np.maximum(eg, eb))
    r = np.exp(er - top)
    g = np.exp(eg - top)
    b = np.exp(eb - top)
    _, a, bb = rgb_to_lab(r, g, b, gamma=False)
    C = np.sqrt(a * a + bb * bb)
    h = np.arctan2(bb, a)
    d = 1.0 - r * g * b
    gate = 1.0 - np.exp(-(d * d) / 1e-12)
    return C, h, gate


def apply_pscm(linear_stars: AstroImage, p: StarComposerParams) -> AstroImage:
    """Planck Star Color Mapping auf den linearen S/H/O-Sternen."""
    if p.color_mode != "Planck (PSCM)" or linear_stars.channels < 3:
        return linear_stars
    st = channel_stats(linear_stars)
    med = [s[0] for s in st]
    mad = [max(1e-6, s[1]) for s in st]
    lam = [672.4, 656.3, 500.7]  # SII, Ha, OIII
    pairs = []
    for a, b in ((0, 2), (1, 2)):
        pairs.append((a, b) if mad[a] <= mad[b] else (b, a))

    g_fac = max(0.01, p.protect_bg / 10.0)
    sat = max(0.0, p.saturation)
    spread = max(1.0, p.spread) if p.unphysical else 1.0

    px = linear_stars.data.astype(np.float64)
    w_all = np.ones(px.shape[1:], dtype=np.float64)
    num = np.zeros_like(w_all)
    den = np.zeros_like(w_all)

    for i0, i1 in pairs:
        ch0 = np.maximum(px[i0] - med[i0], 1e-12)
        ch1 = px[i1] - med[i1]
        wn = 1.0 - np.exp(-(ch0 * ch0) / (mad[i0] * mad[i0]) / (g_fac * g_fac))
        w_all = np.minimum(w_all, wn)
        R = wn * np.minimum(np.abs(ch1 / ch0), 1e3) + (1.0 - wn)
        lf = lam[i0] * lam[i1] / (lam[i0] - lam[i1])
        c1 = np.maximum(ch1 * ch1, 1e-24)
        var = np.maximum((lf * lf) / np.maximum(R * R, 1e-24) * (mad[i0] ** 2 / (ch0 * ch0) + mad[i1] ** 2 / c1), 1e-12)
        weight = 1.0 / var
        num += np.log(np.maximum(R, 1e-12)) * lf * weight
        den += weight

    dbeta = np.where(den > 0, num / np.where(den > 0, den, 1.0), 0.0)
    pl_C, pl_h, pl_gate = _planck_ch(dbeta * spread)
    L, a, bb = rgb_to_lab(linear_stars.data[0], linear_stars.data[1], linear_stars.data[2], gamma=False)
    C = np.sqrt(a * a + bb * bb) * pl_gate * sat * w_all
    if spread > 1.0:
        base_C, _, _ = _planck_ch(dbeta)
        C = np.where(base_C > 1e-9, C * (pl_C / np.where(base_C > 1e-9, base_C, 1.0)), C)

    ro, go, bo = lab_to_rgb(L, (C * np.cos(pl_h)).astype(np.float32), (C * np.sin(pl_h)).astype(np.float32), gamma=False, knee=0.98)
    return AstroImage(data=np.stack([ro, go, bo], axis=0), header=linear_stars.header)


def star_composer_stretch(linear_stars: AstroImage, p: StarComposerParams) -> AstroImage:
    """VeraLux StarComposer: Rationaler Stern-Stretch mit Color Grip, Healing & Reduction."""
    if linear_stars.channels < 3:
        return linear_stars
    # Leichte Glättung gegen Einzelpixel-Spikes (sigma = 0.5)
    img = np.stack([gaussian_filter(linear_stars.data[c], sigma=0.5) for c in range(3)], axis=0)
    wr, wg, wb = 0.2126, 0.7152, 0.0722
    Y = wr * img[0] + wg * img[1] + wb * img[2]
    step = max(1, Y.size // 500_000)
    ys = Y.ravel()[::step]
    pos = ys[ys > 0.0]
    anchor = float(np.percentile(pos, 5)) if pos.size >= 0.05 * ys.size else 0.0

    sF = max(0.0, min(12.0, (p.log_d - 1.0) / 2.0))
    k = float(3.0 ** sF)
    u = max(-1.5, min(1.5, (max(0.1, p.hardness) - 50.0) / 50.0))
    T = max(1.0 + 0.6 * u * u * u, 1e-3)
    grip = max(0.0, min(1.0, p.color_grip))
    conv = max(0.0, min(3.0, p.shadow_convergence))

    def tone(x: np.ndarray) -> np.ndarray:
        t = x / np.maximum(x + T * (1.0 - x), 1e-9)
        return np.clip(k * t / ((k - 1.0) * t + 1.0), 0.0, 1.0)

    a0 = np.maximum(img[0] - anchor, 0.0)
    a1 = np.maximum(img[1] - anchor, 0.0)
    a2 = np.maximum(img[2] - anchor, 0.0)
    s0, s1, s2 = tone(a0), tone(a1), tone(a2)

    if grip > 0.001:
        L = wr * a0 + wg * a1 + wb * a2
        Ls = tone(L)
        q = Ls / (L + 1e-9)
        v0, v1, v2 = np.clip(q * a0, 0.0, 1.0), np.clip(q * a1, 0.0, 1.0), np.clip(q * a2, 0.0, 1.0)
        if conv > 0.01:
            G = grip * np.power(np.maximum(0.0, wr * s0 + wg * s1 + wb * s2), conv)
        else:
            G = grip
        f0 = v0 * G + s0 * (1.0 - G)
        f1 = v1 * G + s1 * (1.0 - G)
        f2 = v2 * G + s2 * (1.0 - G)
    else:
        f0, f1, f2 = s0, s1, s2

    out = np.clip(np.stack([f0, f1, f2], axis=0), 0.0, 1.0).astype(np.float32)

    # Optical Healing (Chrominanz-Glättung gegen Farbsäume)
    if p.optical_healing > 0.01:
        sigma = max(0.4, 0.25 * min(20.0, p.optical_healing))
        Yl = wr * out[0] + wg * out[1] + wb * out[2]
        for c in range(3):
            out[c] = np.clip(Yl + gaussian_filter(out[c] - Yl, sigma=sigma), 0.0, 1.0)

    # Star Reduction (morphologische Erosion)
    if p.star_reduction > 0.001:
        R = max(0.0, min(1.0, p.star_reduction))
        if R < 0.5:
            fp = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], dtype=bool)
        else:
            fp = np.ones((5, 5), dtype=bool)
            fp[0, [0, 1, 3, 4]] = False
            fp[4, [0, 1, 3, 4]] = False
        for c in range(3):
            eroded = grey_erosion(out[c], footprint=fp)
            out[c] = out[c] * (1.0 - R) + eroded * R

    return AstroImage(data=out, header=linear_stars.header)


def render_star_composition(starless: AstroImage, linear_stars: AstroImage,
                            balance: Tuple[float, float], p: StarComposerParams) -> Tuple[AstroImage, AstroImage]:
    """Weißabgleich → PSCM → StarComposer-Stretch → Blend auf sternloses Bild."""
    bal = linear_stars.data.copy()
    if bal.shape[0] >= 3:
        bal[0] *= balance[0]
        bal[2] *= balance[1]
    calibrated = AstroImage(data=np.clip(bal, 0.0, 10.0), header=linear_stars.header)
    colored = apply_pscm(calibrated, p)
    layer = star_composer_stretch(colored, p)

    if starless.width != layer.width or starless.height != layer.height:
        return starless, layer

    if p.blend == "Screen":
        final = 1.0 - (1.0 - starless.data) * (1.0 - layer.data)
    else:
        final = starless.data + layer.data
    final = np.clip(final, 0.0, 1.0).astype(np.float32)
    return AstroImage(data=final, header=starless.header), layer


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