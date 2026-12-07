# Third-Party Licenses & Notices

SmartStretch itself is licensed under the **GNU General Public License v3.0 or later (`GPL-3.0-or-later`)**.
See the `LICENSE` file in the root directory for the full GPL-3.0 license text.

This document lists the third-party open-source projects, algorithms, and libraries used or adapted in SmartStretch.

---

## 1. Ported / Adapted Astrophotography Algorithms & Scripts

### VeraLux Suite (GPL-3.0-or-later)
- **Components adapted:** HyperMetric Stretch v1.5.2, Curves v1.0.1, Revela v1.0.2, StarComposer v2.1.1
- **Copyright:** Copyright (C) 2025 Riccardo Paterniti
- **License:** GNU General Public License v3.0 or later (`GPL-3.0-or-later`)
- **Source:** https://gitlab.com/free-astro/siril-scripts

### Statistical Stretch v3.1.3 (GPL-3.0-or-later)
- **Components adapted:** Seti Astro Statistical Stretch (Lower-Half MAD, Luma Blend, HDR Highlight Compress)
- **Copyright:** Copyright (C) 2026 Cyril Richard / Seti Astro
- **License:** GNU General Public License v3.0 or later (`GPL-3.0-or-later`)

### AutoGradientRemoval v1.1.0 (GPL-3.0-or-later)
- **Components adapted:** Multiscale background extraction with structure protection
- **Copyright:** Copyright (C) 2026 Cyril Richard
- **License:** GNU General Public License v3.0 or later (`GPL-3.0-or-later`)

### Nebulist / DracoSHO (GPL-3.0-or-later)
- **Components adapted:** Draco Multi-HDU FITS detection, CIE L*a*b* LRGB helpers, NarrowbandNormalization, PSCM & rc-astro JSON flag introspection
- **Copyright:** Copyright (C) 2026 Bernd Zweverink
- **License:** GNU General Public License v3.0 or later (`GPL-3.0-or-later`)

### AutoCrop v1.1 (MIT License)
- **Components inspired/adapted:** Contour & Largest-Interior-Rectangle (LIR) approach in `autocrop_engine.py`
- **Copyright:** Copyright (c) 2025 Gottfried Rotter
- **License:** MIT License


MIT License

Copyright (c) 2025 Gottfried Rotter

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.


Published Methods (Attribution)

NarrowbandNormalization — Published narrowband palette & synthetic green blending method by Bill Blanshan & Mike Cranfield (Cosmic Photons).
Planck Star Color Mapping (PSCM) — Published star color calibration method by DrRaupach (https://drraupach.github.io/PSCM/).

2. Open-Source Runtime Libraries (Bundled in Windows Releases)
PySide6 / Qt for Python — LGPL-3.0
NumPy — BSD-3-Clause
SciPy — BSD-3-Clause
Astropy — BSD-3-Clause
OpenCV (opencv-python / opencv-python-headless) — Apache-2.0
tifffile — BSD-3-Clause

3. External Tools (NOT Bundled)
SmartStretch does not include any proprietary or third-party binaries for the following optional external CLI tools. Users must install and license them separately:
RC-Astro CLI (rc-astro.exe) — BlurXTerminator, NoiseXTerminator, StarXTerminator (Russell Croman / RC-Astro, commercial license)
GraXpert (GraXpert.exe) — Steffen Hirtle & Contributors (GPL-3.0)