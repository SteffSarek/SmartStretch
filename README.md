# SmartStretch

**A fast, guided 10-step linear astrophotography workflow for Windows — built for Dualband (OSC), DWARFLAB Draco SHO, and Broadband RGB stacks.**

![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)
![Platform: Windows](https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D6.svg)
![Python: 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)
![UI: DE / EN](https://img.shields.io/badge/UI-English%20%7C%20Deutsch-6c63ff.svg)

SmartStretch guides you from linear stacked FITS data to a finished astro image in 10 structured steps — including **linear star removal before stretching**, so true linear stars can be recombined cleanly with **VeraLux StarComposer** at the end.

---

## Highlights

- **Guided 10-Step Workflow** with clear visual progress, step rollback prompts, and crop/stretch safety guards.
- **Multi-Format Input:** Opens **DWARFLAB Draco Multi-HDU SHO** files automatically (`SO` + `HO`), single Dualband/RGB FITS stacks, or two separate `SO` + `HO` FITS files.
- **Linear Star Workflow:** Runs StarXTerminator on **linear 32-bit data** before stretching and preserves the true linear star layer (`linear − starless`) for Step 9.
- **6-Tile Interactive Stretch Gallery:** Visually compare 6 presets side-by-side — switchable between **VeraLux HyperMetric Stretch (HMS v1.5.2)** and **Seti Astro Statistical Stretch (v3.1.3)**, plus full manual fine-tuning tabs for both.
- **Linear Core HDR:** Tame blown-out cores (Orion Nebula, bright galaxies) *before* stretching while preserving core detail and color.
- **Dual-Resolution Live Preview:** Smooth `1200 px` updates while dragging sliders, automatically sharpening to **`2400 px`** after 240 ms — plus instant **Spacebar Before/After** comparison.
- **True Disk-Backed Undo/Redo (`Ctrl+Z` / `Ctrl+Y`)** with automatic temporary folder cleanup (`SmartStretch_work`) on exit.
- **Bilingual UI (English / Deutsch):** Switchable anytime via **⚙ Settings** (restarts into selected language).
- **Live Log Panel + Rotating Logfile** (`smartstretch.log`) for transparent troubleshooting.

---

## The 10-Step Workflow

| Step | Stage | Key Tools |
|---:|---|---|
| **1** | **Load Files** | Draco Multi-HDU SHO, single Dualband/OSC/RGB FITS, or two separate `SO` + `HO` stacks |
| **2** | **Crop & Orientation** | Hybrid Auto-Crop (Contour + LIR + Noise refinement), percentage crop, free crop box, aspect ratios, flip/rotate |
| **3** | **Background & Balance** | Built-in **AutoGradientRemoval v1.1.0** (or optional GraXpert), linear sky background neutralization (2–18% sky luminance), broadband star white balance |
| **4** | **Deconvolution** | BlurXTerminator presets & custom sliders (via `rc-astro.exe`) |
| **5** | **Linear Denoise** | NoiseXTerminator presets & custom sliders (via `rc-astro.exe`) |
| **6** | **Linear Star Removal** | StarXTerminator on linear 32-bit data — automatically secures linear stars for Step 9 |
| **7** | **Stretching** | Optional **Core HDR**, **6-Tile Stretch Gallery**, manual **VeraLux HMS v1.5.2** & **Statistical Stretch (SAS v3.1.3)** |
| **8** | **Color, Palettes & Polish** | Narrowband Palette Tuner (HOO, SHO, Foraxx, etc.), stackable polish tools, **VeraLux Curves v1.0.1**, **VeraLux Revela v1.0.2** (À-trous wavelets), optional post-BlurX/NoiseX |
| **9** | **Recombine Stars** | **VeraLux StarComposer v2.1.1** with Planck Star Color Mapping (PSCM), star reduction & optical healing |
| **10** | **Export & Final Crop** | Final framing crop, optional final BlurX pass, export as **16-bit TIFF**, **32-bit FITS**, **PNG**, or **JPEG** (plus starless & star-only layers) |

---

## Installation & Quick Start

### Option A: Windows Installer or Portable ZIP (Recommended)
1. Download `SmartStretch_0.5_Setup.exe` (installer) or `SmartStretch_0.5_Portable_Win64.zip` from the **Releases** page.
2. Install or extract and launch `SmartStretch.exe`.
3. Open **⚙ Settings** to configure your language (`English` / `Deutsch`) and optional external tool paths.

### Option B: Run from Source (Python 3.10–3.12)
```powershell
git clone https://github.com/SteffSarek/SmartStretch.git
cd SmartStretch
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

---

## Optional External Tools

SmartStretch includes built-in gradient extraction, cropping, stretching, palettes, curves, wavelets, and star recomposition out of the box. For AI deconvolution, denoising, and star removal, SmartStretch integrates cleanly with externally installed CLI tools (no proprietary code is bundled):

- **RC-Astro CLI (`rc-astro.exe`)** — BlurXTerminator, NoiseXTerminator, StarXTerminator *(commercial software by Russell Croman; separate license required)*.
- **GraXpert (`GraXpert.exe`)** — Optional external alternative to the built-in AutoGradientRemoval *(GPL-3.0)*.

Configure both executable paths anytime via the **⚙ Settings** button in the top bar.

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
     .\build_installer.bat
     ```
   This creates both:
   - `release\SmartStretch_0.5_Portable_Win64.zip`
   - `release\SmartStretch_0.5_Setup.exe`

---

## Project Structure

```text
SmartStretch/
├── main.py                  # Main window, workflow orchestration & dual-resolution rendering
├── ui_pages.py              # 10 workflow step pages
├── ui_widgets.py            # ImageViewer, Splashscreen, FloatSlider, Settings & About dialogs
├── stretch_gallery.py       # 6-tile interactive HMS & Statistical Stretch gallery
├── curves_widget.py         # Interactive VeraLux Curves widget with live histogram & eyedropper
├── astro_core.py            # FITS/TIFF I/O, Draco multi-HDU scanner, MTF, CIE L*a*b*
├── autocrop_engine.py       # Hybrid Auto-Crop (Contour + LIR + noise edge refinement)
├── gradient_engine.py       # AutoGradientRemoval v1.1.0 engine
├── veralux_engines.py       # Core HDR, VeraLux HMS, NBN palettes, polish, Curves & StarComposer
├── stat_stretch_engine.py   # Seti Astro Statistical Stretch v3.1.3 port
├── revela_engine.py         # VeraLux Revela v1.0.2 À-trous wavelet engine
├── external_tools.py        # rc-astro CLI (NDJSON flag introspection) & GraXpert runner
├── history_manager.py       # Disk-backed FITS Undo/Redo history & cleanup
├── logger_setup.py          # Thread-safe queue logging & rotating smartstretch.log
├── i18n.py / i18n_en.py     # Bilingual German / English UI translation system
├── make_icon.py             # Generates multi-resolution assets/smartstretch.ico
├── SmartStretch.spec        # PyInstaller build specification
├── build_exe.bat            # One-click PyInstaller build script
├── build_installer.bat      # One-click Portable ZIP + Inno Setup release builder
└── installer/
    └── SmartStretch.iss     # Inno Setup 6 Windows installer script
```

---

## Credits & License

SmartStretch is Free Software released under the **GNU General Public License v3.0 or later (`GPL-3.0-or-later`)**. See [LICENSE](LICENSE) for full terms.

SmartStretch builds upon open-source algorithms and scripts published by the astrophotography community:

- **VeraLux Suite** (HyperMetric Stretch v1.5.2, Curves v1.0.1, Revela v1.0.2, StarComposer v2.1.1) — Riccardo Paterniti (2025), GPL-3.0-or-later
- **Statistical Stretch v3.1.3** — Cyril Richard / Seti Astro (2026), GPL-3.0-or-later
- **AutoGradientRemoval v1.1.0** — Cyril Richard (2026), GPL-3.0-or-later
- **AutoCrop v1.1** (Contour & LIR approach) — Gottfried Rotter (2025), MIT License
- **Nebulist (DracoSHO)** (Draco multi-HDU detection, CIE L*a*b*, NBN/PSCM & rc-astro JSON porting) — Bernd Zweverink (2026), GPL-3.0-or-later
- **NarrowbandNormalization** — Bill Blanshan & Mike Cranfield (Cosmic Photons)
- **Planck Star Color Mapping (PSCM)** — DrRaupach