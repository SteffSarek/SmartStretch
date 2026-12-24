# SmartStretch — Survey Reference Gradient Correction (SRGC-Light Engine)
# Derived from SetiAstro Suite Pro SRGC (Copyright SetiAstro / Franklin Marek, GPL-3.0)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import hashlib
import io
import math
import os
from pathlib import Path
import socket
import ssl
from typing import Callable, Dict, List, Optional, Tuple
import urllib.request
import warnings

import cv2
import numpy as np
from astropy.coordinates import Galactic, ICRS
from astropy.io import fits
from astropy.wcs import WCS
from astropy.wcs.utils import proj_plane_pixel_scales
from scipy.interpolate import RBFInterpolator
from scipy.ndimage import binary_dilation, binary_fill_holes

from core.astro_core import AstroImage


@dataclass
class SRGCParams:
    survey: str = "NSNS HOO (Ha / OIII / OIII) — Dualband Nord"
    work_long_side: int = 1024
    degree: int = 1
    use_rbf: bool = True
    num_samples: int = 220
    exclude_pct: float = 50.0
    protect_k: float = 3.0
    strength: float = 100.0   # 0 .. 150 %


def _nsns(layer: str) -> dict:
    return {
        "hips": f"simg.de/P/NSNS/DR0_2/{layer}",
        "mirrors": [
            f"http://www.simg.de/nebulae3/dr0_2/{layer}",
            f"https://alaskybis.cds.unistra.fr/simg.de/simg.de_P_NSNS_DR0_2_{layer}",
            f"https://alasky.cds.unistra.fr/simg.de/simg.de_P_NSNS_DR0_2_{layer}",
        ],
    }


def _dss2_red() -> dict:
    return {
        "hips": "CDS/P/DSS2/red",
        "mirrors": [
            "https://irsa.ipac.caltech.edu/data/hips/CDS/DSS2/red",
            "https://casda.csiro.au/hips/DSS2/red",
            "https://alaskybis.cds.unistra.fr/DSS/DSS2Merged",
        ],
    }


def _dss2_color(band: int) -> dict:
    return {
        "hips": "CDS/P/DSS2/color",
        "channel": band,
        "mirrors": [
            "https://irsa.ipac.caltech.edu/data/hips/CDS/DSS2/color",
            "https://casda.csiro.au/hips/DSS2/color",
            "https://skies.esac.esa.int/DSSColor",
            "https://data.stellarium.org/surveys/dss",
            "https://stpubdata.s3.us-east-1.amazonaws.com/mast/skybackgrounds/DSSColor",
        ],
    }


_SHASSA_HA = {
    "hips": "ov-gso/P/SHASSA",
    "mirrors": ["https://cade.irap.omp.eu/documents/Ancillary/4Aladin/SHASSA"],
}

_FINKBEINER_HA = {
    "hips": "CDS/P/Finkbeiner",
    "mirrors": ["https://skies.esac.esa.int/FinkbeinerHa"],
}


SRGC_SURVEYS: Dict[str, dict] = {
    "NSNS HOO (Ha / OIII / OIII) — Dualband Nord": {
        "channels": [_nsns("halpha"), _nsns("oiii"), _nsns("oiii")],
        "dec_min": -16.0, "dec_max": 90.0,
    },
    "NSNS SHO (SII / Ha / OIII) — Schmalband Nord": {
        "channels": [_nsns("sii"), _nsns("halpha"), _nsns("oiii")],
        "dec_min": -16.0, "dec_max": 90.0,
    },
    "DSS2 Red + NSNS Continuum (Nord) — RGB": {
        "channels": [_dss2_red(), _nsns("vc"), _nsns("vc")],
        "dec_min": -16.0, "dec_max": 90.0,
    },
    "DSS2 Colour 8-Bit (Ganzhimmel) — RGB": {
        "channels": [_dss2_color(0), _dss2_color(1), _dss2_color(2)],
        "dec_min": -90.0, "dec_max": 90.0,
    },
    "NSNS Visual Continuum (Nord) — Mono": {
        "channels": [_nsns("vc")],
        "dec_min": -16.0, "dec_max": 90.0,
    },
    "NSNS H-alpha (Nord) — Mono": {
        "channels": [_nsns("halpha")],
        "dec_min": -16.0, "dec_max": 90.0,
    },
    "DSS2 Red (Ganzhimmel) — Mono": {
        "channels": [_dss2_red()],
        "dec_min": -90.0, "dec_max": 90.0,
    },
    "SHASSA H-alpha (Süden, Dec < +15°) — Mono": {
        "channels": [_SHASSA_HA],
        "dec_min": -90.0, "dec_max": 15.0,
    },
    "Finkbeiner H-alpha (Ganzhimmel) — Mono": {
        "channels": [_FINKBEINER_HA],
        "dec_min": -90.0, "dec_max": 90.0,
    },
}

