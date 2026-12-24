from __future__ import annotations
import json
import os
import shlex
import shutil
import subprocess
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple


_PARAM_CACHE: Dict[Tuple[str, str], List[dict]] = {}


def default_windows_paths() -> Tuple[str, str]:
    local = Path(os.environ.get("LOCALAPPDATA", ""))
    prog = Path(os.environ.get("PROGRAMFILES", r"C:\Program Files"))
    user = Path.home()

    grax_candidates = [
        shutil.which("GraXpert"),
        local / "Programs" / "GraXpert" / "GraXpert.exe",
        prog / "GraXpert" / "GraXpert.exe",
        user / "GraXpert" / "GraXpert.exe",
    ]
    rc_candidates = [
        shutil.which("rc-astro"),
        local / "RC-Astro" / "CLI" / "rc-astro.exe",
        prog / "RC-Astro" / "CLI" / "rc-astro.exe",
    ]
    grax = next((str(p) for p in grax_candidates if p and Path(p).is_file()), r"C:\Program Files\GraXpert\GraXpert.exe")
    rc = next((str(p) for p in rc_candidates if p and Path(p).is_file()), r"C:\Program Files\RC-Astro\CLI\rc-astro.exe")
    return grax, rc


def _run_cli(exe: str, args: List[str], cwd: Optional[Path],
             on_line: Callable[[str], None],
             is_cancelled: Callable[[], bool]) -> Tuple[int, str]:
    if not exe or not Path(exe).is_file():
        raise FileNotFoundError(f"Programm nicht gefunden: {exe}\nBitte Pfad unter Einstellungen (⚙) prüfen.")

    kwargs = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}
    proc = subprocess.Popen(
        [exe] + args,
        cwd=str(cwd) if cwd else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
        **kwargs,
    )
    tail: List[str] = []
    assert proc.stdout is not None
    try:
        for raw in proc.stdout:
            if is_cancelled():
                proc.terminate()
                raise InterruptedError("Vom Benutzer abgebrochen.")
            line = raw.strip()
            if line:
                tail.append(line)
                if len(tail) > 8:
                    tail.pop(0)
                on_line(line)
        code = proc.wait()
    finally:
        if proc.poll() is None:
            proc.terminate()
    if is_cancelled():
        raise InterruptedError("Vom Benutzer abgebrochen.")
    return code, " | ".join(tail[-4:])


def inspect_rc_params(exe: str, product: str) -> List[dict]:
    """Liest die offiziellen Parameter via `rc-astro <product> --json` (unterstützt JSON & NDJSON)."""
    key = (exe, product)
    if key in _PARAM_CACHE:
        return _PARAM_CACHE[key]
    if not exe or not Path(exe).is_file():
        return []
    kwargs = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}
    try:
        res = subprocess.run([exe, product, "--json"], capture_output=True, text=True, timeout=10, **kwargs)
        text = res.stdout.strip()
        if not text:
            return []
        # 1) Gesamten Output als einzelnes JSON versuchen
        try:
            doc = json.loads(text)
            if isinstance(doc, dict) and "parameters" in doc:
                _PARAM_CACHE[key] = doc["parameters"]
                return doc["parameters"]
        except json.JSONDecodeError:
            pass
        # 2) NDJSON: Zeile für Zeile nach dem Objekt mit "parameters" suchen
        for line in text.splitlines():
            line = line.strip()
            if not line.startswith("{"):
                continue
            try:
                obj = json.loads(line)
                if isinstance(obj, dict) and "parameters" in obj:
                    _PARAM_CACHE[key] = obj["parameters"]
                    return obj["parameters"]
            except json.JSONDecodeError:
                continue
        # 3) Mehrzeilige JSON-Blöcke mit raw_decode scannen
        dec = json.JSONDecoder()
        idx = 0
        while idx < len(text):
            brace = text.find("{", idx)
            if brace < 0:
                break
            try:
                obj, end = dec.raw_decode(text, brace)
                if isinstance(obj, dict) and "parameters" in obj:
                    _PARAM_CACHE[key] = obj["parameters"]
                    return obj["parameters"]
                idx = end
            except json.JSONDecodeError:
                idx = brace + 1
    except Exception:
        pass
    return []


