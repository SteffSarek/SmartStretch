# SmartStretch

**A fast, guided 10-step linear astrophotography workflow for Windows — built for Dualband (OSC), DWARFLAB Draco SHO, and Broadband RGB stacks. 100% usable with free & open-source AI tools, with seamless optional RC-Astro support.**

![Version: 0.9](https://img.shields.io/badge/Version-0.9-6c63ff.svg)
![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)
![Platform: Windows](https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D6.svg)
![Python: 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)
![UI: DE / EN](https://img.shields.io/badge/UI-English%20%7C%20Deutsch-23693d.svg)

SmartStretch guides you from linear stacked FITS or TIFF data to a finished astro image in 10 structured steps — including **linear star removal before stretching**, so true linear stars can be recombined cleanly with **VeraLux StarComposer** at the end.

---

## Highlights

- **100% Free End-to-End AI Workflow (or RC-Astro):** Built-in **Cosmic Clarity AI4** (Sharpen & Denoise via lightweight ONNX Runtime DirectML on NVIDIA/AMD/Intel GPUs), **GraXpert AI**, **StarNet++ v2 (linear)**, and **ASTAP Plate-Solve** — alongside optional **RC-Astro CLI (`rc-astro.exe`)**. Hide any tools you don't use right in **Settings** (takes effect immediately without restart).
- **Multi-Format Input (FITS & TIFF):** Opens **DWARFLAB Draco Multi-HDU SHO** files (`SO` + `HO`), single Dualband/RGB FITS or 8/16/32-bit TIFF stacks, or two separate `SO` + `HO` files.
- **Interactive Crop & Free Rotation:** Hybrid Auto-Crop (Contour + LIR + Noise refinement), resizable 8-handle crop frame, aspect-ratio lock, and live free rotation behind the frame — automatically preserving WCS coordinates.
- **Survey Reference Gradient Correction (SRGC-Light) + ASTAP:** Remove gradients on frame-filling nebulae against real all-sky surveys (NSNS, DSS2, SHASSA, Finkbeiner) via cached HiPS tiles, with one-click **ASTAP plate-solving** right in Step 3.
- **Linear Star Workflow:** Runs **StarXTerminator** or **StarNet++ v2** (via exact invertible MTF pre-stretch/unstretch) on **linear 32-bit data** before stretching, preserving true linear stars (`linear − starless`) for Step 9.
- **6-Tile Stretch Gallery + 3 Manual Engines:** Visually compare 6 presets side-by-side — switchable between **VeraLux HyperMetric Stretch (HMS v1.5.2)** and **Arcsinh / Two-Point Deep / GHS**, plus manual tabs for **VeraLux HMS**, **Arcsinh / GHS**, and **Seti Astro Statistical Stretch (SAS)**, preceded by optional **Linear Core HDR**.
- **Dual-Resolution Live Preview & Spacebar Before/After:** Smooth `1200 px` slider feedback that automatically sharpens to **`2400 px`** after 240 ms.
- **Interactive History Browser & Quick-Save at Every Step:** Jump to any saved state with live thumbnail preview, export any earlier state, or save the current step anytime (`FITS / TIFF / PNG / JPEG`) with automatic temporary cleanup on exit.
- **Bilingual UI (English / Deutsch)** + live log panel and rotating `smartstretch.log`.

---

## The 10-Step Workflow

| Step | Stage | Key Tools |
|---:|---|---|
| **1** | **Load Files** | Draco Multi-HDU SHO, single Dualband/RGB FITS or TIFF, or two separate `SO` + `HO` stacks |
| **2** | **Crop & Orientation** | Hybrid Auto-Crop, interactive 8-handle crop box, aspect lock, live free rotation (`-45° .. +45°`), flip/90° rotate |
| **3** | **Background & Balance** | Built-in **AutoGradientRemoval v1.1.0**, **Survey (SRGC-Light)** with **ASTAP Plate-Solve**, optional **GraXpert**, linear sky neutralization & broadband star white balance |
| **4** | **Sharpening** | **Cosmic Clarity AI4 Sharpen (Free)** (Stellar & Non-Stellar, Auto-PSF) or **BlurXTerminator** |
| **5** | **Linear Denoise** | **Cosmic Clarity AI4 Denoise (Free)** (Full / Lite / Walking Noise), **GraXpert AI (Free)**, or **NoiseXTerminator** |
| **6** | **Linear Star Removal** | **StarNet++ v2 (Free, linear MTF roundtrip)** or **StarXTerminator** — automatically secures linear stars for Step 9 |
| **7** | **Stretching** | Optional **Core HDR**, **6-Tile Stretch Gallery** (*VeraLux HMS* & *Arcsinh / Deep / GHS*), plus manual tabs for **VeraLux HMS**, **Arcsinh / GHS**, and **Statistical Stretch (SAS)** |
| **8** | **Color, Palettes & Polish** | Narrowband Palette Tuner (HOO, SHO, Foraxx, etc.), stackable polish tools, **VeraLux Curves v1.0.1**, **VeraLux Revela v1.0.2** (À-trous wavelets), post-AI Denoise/Sharpen |
| **9** | **Recombine Stars** | **VeraLux StarComposer v2.1.1** with Planck Star Color Mapping (PSCM), star reduction & optical healing |
| **10** | **Export & Final Crop** | Final framing crop & rotation, optional final **Cosmic Clarity AI4** or **BlurX** pass, export as **16-bit TIFF**, **32-bit FITS**, **PNG**, or **JPEG** (plus starless & star-only layers) |

---

## Installation & Quick Start

### Option A: Windows Installer or Portable ZIP (Recommended)
1. Download `SmartStretch_0.9_Setup.exe` (installer) or `SmartStretch_0.9_Portable_Win64.zip` from the **Releases** page.
2. Install or extract and launch `SmartStretch.exe`.
3. Click **Settings** in the top-left bar to choose your language (`English` / `Deutsch`), enable/disable external tools, and point to optional tool paths or an existing Siril Cosmic Clarity models folder.

### Option B: Run from Source (Python 3.10–3.12)
```powershell
git clone https://github.com/<your-username>/SmartStretch.git
cd SmartStretch
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

---

## External Tools & AI Models (Optional)

SmartStretch bundles **no proprietary binaries or third-party AI model weights**. All optional tools can be enabled/disabled anytime in **Settings**:

- **Cosmic Clarity AI4 Models (Free, © Franklin Marek / SetiAstro):** Auto-detected if already installed in Siril (`%LOCALAPPDATA%\siril\cosmic_clarity`), selectable from any folder, or downloadable via the one-click button in Steps 4/5.
- **StarNet++ v2 CLI (`starnet++.exe` — Freeware, Nikita Misiura):** Optional free linear star removal in Step 6.
- **GraXpert (`GraXpert.exe` — GPL-3.0):** Optional external gradient & AI denoising in Steps 3, 5 & 8.
- **ASTAP (`astap_cli.exe` / `astap.exe` — Free, Han Kleijn):** Optional fast local/blind plate-solver for SRGC in Step 3.
- **RC-Astro CLI (`rc-astro.exe` — Commercial, Russell Croman):** Optional BlurXTerminator, NoiseXTerminator & StarXTerminator (separate license required).

---

## Building the Windows `.exe` & Installer

1. **Build standalone folder (`dist\SmartStretch\SmartStretch.exe`):**
   ```powershell
   .\build_exe.bat
   ```
2. **Build Portable ZIP + Windows Installer (`release\`):**
   - Optional: install **Inno Setup 6** once:
     ```powershell
     winget install JRSoftware.InnoSetup
     ```
   - Then run:
     ```powershell
     .\build_installer.bat --rebuild
     ```
   This creates both:
   - `release\SmartStretch_0.9_Portable_Win64.zip`
   - `release\SmartStretch_0.9_Setup.exe`

---

## Project Structure

```text
SmartStretch/
├── main.py                         # Minimal entry point (splash, logging, i18n, MainWindow)
├── core/
│   ├── astro_core.py               # FITS/TIFF I/O, Draco multi-HDU scanner, WCS crop, MTF, Lab
│   ├── autocrop_engine.py          # Hybrid Auto-Crop (Contour + LIR + noise edge refinement)
│   ├── gradient_engine.py          # AutoGradientRemoval v1.1.0 engine
│   ├── srgc_engine.py              # Survey Reference Gradient Correction (SRGC-Light, HiPS tiles)
│   ├── cosmic_clarity_engine.py    # Cosmic Clarity AI4 ONNX engine (Sharpen & Denoise)
│   ├── veralux_engines.py          # Core HDR, VeraLux HMS, NBN, polish, Curves & StarComposer
│   ├── arcsinh_stretch_engine.py   # Arcsinh, Two-Point Deep & Generalised Hyperbolic Stretch
│   ├── stat_stretch_engine.py      # Seti Astro Statistical Stretch v3.1.3 port
│   ├── revela_engine.py            # VeraLux Revela v1.0.2 À-trous wavelet engine
│   └── external_tools.py           # rc-astro CLI, GraXpert, StarNet++ v2 & ASTAP CLI runners
├── gui/
│   ├── main_window.py              # MainWindow, header bar, tool visibility & dual-res renderer
│   ├── workflow_actions.py         # Mixin for Steps 1–6 & 10 (I/O, crop/rotate, AI, export)
│   ├── stretch_polish_actions.py   # Mixin for Steps 7–9 (HDR, stretch, palettes, curves, SC)
│   ├── ui_pages.py                 # All 10 workflow step pages
│   ├── ui_widgets.py               # Stylesheet, Splash, vector icons, Settings & About dialogs
│   ├── image_viewer.py             # Interactive 8-handle crop & live free-rotation viewer
│   ├── curves_widget.py            # Interactive VeraLux Curves widget with histogram & pipette
│   ├── stretch_gallery.py          # 6-tile interactive HMS & Arcsinh/Deep/GHS comparison
│   └── history_dialog.py           # Interactive History Browser with thumbnail preview & export
├── utils/
│   ├── history_manager.py          # Disk-backed FITS Undo/Redo history & cleanup
│   ├── logger_setup.py             # Thread-safe queue logging & rotating smartstretch.log
│   ├── i18n.py / i18n_en.py        # Bilingual German / English translation system
├── installer/
│   └── SmartStretch.iss            # Inno Setup 6 Windows installer script (DE / EN)
├── make_icon.py                    # Generates multi-resolution assets/smartstretch.ico
├── SmartStretch.spec               # PyInstaller build specification
├── build_exe.bat                   # One-click PyInstaller build script
└── build_installer.bat             # One-click Portable ZIP + Inno Setup release builder
```

---

## Credits & License

SmartStretch is Free Software released under the **GNU General Public License v3.0 or later (`GPL-3.0-or-later`)**. See [LICENSE](LICENSE) and [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md) for full terms and third-party notices.

SmartStretch builds upon open-source algorithms and scripts published by the astrophotography community:

- **VeraLux Suite** (HyperMetric Stretch v1.5.2, Curves v1.0.1, Revela v1.0.2, StarComposer v2.1.1) — Riccardo Paterniti (2025), GPL-3.0-or-later
- **Cosmic Clarity AI4 Engine & SRGC** — Franklin Marek / SetiAstro & Siril adaptation by Adrian Knagg-Baugh (2026), GPL-3.0-or-later
- **Statistical Stretch v3.1.3 & AutoGradientRemoval v1.1.0** — Cyril Richard / Seti Astro (2026), GPL-3.0-or-later
- **AutoCrop v1.1** (Contour & LIR approach) — Gottfried Rotter (2025), MIT License
- **Nebulist (DracoSHO)** (Draco multi-HDU detection, CIE L*a*b*, NBN/PSCM & rc-astro JSON porting) — Bernd Zweverink (2026), GPL-3.0-or-later
- **NarrowbandNormalization** — Bill Blanshan & Mike Cranfield (Cosmic Photons)
- **Planck Star Color Mapping (PSCM)** — DrRaupach