_PROPS_CACHE: Dict[str, dict] = {}
_SSL_INSECURE_HOSTS: set[str] = set()


# =============================================================================
# WCS-Prüfung & Skalierung
# =============================================================================

def _clean_wcs(header) -> Optional[WCS]:
    if header is None:
        return None
    try:
        hdr = header.copy()
        if "RADECSYS" in hdr and "RADESYS" not in hdr:
            hdr["RADESYS"] = str(hdr["RADECSYS"]).strip()
            del hdr["RADECSYS"]
        if "EPOCH" in hdr and "EQUINOX" not in hdr:
            hdr["EQUINOX"] = hdr["EPOCH"]
            del hdr["EPOCH"]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            w = WCS(hdr, naxis=2, relax=True).celestial
        if not w.has_celestial:
            return None
        w.sip = None
        w.wcs.ctype = [str(c).replace("-SIP", "") for c in w.wcs.ctype]
        return w
    except Exception:
        return None


def inspect_wcs(img: Optional[AstroImage]) -> Tuple[bool, str]:
    """Prüft, ob das Bild ein gültiges Himmels-WCS besitzt und liefert (ok, Beschreibung)."""
    if img is None:
        return False, ""
    w = _clean_wcs(img.header)
    if w is None:
        return False, ""
    try:
        c = w.pixel_to_world(img.width / 2.0, img.height / 2.0).icrs
        sc = float(np.mean(np.abs(proj_plane_pixel_scales(w)))) * 3600.0
        fov_w = sc * img.width / 3600.0
        fov_h = sc * img.height / 3600.0
        return True, f"RA {c.ra.deg:.3f}° · Dec {c.dec.deg:+.2f}° · {fov_w:.2f}°×{fov_h:.2f}°"
    except Exception:
        return True, "WCS OK"


def _rescale_wcs(wcs: WCS, src_hw: Tuple[int, int], dst_hw: Tuple[int, int]) -> WCS:
    H, W = src_hw
    h, w = dst_hw
    fx, fy = W / float(max(1, w)), H / float(max(1, h))
    w2 = wcs.deepcopy()
    w2.sip = None
    w2.wcs.ctype = [str(c).replace("-SIP", "") for c in w2.wcs.ctype]
    if wcs.wcs.has_cd():
        cd = np.array(wcs.wcs.cd, dtype=float).copy()
        cd[:, 0] *= fx
        cd[:, 1] *= fy
        w2.wcs.cd = cd
    else:
        cdelt = np.array(wcs.wcs.cdelt, dtype=float).copy()
        cdelt[0] *= fx
        cdelt[1] *= fy
        w2.wcs.cdelt = cdelt
    crpix = np.array(wcs.wcs.crpix, dtype=float).copy()
    crpix[0] = (crpix[0] - 0.5) / fx + 0.5
    crpix[1] = (crpix[1] - 0.5) / fy + 0.5
    w2.wcs.crpix = crpix
    return w2


# =============================================================================
# Netzwerk, Disk-Cache & Direkte HiPS-Tile-Reprojektion
# =============================================================================

def _cache_dir() -> Path:
    local = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local")))
    d = local / "SmartStretch" / "srgc_cache"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _host_of(url: str) -> str:
    return url.split("//", 1)[-1].split("/", 1)[0].split(":", 1)[0]


def _host_alive(url: str, timeout: float = 2.5) -> bool:
    host = _host_of(url)
    port = 80 if url.lower().startswith("http://") else 443
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _ssl_ctx(insecure: bool = False):
    if insecure:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        return ctx
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


def _http_get(url: str, timeout: float = 25.0) -> bytes:
    host = _host_of(url).lower()
    req = urllib.request.Request(url, headers={"User-Agent": "SmartStretch-SRGC/0.8"})
    insecure = host in _SSL_INSECURE_HOSTS
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=_ssl_ctx(insecure)) as r:
            return r.read()
    except Exception as e:
        if not insecure and ("CERTIFICATE_VERIFY" in str(e) or isinstance(getattr(e, "reason", None), ssl.SSLError)):
            _SSL_INSECURE_HOSTS.add(host)
            with urllib.request.urlopen(req, timeout=timeout, context=_ssl_ctx(True)) as r:
                return r.read()
        raise