def _find_flag(params: List[dict], *keywords: str) -> Optional[dict]:
    for p in params:
        flag = p.get("flag")
        if not flag or p.get("guiOnly"):
            continue
        hay = f"{p.get('name', '')} {p.get('label', '')} {flag}".lower()
        if all(k in hay for k in keywords):
            return p
    return None


def _clamp_param(p: dict, val: float) -> float:
    lo = p.get("min")
    hi = p.get("max")
    if lo is not None:
        val = max(float(lo), val)
    if hi is not None:
        val = min(float(hi), val)
    return val


def build_bxt_args(exe: str, sharpen_stars: float, star_halos: float,
                   sharpen_nonstellar: float, auto_psf: bool, psf_diameter: float,
                   extra_text: str = "") -> List[str]:
    """Baut ausschließlich Flags, die deine installierte rc-astro.exe wirklich kennt."""
    params = inspect_rc_params(exe, "bxt")
    args: List[str] = []

    if params:
        p_st = _find_flag(params, "sharpen", "star")
        p_ha = _find_flag(params, "halo")
        p_ns = _find_flag(params, "nonstellar") or _find_flag(params, "non", "star")
        p_auto = _find_flag(params, "auto", "psf")
        p_psf = _find_flag(params, "psf", "diam") or _find_flag(params, "psf")

        if p_st:
            args.extend([p_st["flag"], f"{_clamp_param(p_st, sharpen_stars):.2f}"])
        if p_ha and abs(star_halos) > 1e-3:
            args.extend([p_ha["flag"], f"{_clamp_param(p_ha, star_halos):.2f}"])
        if p_ns:
            args.extend([p_ns["flag"], f"{_clamp_param(p_ns, sharpen_nonstellar):.2f}"])
        if not auto_psf:
            if p_auto:
                args.append(f"{p_auto['flag']}=false")
            if p_psf:
                args.extend([p_psf["flag"], f"{_clamp_param(p_psf, psf_diameter):.2f}"])
    else:
        args.extend(["--sharpen-stars", f"{sharpen_stars:.2f}",
                     "--sharpen-nonstellar", f"{sharpen_nonstellar:.2f}"])

    if extra_text.strip():
        args.extend(shlex.split(extra_text))
    return args


def build_nxt_args(exe: str, denoise: float, detail: float, extra_text: str = "") -> List[str]:
    """Baut ausschließlich gültige NXT-Flags für deine installierte rc-astro.exe."""
    params = inspect_rc_params(exe, "nxt")
    args: List[str] = []

    if params:
        p_dn = _find_flag(params, "denoise") or _find_flag(params, "strength")
        p_dt = _find_flag(params, "detail") or _find_flag(params, "sharp")
        if p_dn:
            args.extend([p_dn["flag"], f"{_clamp_param(p_dn, denoise):.2f}"])
        # Detail-Flag nur senden, wenn die installierte NXT-Version es wirklich hat!
        if p_dt:
            args.extend([p_dt["flag"], f"{_clamp_param(p_dt, detail):.2f}"])
    else:
        # Sicherer Fallback (alle NXT-CLI-Versionen kennen --denoise, viele aber kein --detail)
        args.extend(["--denoise", f"{denoise:.2f}"])

    if extra_text.strip():
        args.extend(shlex.split(extra_text))
    return args


def run_graxpert(exe: str, input_fits: Path, output_base: Path,
                 smoothing: float, correction: str,
                 log: Callable[[str], None],
                 is_cancelled: Callable[[], bool]) -> Tuple[Path, Optional[Path]]:
    dir_path = output_base.parent
    base = output_base.name
    for old in dir_path.glob(f"{base}*"):
        try:
            old.unlink()
        except OSError:
            pass

    args = [
        str(input_fits), "-cli", "-cmd", "background-extraction",
        "-output", str(output_base),
        "-correction", correction,
        "-smoothing", f"{smoothing:.2f}",
        "-gpu", "true",
        "-bg",
    ]
    code, tail = _run_cli(exe, args, dir_path, lambda l: log(f"GraXpert: {l}"), is_cancelled)
    if code != 0:
        raise RuntimeError(f"GraXpert fehlgeschlagen (Exit {code}): {tail}")

    produced = [p for p in dir_path.glob(f"{base}*") if p.suffix.lower() in (".fits", ".fit", ".fts")]
    img = next((p for p in produced if "background" not in p.name.lower()), None)
    bg = next((p for p in produced if "background" in p.name.lower() and p != img), None)
    if img is None:
        raise FileNotFoundError("GraXpert wurde beendet, aber keine Ausgabedatei gefunden.")
    return img, bg


