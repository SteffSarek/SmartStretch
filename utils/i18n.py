# SmartStretch — Lightweight i18n helper (German / English)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations
from typing import Optional

from PySide6.QtCore import QSettings

from utils.i18n_en import ABOUT_HTML_EN, EN_STRINGS

SUPPORTED_LANGUAGES = (
    ("de", "Deutsch"),
    ("en", "English"),
)

_current_lang: str = "de"


def init_lang(settings: Optional[QSettings] = None) -> str:
    """Liest die gespeicherte Sprache aus QSettings (Standard: 'de')."""
    global _current_lang
    qs = settings if settings is not None else QSettings("SmartStretch", "App")
    raw = str(qs.value("language", "de") or "de").strip().lower()
    _current_lang = raw if raw in ("de", "en") else "de"
    return _current_lang


def get_lang() -> str:
    return _current_lang


def set_lang(lang: str, settings: Optional[QSettings] = None) -> str:
    """Setzt und speichert die Sprache ('de' oder 'en')."""
    global _current_lang
    code = lang.strip().lower()
    if code not in ("de", "en"):
        code = "de"
    _current_lang = code
    qs = settings if settings is not None else QSettings("SmartStretch", "App")
    qs.setValue("language", code)
    return _current_lang


def t(text: str, **kwargs) -> str:
    """Gibt den Text in der aktuellen Sprache zurück (Deutsch = Original)."""
    out = EN_STRINGS.get(text, text) if _current_lang == "en" else text
    if kwargs:
        try:
            return out.format(**kwargs)
        except Exception:
            return out
    return out


def get_about_html(app_version: str) -> str:
    """Liefert den HTML-Text für den Über-/Lizenz-Dialog in der gewählten Sprache."""
    if _current_lang == "en":
        return ABOUT_HTML_EN.format(app_version=app_version)

    return f"""
        <h2 style="color:#8f96ff; margin-bottom:2px;">SmartStretch {app_version}</h2>
        <p style="color:#a6aac2; margin-top:0;">Linearer Schmalband- &amp; Dualband-Astro-Workflow für Windows (Python / PySide6)</p>

        <p><b>Lizenz:</b> Dieses Programm ist Freie Software unter der
        <b>GNU General Public License v3.0 oder neuer (GPL-3.0-or-later)</b>.<br>
        Es wird ohne jede Gewährleistung bereitgestellt. Lizenztext:
        <a style="color:#8f96ff;" href="https://www.gnu.org/licenses/gpl-3.0.html">gnu.org/licenses/gpl-3.0.html</a></p>

        <h3 style="color:#ffd978;">Enthaltene Algorithmen &amp; portierte Skripte</h3>
        <ul>
          <li><b>VeraLux Suite</b> (HyperMetric Stretch v1.5.2, Curves v1.0.1, Revela v1.0.2, StarComposer v2.1.1, Alchemy)<br>
              Autor: <b>Riccardo Paterniti (2025)</b> · Lizenz: <b>GPL-3.0-or-later</b><br>
              <a style="color:#8f96ff;" href="https://gitlab.com/free-astro/siril-scripts">gitlab.com/free-astro/siril-scripts</a></li><br>
          <li><b>Cosmic Clarity AI4 Engine</b> (Sharpen &amp; Denoise ONNX-Inferenz, adaptiert aus Cosmic Clarity AI4 für Siril)<br>
              Siril-Adaption: <b>Adrian Knagg-Baugh (2026)</b> · Modelle &amp; Design: <b>Franklin Marek / SetiAstro</b> · Lizenz: <b>GPL-3.0-or-later</b></li><br>
          <li><b>Statistical Stretch v3.1.3</b> (Seti Astro Port: Lower-Half-MAD, Luma-Blend &amp; HDR Highlight Compress)<br>
              Autor: <b>Cyril Richard / Seti Astro (2026)</b> · Lizenz: <b>GPL-3.0-or-later</b></li><br>
          <li><b>AutoGradientRemoval v1.1.0</b> (Multiskalen-Hintergrundabzug mit Strukturschutz)<br>
              Autor: <b>Cyril Richard (2026)</b> · Lizenz: <b>GPL-3.0-or-later</b></li><br>
          <li><b>AutoCrop v1.1</b> (Kontur- &amp; Largest-Interior-Rectangle-Ansatz für Hybrid-AutoCrop)<br>
              Autor: <b>Gottfried Rotter (2025)</b> · Lizenz: <b>MIT License</b></li><br>
          <li><b>Nebulist (DracoSHO)</b> (Draco-Multi-HDU-Erkennung, CIE-L*a*b*-LRGB, NarrowbandNormalization-, PSCM- &amp; rc-astro-JSON-Portierung)<br>
              Autor: <b>Bernd Zweverink (2026)</b> · Lizenz: <b>GPL-3.0-or-later</b></li><br>
          <li><b>NarrowbandNormalization</b> (Paletten &amp; Synthetisches Grün, nach veröffentlichtem Verfahren)<br>
              Autoren: <b>Bill Blanshan &amp; Mike Cranfield (Cosmic Photons)</b></li><br>
          <li><b>Planck Star Color Mapping (PSCM)</b> (Sternfarben-Verfahren)<br>
              Autor: <b>DrRaupach</b> · <a style="color:#8f96ff;" href="https://drraupach.github.io/PSCM/">drraupach.github.io/PSCM/</a></li>
        </ul>

        <h3 style="color:#ffd978;">Externe Programme (separat installiert, kein Code enthalten)</h3>
        <ul>
          <li><b>BlurXTerminator, NoiseXTerminator, StarXTerminator (rc-astro CLI)</b> – Russell Croman / RC-Astro (kommerziell, eigene Lizenz erforderlich)</li>
          <li><b>GraXpert</b> – Steffen Hirtle &amp; Mitwirkende (GPL-3.0)</li>
          <li><b>StarNet++ v2 CLI</b> – Nikita Misiura (Freeware, separat installiert)</li>
        </ul>

        <h3 style="color:#ffd978;">Verwendete Open-Source-Bibliotheken</h3>
        <p style="color:#b8bcd4;">PySide6 / Qt (LGPL-3.0), NumPy, SciPy, Astropy, tifffile (BSD-3), OpenCV (Apache-2.0), ONNX Runtime (MIT).</p>
    """