def _parse_props(raw: bytes) -> dict:
    out = {}
    for ln in raw.decode("utf-8", "replace").splitlines():
        if "=" in ln and not ln.strip().startswith("#"):
            k, v = ln.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def _get_props(base_url: str) -> dict:
    base = base_url.rstrip("/")
    if base in _PROPS_CACHE:
        return _PROPS_CACHE[base]
    tag = hashlib.sha1(base.lower().encode("utf-8")).hexdigest()[:12]
    p_file = _cache_dir() / "_props" / f"{tag}.properties"
    if p_file.is_file():
        props = _parse_props(p_file.read_bytes())
        if props.get("hips_tile_format"):
            _PROPS_CACHE[base] = props
            return props
    raw = _http_get(base + "/properties", timeout=10.0)
    props = _parse_props(raw)
    p_file.parent.mkdir(parents=True, exist_ok=True)
    p_file.write_bytes(raw)
    _PROPS_CACHE[base] = props
    return props


def _decode_tile(raw: bytes, ext: str) -> np.ndarray:
    if ext == "fits":
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with fits.open(io.BytesIO(raw), ignore_missing_end=True) as hdul:
                hdu = next((h for h in hdul if h.data is not None), None)
                if hdu is None:
                    raise ValueError("No image HDU in tile")
                data = np.asarray(hdu.data)
                blank = hdu.header.get("BLANK", None)
        arr = data.astype(np.float32)
        if blank is not None:
            arr[data == int(blank)] = np.nan
        return arr

    buf = np.frombuffer(raw, dtype=np.uint8)
    img = cv2.imdecode(buf, cv2.IMREAD_UNCHANGED)
    if img is None:
        raise ValueError(f"Could not decode {ext} tile")
    alpha = None
    if img.ndim == 3 and img.shape[2] == 4:
        alpha = img[..., 3]
        img = img[..., :3]
    if img.ndim == 3 and img.shape[2] == 3:
        img = img[..., ::-1]  # BGR -> RGB
    out = img.astype(np.float32)
    if alpha is not None:
        out[alpha == 0] = np.nan
    elif out.ndim == 3 and out.shape[2] == 3:
        out[np.all(out == 0.0, axis=2)] = np.nan
    return out


def _deinterleave(j: np.ndarray, m: int) -> Tuple[np.ndarray, np.ndarray]:
    j = np.asarray(j, dtype=np.int64)
    a = np.zeros_like(j)
    b = np.zeros_like(j)
    for bit in range(m):
        a |= ((j >> (2 * bit)) & 1) << bit
        b |= ((j >> (2 * bit + 1)) & 1) << bit
    return a, b