def run_rc_astro(exe: str, product: str, input_fits: Path, output_fits: Path,
                 extra_args: List[str],
                 progress: Callable[[float], None],
                 log: Callable[[str], None],
                 is_cancelled: Callable[[], bool]) -> None:
    if output_fits.exists():
        output_fits.unlink()

    names = {"bxt": "BlurXTerminator", "nxt": "NoiseXTerminator", "sxt": "StarXTerminator"}
    name = names.get(product, product)
    args = [product, str(input_fits), "-o", str(output_fits), "--json"] + list(extra_args)
    log(f"{name} Optionen: {' '.join(extra_args) if extra_args else '(Standard)'}")

    def handle_line(line: str) -> None:
        try:
            obj = json.loads(line)
            ev = obj.get("event")
            if ev == "progress" and "done" in obj:
                progress(max(0.0, min(1.0, float(obj["done"]) / 100.0)))
            elif ev == "status" and "message" in obj:
                log(f"{name}: {obj['message']}")
            elif ev in ("warning", "error") and "message" in obj:
                log(f"{name} ({ev}): {obj['message']}")
            elif ev == "info" and obj.get("topic") == "device":
                log(f"{name}: nutzt {str(obj.get('device', '')).upper()}")
        except json.JSONDecodeError:
            log(f"{name}: {line}")

    code, tail = _run_cli(exe, args, output_fits.parent, handle_line, is_cancelled)
    if code == 77:
        raise RuntimeError(f"{name} ist auf diesem PC nicht lizenziert (Exit 77).")
    if code != 0:
        raise RuntimeError(f"{name} fehlgeschlagen (Exit {code}): {tail}")
    if not output_fits.exists():
        raise FileNotFoundError(f"{name} fertig, aber Ausgabedatei fehlt: {output_fits}")


def default_starnet_path() -> str:
    """Sucht nach einer lokal installierten starnet++.exe unter Windows."""
    local = Path(os.environ.get("LOCALAPPDATA", ""))
    prog = Path(os.environ.get("PROGRAMFILES", r"C:\Program Files"))
    user = Path.home()
    candidates = [
        shutil.which("starnet++"),
        local / "Programs" / "StarNet" / "starnet++.exe",
        prog / "StarNet" / "starnet++.exe",
        prog / "StarNetCLI" / "starnet++.exe",
        Path(r"C:\StarNet\starnet++.exe"),
        Path(r"C:\StarNetCLI\starnet++.exe"),
        user / "StarNet" / "starnet++.exe",
    ]
    return next((str(p) for p in candidates if p and Path(p).is_file()), "")


def run_graxpert_denoise(exe: str, input_fits: Path, output_base: Path,
                         strength: float,
                         log: Callable[[str], None],
                         is_cancelled: Callable[[], bool]) -> Path:
    """Führt GraXpert AI Denoising über die CLI aus (ab GraXpert v3)."""
    dir_path = output_base.parent
    base = output_base.name
    for old in dir_path.glob(f"{base}*"):
        try:
            old.unlink()
        except OSError:
            pass

    args = [
        str(input_fits), "-cli", "-cmd", "denoising",
        "-output", str(output_base),
        "-strength", f"{max(0.0, min(1.0, strength)):.2f}",
        "-gpu", "true",
    ]
    log(f"GraXpert Denoise (Strength {strength:.2f})…")
    code, tail = _run_cli(exe, args, dir_path, lambda l: log(f"GraXpert: {l}"), is_cancelled)
    if code != 0:
        raise RuntimeError(f"GraXpert Denoise fehlgeschlagen (Exit {code}): {tail}")

    produced = [p for p in dir_path.glob(f"{base}*") if p.suffix.lower() in (".fits", ".fit", ".fts")]
    if not produced:
        raise FileNotFoundError("GraXpert Denoise beendet, aber keine Ausgabedatei gefunden.")
    return produced[0]


def run_starnet(exe: str, input_tif: Path, output_tif: Path, stride: int,
                log: Callable[[str], None],
                is_cancelled: Callable[[], bool]) -> Path:
    """Führt StarNet++ v2 CLI auf einem 16-Bit-TIFF aus (cwd = Ordner von starnet++.exe für Gewichte)."""
    exe_path = Path(exe)
    if not exe or not exe_path.is_file():
        raise FileNotFoundError(
            f"starnet++.exe nicht gefunden: {exe}\n"
            "Bitte Pfad zu StarNet++ v2 CLI unter Einstellungen (⚙) eintragen."
        )
    if output_tif.exists():
        output_tif.unlink()

    args = [str(input_tif), str(output_tif), str(int(stride))]
    log(f"StarNet++ v2 (Stride {int(stride)})…")
    # Wichtig: cwd = Ordner der starnet++.exe, damit starnet2_weights.pb gefunden wird!
    code, tail = _run_cli(str(exe_path), args, exe_path.parent, lambda l: log(f"StarNet++: {l}"), is_cancelled)
    if code != 0:
        raise RuntimeError(f"StarNet++ fehlgeschlagen (Exit {code}): {tail}")
    if not output_tif.exists():
        raise FileNotFoundError(f"StarNet++ fertig, aber Ausgabedatei fehlt: {output_tif}")
    return output_tif


def default_astap_path() -> str:
    """Sucht nach einer lokal installierten astap_cli.exe oder astap.exe unter Windows."""
    local = Path(os.environ.get("LOCALAPPDATA", ""))
    prog = Path(os.environ.get("PROGRAMFILES", r"C:\Program Files"))
    prog86 = Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"))
    candidates = [
        shutil.which("astap_cli"),
        shutil.which("astap"),
        prog / "astap" / "astap_cli.exe",
        prog / "astap" / "astap.exe",
        prog86 / "astap" / "astap_cli.exe",
        prog86 / "astap" / "astap.exe",
        local / "Programs" / "astap" / "astap_cli.exe",
        Path(r"C:\astap\astap_cli.exe"),
        Path(r"C:\astap\astap.exe"),
    ]
    return next((str(p) for p in candidates if p and Path(p).is_file()), "")


def run_astap_solve(
    exe: str, input_fits: Path,
    fov_deg: float = 0.0, search_radius: float = 180.0,
    log: Callable[[str], None] = lambda _: None,
    is_cancelled: Callable[[], bool] = lambda: False,
):
    """Führt ASTAP CLI (-update) aus und gibt den aktualisierten astropy.io.fits.Header zurück."""
    from astropy.io import fits

    exe_path = Path(exe)
    if not exe or not exe_path.is_file():
        raise FileNotFoundError(
            f"ASTAP nicht gefunden: {exe}\n"
            "Bitte Pfad zu astap_cli.exe (oder astap.exe) unter Einstellungen (⚙) eintragen."
        )

    # Alte .wcs/.ini-Reste neben der temporären FITS-Datei entfernen
    for suf in (".wcs", ".ini"):
        try:
            input_fits.with_suffix(suf).unlink(missing_ok=True)
        except OSError:
            pass

    args = [
        "-f", str(input_fits),
        "-r", f"{max(1.0, min(180.0, float(search_radius))):.1f}",
        "-fov", f"{max(0.0, float(fov_deg)):.3f}",
        "-z", "0",
        "-update",
    ]
    log(f"ASTAP Plate-Solve: FOV={'Auto' if fov_deg <= 0 else f'{fov_deg:.2f}°'}, Suchradius={search_radius:.0f}°…")
    code, tail = _run_cli(str(exe_path), args, exe_path.parent, lambda l: log(f"ASTAP: {l}"), is_cancelled)
    if code != 0:
        raise RuntimeError(
            f"ASTAP Plate-Solve nicht erfolgreich (Exit {code}): {tail}\n"
            "Tipp: Prüfe, ob eine ASTAP-Sterndatenbank (z. B. D50/D80) installiert ist, "
            "oder gib das ungefähre FOV (in Grad) an."
        )

    with fits.open(input_fits, memmap=False) as hdul:
        hdr = hdul[0].header.copy()

    if "CTYPE1" not in hdr or "CRVAL1" not in hdr:
        raise RuntimeError("ASTAP wurde beendet, aber im FITS-Header wurde kein WCS eingetragen.")
    return hdr