def _fetch_hips_tree(qw: WCS, hw: Tuple[int, int], hips_id: str, mirrors: List[str],
                     log: Callable[[str], None], is_cancelled: Callable[[], bool]) -> np.ndarray:
    try:
        from astropy_healpix import HEALPix
    except ImportError as exc:
        raise RuntimeError(
            "astropy-healpix fehlt für SRGC.\nBitte installieren mit: pip install astropy-healpix"
        ) from exc

    h, w = hw
    safe_id = "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in hips_id)
    last_err = "kein Mirror erreichbar"

    for base in mirrors:
        if is_cancelled():
            raise InterruptedError("Abgebrochen.")
        base = base.rstrip("/")
        host = _host_of(base)
        # Erst prüfen ob Properties schon im lokalen Cache liegen (dann auch offline möglich!)
        tag = hashlib.sha1(base.lower().encode("utf-8")).hexdigest()[:12]
        cached_props = (_cache_dir() / "_props" / f"{tag}.properties").is_file()
        if not cached_props and not _host_alive(base):
            log(f"SRGC: {host} nicht erreichbar – überspringe…")
            continue
        try:
            props = _get_props(base)
            max_order = int(props.get("hips_order", 5))
            tile_w = int(props.get("hips_tile_width", 512))
            fmts = str(props.get("hips_tile_format", "fits")).lower().split()
            ext = next((f for f in ("fits", "png", "jpeg", "jpg", "webp") if f in fmts), None)
            if ext is None:
                continue
            if ext == "jpeg":
                ext = "jpg"
            is_img = (ext != "fits")
            m = int(round(math.log2(tile_w)))
            frame = Galactic() if str(props.get("hips_frame", "equatorial")).lower().startswith("gal") else ICRS()

            scale_as = float(np.mean(np.abs(proj_plane_pixel_scales(qw)))) * 3600.0
            d_want = int(round(math.log2(58.6323 * 3600.0 / max(scale_as, 1e-6))))
            order = int(np.clip(d_want - m, 0, max_order))
            deep = order + m

            hp = HEALPix(nside=1 << deep, order="nested", frame=frame)
            yy, xx = np.mgrid[0:h, 0:w]
            sky = qw.pixel_to_world(xx.ravel(), yy.ravel()).transform_to(frame)
            idx = np.asarray(hp.skycoord_to_healpix(sky), dtype=np.int64)
            npix_tile = idx >> (2 * m)
            a, b = _deinterleave(idx & ((1 << (2 * m)) - 1), m)
            row = a if is_img else (tile_w - 1) - a
            col = b
            uniq = np.unique(npix_tile).tolist()
            t_dir = _cache_dir() / safe_id / ext / f"Norder{order}"
            t_dir.mkdir(parents=True, exist_ok=True)
            log(f"SRGC: lade {len(uniq)} Tiles ({ext}, order {order}) von {host}…")

            def _load_one(n: int) -> Optional[np.ndarray]:
                if is_cancelled():
                    return None
                f_tile = t_dir / f"Npix{n}.{ext}"
                if f_tile.is_file():
                    try:
                        return _decode_tile(f_tile.read_bytes(), ext)
                    except Exception:
                        f_tile.unlink(missing_ok=True)
                url = f"{base}/Norder{order}/Dir{(n // 10000) * 10000}/Npix{n}.{ext}"
                try:
                    raw = _http_get(url, timeout=25.0)
                    arr = _decode_tile(raw, ext)
                    f_tile.write_bytes(raw)
                    return arr
                except Exception:
                    return None

            with ThreadPoolExecutor(max_workers=8) as ex:
                tiles = dict(zip(uniq, ex.map(_load_one, uniq)))
            if is_cancelled():
                raise InterruptedError("Abgebrochen.")

            nb = max((t.shape[2] for t in tiles.values() if t is not None and t.ndim == 3), default=1)
            out = np.full((h * w, nb) if nb > 1 else (h * w,), np.nan, dtype=np.float32)
            got = 0
            for n in uniq:
                t = tiles.get(n)
                if t is None:
                    continue
                got += 1
                sel = npix_tile == n
                vals = t[row[sel], col[sel]]
                if nb > 1:
                    out[sel, :] = np.repeat(vals[:, None], nb, axis=1) if vals.ndim == 1 else vals[:, :nb]
                else:
                    out[sel] = vals
            if got == 0:
                last_err = f"{host}: 0/{len(uniq)} Tiles erhalten"
                continue
            return out.reshape((h, w, nb) if nb > 1 else (h, w))
        except InterruptedError:
            raise
        except Exception as e:
            last_err = f"{host}: {e}"
            continue

    raise RuntimeError(f"Konnte Referenz '{hips_id}' nicht laden ({last_err}).")


# =============================================================================
# Hintergrund-Modellierung (gemeinsame Sample-Punkte + Joint-Fit)
# =============================================================================

def _poly_design(xn: np.ndarray, yn: np.ndarray, degree: int) -> np.ndarray:
    cols = [np.ones_like(xn)]
    for d in range(1, max(1, int(degree)) + 1):
        for i in range(d + 1):
            cols.append((xn ** (d - i)) * (yn ** i))
    return np.stack(cols, axis=1)


def _build_sampling_mask(ref_luma: np.ndarray, valid: np.ndarray, exclude_pct: float, protect_k: float) -> np.ndarray:
    fill = float(np.nanmedian(ref_luma[valid]))
    rs = np.where(np.isfinite(ref_luma), ref_luma, fill).astype(np.float32)
    rs = cv2.GaussianBlur(rs, (0, 0), 8.0, borderType=cv2.BORDER_REPLICATE)

    frac = float(np.clip(exclude_pct / 100.0, 0.0, 0.90))
    k = float(max(0.5, protect_k))
    allowed = valid.copy()
    for _ in range(10):
        sub = rs[valid]
        thr = float(np.percentile(sub, 100.0 * (1.0 - frac)))
        struct = rs >= thr
        med = float(np.median(sub))
        mad = max(1e-6, 1.4826 * float(np.median(np.abs(sub - med))))
        struct |= (rs > med + k * mad)
        struct = binary_dilation(struct, iterations=4)
        struct = binary_fill_holes(struct)
        allowed = valid & (~struct)
        if float(allowed.mean()) >= 0.12:
            break
        frac = max(0.05, frac - 0.10)
        k += 1.0
    return allowed


def _place_shared_points(tgt_luma: np.ndarray, allowed: np.ndarray, num_samples: int, patch: int = 15) -> np.ndarray:
    h, w = tgt_luma.shape
    hp = np.clip(tgt_luma - cv2.GaussianBlur(tgt_luma, (0, 0), float(patch)), 0.0, None)
    grid_n = max(6, int(round(math.sqrt(max(24, num_samples)))))
    ys = np.linspace(patch, h - patch - 1, grid_n).astype(int)
    xs = np.linspace(patch, w - patch - 1, grid_n).astype(int)
    pts = []
    rad = max(3, patch // 2)
    for y in ys:
        for x in xs:
            if not allowed[y, x]:
                continue
            win = hp[max(0, y - rad):min(h, y + rad + 1), max(0, x - rad):min(w, x + rad + 1)]
            aw = allowed[max(0, y - rad):min(h, y + rad + 1), max(0, x - rad):min(w, x + rad + 1)]
            if not aw.any():
                continue
            cand = np.where(aw, win, np.inf)
            dy, dx = np.unravel_index(int(np.argmin(cand)), cand.shape)
            pts.append((max(0, x - rad) + int(dx), max(0, y - rad) + int(dy)))
    if len(pts) < 12:
        ys_ok, xs_ok = np.nonzero(allowed)
        if ys_ok.size < 12:
            raise RuntimeError("Zu wenig gültige Hintergrund-Pixel im Bildfeld für SRGC.")
        idx = np.linspace(0, ys_ok.size - 1, min(num_samples, ys_ok.size)).astype(int)
        pts = list(zip(xs_ok[idx].tolist(), ys_ok[idx].tolist()))
    return np.asarray(pts, dtype=np.int32)


def _fit_bg_surface(plane: np.ndarray, pts: np.ndarray, degree: int, use_rbf: bool, patch: int = 15) -> np.ndarray:
    h, w = plane.shape
    hp = patch // 2
    zs = np.array([
        float(np.median(plane[max(0, y - hp):min(h, y + hp + 1), max(0, x - hp):min(w, x + hp + 1)]))
        for x, y in pts
    ], dtype=np.float64)
    xn = (pts[:, 0] + 0.5) / float(w) - 0.5
    yn = (pts[:, 1] + 0.5) / float(h) - 0.5
    A = _poly_design(xn, yn, degree)
    coef, *_ = np.linalg.lstsq(A, zs, rcond=None)

    gy, gx = np.mgrid[0:h, 0:w]
    gxn = (gx + 0.5) / float(w) - 0.5
    gyn = (gy + 0.5) / float(h) - 0.5
    Ag = _poly_design(gxn.ravel(), gyn.ravel(), degree)
    bg = (Ag @ coef).reshape(h, w)

    if use_rbf and len(pts) >= 16:
        res = zs - (A @ coef)
        coords = np.column_stack([xn, yn])
        rbf = RBFInterpolator(coords, res, kernel="thin_plate_spline", smoothing=0.5)
        # Auf halber Arbeitsauflösung auswerten und glatt hochskalieren (schnell & artefaktfrei)
        sh, sw = max(32, h // 2), max(32, w // 2)
        sy, sx = np.mgrid[0:sh, 0:sw]
        q = np.column_stack([(sx.ravel() + 0.5) / sw - 0.5, (sy.ravel() + 0.5) / sh - 0.5])
        rbf_small = rbf(q).reshape(sh, sw).astype(np.float32)
        bg = bg + cv2.resize(rbf_small, (w, h), interpolation=cv2.INTER_CUBIC)
    return bg.astype(np.float32)


def _robust_joint_fit(bg_r: np.ndarray, bg_t: np.ndarray, valid: np.ndarray, degree: int) -> Tuple[float, float]:
    """Löst bg_t ≈ P_d(x,y) + b * bg_r robust (sigma-clipped, b >= 0)."""
    h, w = bg_r.shape
    step = max(1, int(math.ceil(math.sqrt(bg_r.size / 120_000.0))))
    r = bg_r[::step, ::step].ravel().astype(np.float64)
    t = bg_t[::step, ::step].ravel().astype(np.float64)
    v = valid[::step, ::step].ravel() & np.isfinite(r) & np.isfinite(t)
    if int(v.sum()) < 40 or float(np.std(r[v])) < 1e-10:
        return float(np.median(t[v])) if v.any() else 0.0, 0.0

    ys, xs = np.mgrid[0:h:step, 0:w:step]
    xn = (xs.ravel() + 0.5) / float(w) - 0.5
    yn = (ys.ravel() + 0.5) / float(h) - 0.5
    P = _poly_design(xn, yn, max(1, min(4, degree)))
    r_mu, r_sd = float(np.mean(r[v])), float(np.std(r[v])) or 1.0
    rz = (r - r_mu) / r_sd

    keep = v.copy()
    coef = None
    for _ in range(5):
        A = np.column_stack([P[keep], rz[keep]])
        coef, *_ = np.linalg.lstsq(A, t[keep], rcond=None)
        resid = t - (P @ coef[:-1] + coef[-1] * rz)
        rs = resid[keep]
        med = float(np.median(rs))
        mad = max(1e-12, 1.4826 * float(np.median(np.abs(rs - med))))
        nk = v & (np.abs(resid - med) < 2.5 * mad)
        if int(nk.sum()) < 40 or int(nk.sum()) == int(keep.sum()):
            break
        keep = nk

    b = float(coef[-1]) / r_sd
    a = float(coef[0]) - b * r_mu
    if b < 0.0:
        c0, *_ = np.linalg.lstsq(P[keep], t[keep], rcond=None)
        return float(c0[0]), 0.0
    return a, b


def run_srgc(
    img: AstroImage, p: SRGCParams,
    log: Callable[[str], None] = lambda _: None,
    progress: Callable[[float], None] = lambda _: None,
    is_cancelled: Callable[[], bool] = lambda: False,
) -> Tuple[AstroImage, AstroImage, str]:
    """Führt Survey Reference Gradient Correction auf AstroImage (C, H, W) aus.
    Rückgabe: (korrigiert, gradientenmodell, Zusammenfassung).
    """
    wcs = _clean_wcs(img.header)
    if wcs is None:
        raise RuntimeError(
            "Kein gültiges Himmels-WCS im FITS-Header gefunden.\n"
            "SRGC benötigt ein plate-solvetes FITS-Bild (z. B. direkt aus DWARFLAB/Siril/ASTAP)."
        )

    H, W = img.height, img.width
    scale = min(1.0, float(p.work_long_side) / float(max(H, W)))
    h, w = max(64, int(round(H * scale))), max(64, int(round(W * scale)))
    work_wcs = _rescale_wcs(wcs, (H, W), (h, w))

    spec = SRGC_SURVEYS.get(p.survey) or next(iter(SRGC_SURVEYS.values()))
    ch_specs = spec["channels"]
    log(f"SRGC: {p.survey} ({w}×{h} px Arbeitsgitter)…")
    progress(0.05)

    # Referenz-Ebenen abrufen (gleiche HiPS-IDs deduplizieren)
    fetched: Dict[str, np.ndarray] = {}
    ref_planes: List[np.ndarray] = []
    for idx, ch in enumerate(ch_specs):
        hid = ch["hips"]
        if hid not in fetched:
            fetched[hid] = _fetch_hips_tree(work_wcs, (h, w), hid, ch["mirrors"], log, is_cancelled)
        arr = fetched[hid]
        if arr.ndim == 3:
            band = int(ch.get("channel", 0))
            ref_planes.append(arr[..., min(band, arr.shape[2] - 1)].astype(np.float32))
        else:
            ref_planes.append(arr.astype(np.float32))
        progress(0.10 + 0.45 * ((idx + 1) / max(1, len(ch_specs))))

    valid_ref = np.ones((h, w), dtype=bool)
    for rp in ref_planes:
        valid_ref &= np.isfinite(rp)
    cov = float(valid_ref.mean())
    if cov < 0.25:
        raise RuntimeError(
            f"Referenz-Survey deckt nur {cov * 100:.1f}% dieses Himmelsfeldes ab (mind. 25% nötig).\n"
            "Tipp: Für den Südhimmel bitte 'DSS2 Colour (Ganzhimmel)' oder 'SHASSA H-alpha' wählen."
        )

    # Zielbild auf Arbeitsgitter verkleinern & No-Data-Ränder (0.0) schützen
    hwc = np.ascontiguousarray(img.data.transpose(1, 2, 0), dtype=np.float32)
    tgt_small = cv2.resize(hwc, (w, h), interpolation=cv2.INTER_AREA)
    if tgt_small.ndim == 2:
        tgt_small = tgt_small[:, :, np.newaxis]
    has_data = np.all(tgt_small > 1e-7, axis=2)
    valid = valid_ref & has_data
    if int(valid.sum()) < 64:
        valid = valid_ref

    ref_filled = [
        np.where(np.isfinite(rp), rp, float(np.nanmedian(rp[valid_ref]))).astype(np.float32)
        for rp in ref_planes
    ]
    ref_luma = np.mean(ref_filled, axis=0).astype(np.float32)
    tgt_luma = np.mean(tgt_small, axis=2).astype(np.float32)

    log("SRGC: erstelle Survey-Strukturmaske & gemeinsame Sample-Punkte…")
    allowed = _build_sampling_mask(ref_luma, valid, p.exclude_pct, p.protect_k)
    pts = _place_shared_points(tgt_luma, allowed, p.num_samples)
    log(f"SRGC: {len(pts)} gemeinsame Sample-Punkte ({allowed.mean() * 100:.0f}% Himmel)…")
    progress(0.65)

    # Hintergrundmodell für Zielbild & Referenz auf denselben Punkten fitten
    n_c = img.channels
    grad_small = np.empty((n_c, h, w), dtype=np.float32)
    shares = []
    for c in range(n_c):
        if is_cancelled():
            raise InterruptedError("Abgebrochen.")
        bt = _fit_bg_surface(tgt_small[..., c], pts, p.degree, p.use_rbf)
        rp = ref_filled[min(c, len(ref_filled) - 1)]
        br = _fit_bg_surface(rp, pts, p.degree, p.use_rbf)
        a, b = _robust_joint_fit(br, bt, valid, p.degree)
        g = (bt - (a + b * br)).astype(np.float32)
        g -= float(np.median(g[valid]))
        grad_small[c] = g

        span_r = float(np.percentile(br[valid], 99.5) - np.percentile(br[valid], 0.5))
        span_g = float(np.percentile(g[valid], 99.5) - np.percentile(g[valid], 0.5))
        e_amp = abs(b) * span_r
        shares.append(e_amp / max(1e-9, e_amp + span_g))
        progress(0.65 + 0.25 * ((c + 1) / n_c))

    # Auf Originalauflösung hochskalieren und additiv abziehen (Median-erhaltend)
    strength = float(np.clip(p.strength / 100.0, 0.0, 1.5))
    out = np.empty_like(img.data, dtype=np.float32)
    bg_viz = np.empty_like(img.data, dtype=np.float32)
    nodata_full = np.all(img.data == 0.0, axis=0)
    keep_full = ~nodata_full

    for c in range(n_c):
        g_full = cv2.resize(grad_small[c], (W, H), interpolation=cv2.INTER_CUBIC)
        ch = img.data[c].astype(np.float32, copy=False)
        med0 = float(np.median(ch[keep_full])) if keep_full.any() else float(np.median(ch))
        corr = ch - strength * g_full
        med1 = float(np.median(corr[keep_full])) if keep_full.any() else float(np.median(corr))
        corr = corr + (med0 - med1)
        if nodata_full.any():
            corr[nodata_full] = 0.0
        out[c] = np.clip(corr, 0.0, 1.0)
        bg_viz[c] = np.clip(g_full + med0, 0.0, 1.0)

    progress(1.0)
    ref_share_pct = 100.0 * (max(shares) if shares else 0.0)
    summary = f"Deckung {cov * 100:.0f}% · Survey-Struktur {ref_share_pct:.0f}% / Dein Gradient {100.0 - ref_share_pct:.0f}%"
    log(f"SRGC fertig: {summary}")
    return (
        AstroImage(data=np.ascontiguousarray(out, dtype=np.float32), header=img.header),
        AstroImage(data=np.ascontiguousarray(bg_viz, dtype=np.float32), header=img.header),
        summary,
    )