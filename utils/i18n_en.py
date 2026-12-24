# SmartStretch — English translation dictionary & About HTML
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

EN_STRINGS: dict[str, str] = {
    # --- Window, Splash, Toolbar & Navigation ---
    "SmartStretch {ver} – Linearer Astro-Workflow": "SmartStretch {ver} – Linear Astro Workflow",
    "Version {ver}  ·  Schmalband- & VeraLux-Workflow": "Version {ver}  ·  Narrowband & VeraLux Workflow",
    "Starte SmartStretch…": "Starting SmartStretch…",
    "Lade NumPy & OpenCV…": "Loading NumPy & OpenCV…",
    "Lade FITS- & TIFF-Engine (Astropy)…": "Loading FITS & TIFF engine (Astropy)…",
    "Lade AutoCrop-, Gradienten- & VeraLux-Engines…": "Loading AutoCrop, Gradient & VeraLux engines…",
    "Starte Oberfläche…": "Starting user interface…",
    "Bereit!": "Ready!",
    "Über SmartStretch & Lizenzen (GPL-3.0)": "About SmartStretch & Licenses (GPL-3.0)",
    "Einstellungen (Tool-Pfade & Aufräumen)": "Settings (Language, Tool Paths & Cleanup)",
    "Protokoll": "Log",
    "■ Stopp": "■ Stop",
    "← Zurück": "← Back",
    "Weiter →": "Next →",
    "✓ Schritt abgeschlossen": "✓ Step completed",
    "◀ Rückgängig": "◀ Undo",
    "Stand {idx}/{total}: {label}": "State {idx}/{total}: {label}",
    "Rückgängig: {label} (Strg+Z)": "Undo: {label} (Ctrl+Z)",
    "Wiederholen: {label} (Strg+Y)": "Redo: {label} (Ctrl+Y)",
    "HO / Hauptbild": "HO / Main Image",
    "Leertaste: Vorher": "Space: Before",
    "VORHER": "BEFORE",

    # --- Settings & About Dialog ---
    "SmartStretch – Einstellungen": "SmartStretch – Settings",
    "Sprache / Language:": "Language / Sprache:",
    "Arbeitsordner (SmartStretch_work) beim Beenden automatisch aufräumen":
        "Automatically clean up work folder (SmartStretch_work) on exit",
    "Löscht temporäre 32-Bit-FITS-Snapshots (Undo-Verlauf) beim Schließen und spart mehrere GB Speicherplatz.":
        "Deletes temporary 32-bit FITS snapshots (undo history) on exit and saves several GB of disk space.",
    "Wählen…": "Browse…",
    "Programm wählen": "Select Executable",
    "Programme (*.exe);;Alle (*.*)": "Executables (*.exe);;All Files (*.*)",
    "Über SmartStretch & Lizenzen": "About SmartStretch & Licenses",
    "Sprache geändert": "Language Changed",
    "Die Sprache wurde auf {lang_name} umgestellt.\nBitte starte SmartStretch neu, damit alle Texte übernommen werden.":
        "The language has been changed to {lang_name}.\nPlease restart SmartStretch to apply all translations.",
    "Einstellungen gespeichert.": "Settings saved.",

    # --- 10 Workflow Steps (STEP_INFO) ---
    "1. Dateien laden": "1. Load Files",
    "Draco-SHO-Datei, einzelnen Dualband-Stack (HO) oder zwei getrennte Stacks (SO + HO) öffnen.":
        "Open a Draco SHO file, single dualband/RGB stack (HO), or two separate stacks (SO + HO).",
    "2. Zuschnitt & Ausrichtung": "2. Crop & Orientation",
    "Stacking-Ränder per Hybrid Auto-Crop, Prozentwert oder freiem Rahmen entfernen und drehen.":
        "Remove stacking borders via Hybrid Auto-Crop, percentage or free crop, and rotate/flip.",
    "3. Hintergrundabzug": "3. Background Extraction",
    "Gradienten mit integriertem AutoGradientRemoval oder optional GraXpert entfernen.":
        "Remove gradients with built-in AutoGradientRemoval or optional GraXpert.",
    "4. Dekonvolution (BlurX)": "4. Deconvolution (BlurX)",
    "Lineare Schärfung für runde Sterne und feine Nebelstrukturen.":
        "Linear sharpening for round stars and fine nebula details.",
    "5. Rauschreduzierung (NoiseX)": "5. Denoising (NoiseX)",
    "Lineare Entrauschung vor dem Entsternen und Strecken.":
        "Linear noise reduction before star removal and stretching.",
    "6. Sternentfernung (linear)": "6. Star Removal (Linear)",
    "StarXTerminator auf linearen Daten – sichert echte lineare Sterne für Schritt 9.":
        "StarXTerminator on linear data – preserves true linear stars for Step 9.",
    "7. Strecken (HDR, Galerie & HMS)": "7. Stretch (HDR, Gallery & HMS)",
    "Optional Kern zähmen (HDR), 6er Stretch-Vergleich oder manuelles Feintuning mit VeraLux HMS & SAS.":
        "Optional linear core HDR, 6-tile stretch comparison or manual tuning with VeraLux HMS & SAS.",
    "8. Farbe, Paletten & Feinschliff": "8. Color, Palettes & Polish",
    "Paletten-Tuner, stapelbarer Feinschliff, VeraLux Curves, Revela sowie BlurX & NoiseX.":
        "Palette tuner, stackable polish tools, VeraLux Curves, Revela, plus BlurX & NoiseX.",
    "9. Sterne einsetzen (StarComposer)": "9. Recombine Stars (StarComposer)",
    "VeraLux StarComposer v2.1.1 setzt die echten linearen Sterne zurück.":
        "VeraLux StarComposer v2.1.1 blends the true linear stars back in.",
    "10. Export & Feinzuschnitt": "10. Export & Final Crop",
    "Letzter Bildausschnitt, finaler BlurX-Schliff und Export als TIFF, FITS, PNG oder JPEG.":
        "Final framing crop, optional final BlurX pass, and export to TIFF, FITS, PNG or JPEG.",

    # --- Page 1: Load ---
    "Eingabedateien": "Input Files",
    "FITS-Datei öffnen (Draco SHO oder Dualband / OSC)": "Open FITS File (Draco SHO or Dualband / OSC)",
    "Zwei getrennte Stacks öffnen (SO + HO → SHO)": "Open Two Separate Stacks (SO + HO → SHO)",
    "Noch keine Datei geladen.": "No file loaded yet.",

    # --- Page 2: Crop & Orientation ---
    "Hybrid Auto-Crop (Kontur + LIR + Rauschen)": "Hybrid Auto-Crop (Contour + LIR + Noise)",
    "Rausch-Feinschnitt (Dithering-Ränder entfernen)": "Noise edge refinement (remove dithering borders)",
    "Rausch-Toleranz:": "Noise Tolerance:",
    "Sicherheitsrand (px):": "Safety Margin (px):",
    "Auto-Crop erkennen": "Detect Auto-Crop",
    "↺ Standard": "↺ Default",
    "Freier Zuschnitt": "Free Crop",
    "✂ Rahmen direkt im Bild aufziehen": "✂ Draw crop box on image",
    "Links:": "Left:",
    "Oben:": "Top:",
    "Rechts:": "Right:",
    "Unten:": "Bottom:",
    "✔ Zuschnitt anwenden": "✔ Apply Crop",
    "Seitenverhältnis": "Aspect Ratio",
    "Ausrichtung": "Orientation",
    "⇄ Spiegeln H": "⇄ Flip H",
    "⇅ Spiegeln V": "⇅ Flip V",
    "↻ 90° rechts": "↻ 90° CW",
    "↺ 90° links": "↺ 90° CCW",

    # --- Page 3: Gradient & Linear Balance ---
    "AutoGradientRemoval (integriert)": "AutoGradientRemoval (built-in)",
    "Scale (glatter →):": "Scale (smoother →):",
    "Strukturschutz (Nebel schützen)": "Structure protection (protect nebulae)",
    "Schutz-Schwelle:": "Protect Threshold:",
    "Schutz-Stärke:": "Protect Amount:",
    "Polynom-Vorstufe (starke Gradienten)": "Polynomial pre-pass (strong gradients)",
    "Modus:": "Mode:",
    "▶ Ausführen": "▶ Run",
    "Hintergrundmodell anzeigen": "Show Background Model",
    "Korrigiertes Bild anzeigen": "Show Corrected Image",
    "Lineare Farbbalance (vor dem Stretch)": "Linear Color Balance (before stretch)",
    "Hintergrund linear neutralisieren": "Neutralize Linear Background",
    "Weißabgleich auf Sterne (nur Breitband / RGB)": "Star White Balance (Broadband / RGB only)",
    "• Hintergrund neutralisieren: für Dualband / Schmalband (HO / SHO).\n"
    "• Weißabgleich auf Sterne: nur bei Breitband-RGB (Galaxien, Reflexionsnebel) sinnvoll – bei Dualband nicht nötig.":
        "• Neutralize background: ideal for Dualband / Narrowband (HO / SHO).\n"
        "• Star white balance: for Broadband RGB (galaxies, reflection nebulae) only – not needed for Dualband.",
    "Alternative: GraXpert (extern)": "Alternative: GraXpert (external)",
    "Korrektur:": "Correction:",
    "GraXpert starten": "Run GraXpert",

    # --- Page 4 & 5: BlurX & NoiseX ---
    "BlurXTerminator – Voreinstellungen": "BlurXTerminator – Presets",
    "Standard (Sterne 0.50 · Nebel 0.50 · Auto-PSF)": "Standard (Stars 0.50 · Non-stellar 0.50 · Auto-PSF)",
    "Sanft (0.25 / 0.30)": "Gentle (0.25 / 0.30)",
    "Kräftig (0.65 / 0.75)": "Strong (0.65 / 0.75)",
    "Benutzerdefiniert": "Custom",
    "Automatische PSF": "Automatic PSF",
    "Sterne schärfen:": "Sharpen Stars:",
    "Sternhalos (− / +):": "Star Halos (− / +):",
    "Nicht-Sterne:": "Non-Stellar:",
    "PSF-Durchmesser:": "PSF Diameter:",
    "Zusatz-Flags:": "Extra Flags:",
    "▶ BlurX starten": "▶ Run BlurX",
    "NoiseXTerminator – Voreinstellungen": "NoiseXTerminator – Presets",
    "Standard (Denoise 0.80)": "Standard (Denoise 0.80)",
    "Sanft (0.60)": "Gentle (0.60)",
    "Kräftig (0.90)": "Strong (0.90)",
    "Detail (falls unterstützt):": "Detail (if supported):",
    "▶ NoiseX starten": "▶ Run NoiseX",
    "Verfügbare NXT-Flags im Protokoll anzeigen": "Show available NXT flags in log",

    # --- Page 6: Linear StarX ---
    "Lineare Sternentfernung": "Linear Star Removal",
    "StarXTerminator läuft auf den <b>linearen 32-Bit-Daten</b> (vor dem Strecken).<br><br>"
    "• Der sternlose Nebel wird sauber getrennt gestreckt.<br>"
    "• Die echten linearen Sterne (<code>linear − sternlos</code>) werden automatisch für Schritt 9 gesichert.":
        "StarXTerminator runs on the <b>linear 32-bit data</b> (before stretching).<br><br>"
        "• The starless nebula is stretched cleanly on its own.<br>"
        "• True linear stars (<code>linear − starless</code>) are saved automatically for Step 9.",
    "Optionale sxt-Flags": "Optional sxt flags",
    "▶ StarXTerminator (linear) starten": "▶ Run StarXTerminator (Linear)",
    "Noch keine linearen Sterne extrahiert.": "No linear stars extracted yet.",
    "✔ Lineare Sterne bereit für Schritt 9.": "✔ Linear stars ready for Step 9.",

    # --- Page 7: Stretch (HDR, Gallery, HMS, SAS) ---
    "Kern zähmen (HDR vor dem Stretch)": "Tame Core (Linear HDR before Stretch)",
    "Live-Vorschau Kern-Zähmung (vor Stretch)": "Live preview Core HDR (before stretch)",
    "Kern-Zähmung (%):": "Core Taming (%):",
    "Anteil des Kerns (%):": "Core Area (%):",
    "Detail-Erhalt im Kern:": "Core Detail Preservation:",
    "Für helle Kerne (Orionnebel, Galaxien): holt Lichter vor dem Stretch herunter.":
        "For bright cores (Orion Nebula, galaxies): compresses highlights before stretching.",
    "Kein stark überstrahlter Kern erkannt (Kontrast moderat).":
        "No strongly blown-out core detected (moderate contrast).",
    "Kern-Dynamik: <b>{r_orig:.1f}×</b> → komprimiert auf <b>{r_target:.1f}×</b>":
        "Core dynamic range: <b>{r_orig:.1f}×</b> → compressed to <b>{r_target:.1f}×</b>",
    "✔ Kern zähmen anwenden": "✔ Apply Core HDR",
    "Visuelle 6er Stretch-Auswahl (empfohlen)": "Visual 6-Tile Stretch Comparison (recommended)",
    "⊞ 6er Stretch-Vergleich öffnen (HMS & Statistical)": "⊞ Open 6-Tile Stretch Comparison (HMS & Statistical)",
    "Zeigt 6 Varianten nebeneinander – oben im Vergleichsfenster umschaltbar zwischen VeraLux HMS und Statistical Stretch (SAS).":
        "Shows 6 variants side-by-side – switch between VeraLux HMS and Statistical Stretch (SAS) in the top bar.",
    "Live-Vorschau aktiv (Leertaste = Vorher)": "Live preview active (Space = Before)",
    "Sensor-Profil:": "Sensor Profile:",
    "Ziel-Hintergrund:": "Target Background:",
    "Adaptive Anchor (empfohlen)": "Adaptive Anchor (recommended)",
    "⚡ Optimalen Log D berechnen": "⚡ Auto-Calculate Optimal Log D",
    "Lichter-Konvergenz:": "Highlight Convergence:",
    "Farbstrategie: Ausgewogen (0)": "Color Strategy: Balanced (0)",
    "Farbstrategie: {txt}": "Color Strategy: {txt}",
    "Rauschen dämpfen (Shadow {val:.1f})": "Suppress Noise (Shadow {val:.1f})",
    "Lichter schonen (Grip {val:.2f})": "Protect Highlights (Grip {val:.2f})",
    "Ausgewogen (0)": "Balanced (0)",
    "✔ HMS Stretch anwenden": "✔ Apply HMS Stretch",
    "Ziel-Median:": "Target Median:",
    "Schwarzpunkt (σ):": "Blackpoint (σ):",
    "Kein Schwarzpunkt-Clipping": "No Blackpoint Clipping",
    "Farbkanäle verbunden (Linked)": "Linked Color Channels",
    "Luminance-Only Blend (farbtreu)": "Luminance-Only Blend (color-accurate)",
    "Luma-Anteil:": "Luma Blend:",
    "Luma-Profil:": "Luma Profile:",
    "HDR Highlight Compress (Kernschutz)": "HDR Highlight Compress (core protection)",
    "HDR Stärke:": "HDR Amount:",
    "Curves Stärke:": "Curves Boost:",
    "✔ Statistical Stretch anwenden": "✔ Apply Statistical Stretch",

    # --- Stretch Gallery & Presets ---
    "Berechne…": "Rendering…",
    "Stretch-Vergleich:": "Stretch Comparison:",
    "✕ Zurück zur Einzelansicht": "✕ Back to Single View",
    "HMS Sanft (Dunkel)": "HMS Gentle (Dark)",
    "Dunkler Himmel (0.09), weicher Kern (b=11), max. Reserven": "Dark sky (0.09), soft core (b=11), max headroom",
    "HMS Ausgewogen": "HMS Balanced",
    "Goldene Mitte (Bg 0.14, b=8) – perfekte Basis für Schritt 8": "Sweet spot (Bg 0.14, b=8) – ideal base for Step 8",
    "HMS Tief + Kernschutz": "HMS Deep + Core Guard",
    "Helle Ausläufer (Bg 0.19), starker Lichter-Schutz (b=13)": "Bright faint dust (Bg 0.19), strong highlight guard (b=13)",
    "HMS Kontrast": "HMS Contrast",
    "Rauschgedämpfter Himmel (Shadow Conv), satte Filamente": "Noise-damped sky (Shadow Conv), punchy filaments",
    "HMS Sehr tief": "HMS Very Deep",
    "Maximale Sichtbarkeit schwächster Nebel-Ausläufer (Bg 0.25)": "Maximum visibility of faintest outer nebulae (Bg 0.25)",
    "HMS Scientific (Pur)": "HMS Scientific (Pure)",
    "Unverfälschter mathematischer VeraLux-Stretch (Exp 0.85)": "Unaltered mathematical VeraLux stretch (Exp 0.85)",
    "SAS Ausgewogen": "SAS Balanced",
    "Target 0.24, Luma-Blend 0.60, weiches HDR (0.20)": "Target 0.24, Luma-Blend 0.60, gentle HDR (0.20)",
    "SAS Sanft (Dunkel)": "SAS Gentle (Dark)",
    "Dunkler Himmel (0.17), σ 5.2, Luma-Blend 0.65": "Dark sky (0.17), σ 5.2, Luma-Blend 0.65",
    "SAS HDR (Kernschutz)": "SAS HDR (Core Guard)",
    "Target 0.26, starkes HDR (0.55, Knee 0.45) für helle Kerne": "Target 0.26, strong HDR (0.55, Knee 0.45) for bright cores",
    "SAS Tief + Curves": "SAS Deep + Curves",
    "Target 0.30, Curves +0.20, HDR 0.30 – holt Ausläufer hervor": "Target 0.30, Curves +0.20, HDR 0.30 – brings out faint dust",
    "SAS Unlinked (Neutral)": "SAS Unlinked (Neutral)",
    "Target 0.24, Kanäle getrennt (neutraler Hintergrund)": "Target 0.24, unlinked channels (neutral background)",
    "SAS Luma 100% (Farbtreu)": "SAS Luma 100% (True Color)",
    "Target 0.24, Luma-Blend 1.00 – max. lineare Stern-/Nebelfarben": "Target 0.24, Luma-Blend 1.00 – max linear star/nebula colors",

    # --- Page 8: Polish, Palettes, Curves, Revela, RC ---
    "Paletten": "Palettes",
    "Feinschliff": "Polish",
    "Kurven": "Curves",
    "Live-Vorschau aktiv": "Live preview active",
    "Dualband → Hubble (Weich)": "Dualband → Hubble (Soft)",
    "Grün-Mischmodus:": "Green Blend Mode:",
    "Mischanteil:": "Blend Amount:",
    "OIII-Anhebung:": "OIII Boost:",
    "SII-Anhebung:": "SII Boost:",
    "SCNR (Grün):": "SCNR (Green):",
    "Schattenpunkt:": "Shadow Point:",
    "Lichter dämpfen:": "Highlight Roll-off:",
    "Helligkeit:": "Brightness:",
    "Luminanz:": "Lightness:",
    "✔ Palette anwenden": "✔ Apply Palette",
    "Hintergrund && Balance": "Background && Balance",
    "Hintergrund neutralisieren": "Neutralize Background",
    "Grünrauschen (SCNR)": "Remove Green (SCNR)",
    "Himmel abdunkeln": "Darken Sky",
    "Himmel aufhellen": "Brighten Sky",
    "Farbe && Struktur (stapelbar)": "Color && Detail (stackable)",
    "Stärke:": "Strength:",
    "Stärke auf Standard (0,20)": "Reset strength to default (0.20)",
    "Maskierte Sättigung": "Masked Saturation",
    "Lokaler Kontrast": "Local Contrast",
    "Farbverschiebungen (stapelbar)": "Color Shifts (stackable)",
    "Gold- && Kupfertöne (Gelb → Kupfer)": "Gold && Copper Tones (Yellow → Copper)",
    "OIII-Betonung (Blau → Türkis)": "OIII Accent (Blue → Teal)",
    "Kontrast && Farb-Tiefe": "Contrast && Color Depth",
    "Wärmere Farbbalance": "Warmer Balance",
    "Kühlere Farbbalance": "Cooler Balance",
    "Luminanz-Range": "Luminance Range",
    "Maske zeigen": "Show Mask",
    "✔ Kurven anwenden": "✔ Apply Curves",
    "Linksklick: Punkt setzen / ziehen\nRechtsklick: Punkt löschen\nKlick ins Vorschaubild: Pipette zeigt exakten Tonwert":
        "Left-click: add / drag point\nRight-click: delete point\nClick preview image: eyedropper shows exact tone",
    "VeraLux Revela v1.0.2 (Wavelet-Details)": "VeraLux Revela v1.0.2 (Wavelet Details)",
    "Textur (Mikro-Kontrast):": "Texture (Micro-Contrast):",
    "Struktur (3D-Volumen):": "Structure (3D Volume):",
    "Schutz (Noise Gate && Sterne)": "Protection (Noise Gate && Stars)",
    "Schutzmaske anzeigen (Weiß = aktiv, Schwarz = geschützt)": "Show protection mask (White = active, Black = protected)",
    "Sterne isolieren (keine dunklen Ringe)": "Isolate stars (prevent dark rings)",
    "Tipp: Maske einschalten und Shadow Authority so einstellen, bis der Hintergrund schwarz bleibt.":
        "Tip: Enable mask preview and adjust Shadow Authority until the sky background stays black.",
    "✔ Revela anwenden": "✔ Apply Revela",
    "NoiseXTerminator (Nach-Entrauschen)": "NoiseXTerminator (Post-Denoise)",
    "Sanft (0.40)": "Gentle (0.40)",
    "Mittel (0.65)": "Medium (0.65)",
    "▶ NoiseX mit Reglerwerten starten": "▶ Run NoiseX with Sliders",
    "BlurXTerminator (Nebel-Nachschärfung)": "BlurXTerminator (Nebula Sharpening)",
    "Nicht-Sterne schärfen:": "Sharpen Non-Stellar:",
    "▶ BlurX auf Nebel anwenden": "▶ Run BlurX on Nebula",

    # --- Page 9: StarComposer ---
    "Ansicht:": "View:",
    "Final (Nebel + Sterne)": "Final (Nebula + Stars)",
    "Nur Sterne": "Stars Only",
    "Nur Sternlos": "Starless Only",
    "Sternfarben:": "Star Color:",
    "PSCM Sättigung:": "PSCM Saturation:",
    "Stern-Intensität (Log D):": "Star Intensity (Log D):",
    "Profil-Härte (b):": "Profile Hardness (b):",
    "Stern-Reduktion:": "Star Reduction:",
    "Mischmodus:": "Blend Mode:",
    "Externes Sternlos…": "External Starless…",
    "Lineare Sterne…": "Linear Stars…",

    # --- Page 10: Export ---
    "Feinzuschnitt vor dem Export": "Final Crop before Export",
    "✂ Freien Zuschnitt im Bild aufziehen": "✂ Draw free crop on image",
    "✔ Auswahl anwenden": "✔ Apply Selection",
    "✕ Verwerfen": "✕ Clear",
    "Letzter Schliff (BlurXTerminator)": "Final Touch (BlurXTerminator)",
    "Nebel / Detail:": "Nebula / Detail:",
    "Sanft": "Gentle",
    "▶ Mit Reglern anwenden": "▶ Apply with Sliders",
    "Fertiges Bild speichern": "Save Final Image",
    "Einzel-Ebenen speichern": "Save Individual Layers",
    "Sternlose Version speichern (16-Bit TIFF)…": "Save Starless Version (16-bit TIFF)…",
    "Nur gestretchte Sterne speichern (16-Bit TIFF)…": "Save Stretched Stars Only (16-bit TIFF)…",
    "Projekt abschließen": "Finish Project",
    "🔄 Neues Bild bearbeiten (Startzustand)": "🔄 Start New Image (Reset Workspace)",

    # --- Dialogs & Warnings (main.py) ---
    "Zuschnitt noch nicht angewendet": "Crop Not Applied Yet",
    "Du hast einen Zuschnitt ausgewählt (Links {l}, Oben {t}, Rechts {r}, Unten {b} px), "
    "aber noch nicht auf <b>„✔ Zuschnitt/Auswahl anwenden“</b> geklickt.<br><br>"
    "Möchtest du den Zuschnitt jetzt noch anwenden?":
        "You have selected a crop (Left {l}, Top {t}, Right {r}, Bottom {b} px), "
        "but haven't clicked <b>\"✔ Apply Crop / Selection\"</b> yet.<br><br>"
        "Would you like to apply the crop now?",
    "✔ Jetzt anwenden && weiter": "✔ Apply Now && Continue",
    "Ohne Zuschnitt weiter": "Continue Without Crop",
    "Abbrechen": "Cancel",
    "Wechsel zu {step}": "Switch to {step}",
    "Du springst zurück zu <b>{step}</b>.<br><br>"
    "Aktueller Stand: <b>#{cur_idx} ({cur_lbl})</b><br>"
    "Stand bei Schritt {step_num}: <b>#{tgt_idx} ({tgt_lbl})</b><br><br>"
    "Möchtest du dein aktuelles Bild behalten oder auf diesen früheren Stand zurückrollen?":
        "You are jumping back to <b>{step}</b>.<br><br>"
        "Current state: <b>#{cur_idx} ({cur_lbl})</b><br>"
        "State at Step {step_num}: <b>#{tgt_idx} ({tgt_lbl})</b><br><br>"
        "Do you want to keep your current image or roll back to this earlier state?",
    "Aktuelles Bild behalten": "Keep Current Image",
    "Auf Stand #{idx} zurückrollen": "Roll Back to State #{idx}",
    "Fehler": "Error",
    "Fehler beim Laden": "Loading Error",
    "Hinweis": "Notice",
    "Neues Bild bearbeiten": "Start New Image",
    "Aktuelles Projekt schließen und in den Startzustand zurückkehren?\n"
    "(Stelle sicher, dass du dein fertiges Bild vorher gespeichert hast.)":
        "Close current project and reset workspace?\n"
        "(Make sure you have saved your finished image first.)",
    "Bild ist schon gestreckt": "Image Already Stretched",
    "StarX sollte idealerweise linear vor Schritt 7 laufen. Trotzdem ausführen?":
        "StarX should ideally run linearly before Step 7. Run anyway?",
    "Kern zähmen (HDR) wirkt am besten vor dem Stretch auf linearen Daten. Trotzdem anwenden?":
        "Core HDR works best on linear data before stretching. Apply anyway?",
    "Das Bild wurde bereits gestreckt. Nochmal den 6er Stretch-Vergleich öffnen?":
        "The image is already stretched. Open the 6-tile stretch comparison again?",
    "Kern-Zähmung mit einbeziehen?": "Include Core HDR?",
    "Die Live-Vorschau für „Kern zähmen (HDR)“ ist aktiv, aber noch nicht einzeln angewendet.\n\n"
    "Soll die Kern-Zähmung im 6er Stretch-Vergleich und beim anschließenden Anwenden direkt mit eingerechnet werden?":
        "Live preview for \"Tame Core (HDR)\" is active but not yet applied.\n\n"
        "Should Core HDR be included in the 6-tile comparison and applied automatically before stretching?",
    "Aktive Kern-Zähmung mit anwenden?": "Apply Active Core HDR?",
    "Die Live-Vorschau für „Kern zähmen (HDR)“ ist noch aktiv.\n\n"
    "Soll die Kern-Zähmung vor dem Stretch in voller Auflösung mit angewendet werden?":
        "Live preview for \"Tame Core (HDR)\" is still active.\n\n"
        "Should Core HDR be applied at full resolution before stretching?",
    "Keine separaten linearen Sterne vorhanden (evtl. schon durch Final BlurX eingebacken).":
        "No separate linear stars available (possibly already merged by Final BlurX).",
    "FITS-Datei öffnen": "Open FITS File",
    "1/2: SO-Stack wählen": "1/2: Select SO Stack",
    "2/2: HO-Stack wählen": "2/2: Select HO Stack",
    "Sternloses Bild wählen": "Select Starless Image",
    "Lineare Sterne (FITS) wählen": "Select Linear Stars (FITS)",
    "Bild speichern": "Save Image",
    "Noch kein Stretch angewendet": "No Stretch Applied Yet",
    "Dein Bild ist noch <b>linear (ungestreckt)</b>.<br><br>"
    "Schritt 8 (Farbe, Paletten, Kurven &amp; Feinschliff) ist für gestreckte Bilder gedacht – "
    "auf linearen Daten reagieren Kurven sonst fast nur auf sehr helle Kerne.<br><br>"
    "Möchtest du erst in Schritt 7 strecken oder trotzdem fortfahren?":
        "Your image is still <b>linear (unstretched)</b>.<br><br>"
        "Step 8 (Color, Palettes, Curves &amp; Polish) is designed for stretched images – "
        "on linear data, curves will mostly affect only very bright cores.<br><br>"
        "Would you like to stretch in Step 7 first, or continue anyway?",
    "← Erst in Schritt 7 strecken": "← Stretch in Step 7 First",
    "Trotzdem weiter": "Continue Anyway",

    # --- v0.6: Cosmic Clarity AI4, GraXpert Denoise & StarNet++ v2 ---
    "4. Schärfen (BlurX / Cosmic Clarity)": "4. Sharpening (BlurX / Cosmic Clarity)",
    "Lineare Schärfung mit BlurXTerminator oder kostenlosem Cosmic Clarity AI4.":
        "Linear sharpening with BlurXTerminator or free Cosmic Clarity AI4.",
    "5. Entrauschen (NoiseX / CC / GraXpert)": "5. Denoising (NoiseX / CC / GraXpert)",
    "Lineare Entrauschung mit NoiseXTerminator, Cosmic Clarity AI4 oder GraXpert AI.":
        "Linear noise reduction with NoiseXTerminator, Cosmic Clarity AI4, or GraXpert AI.",
    "StarXTerminator oder StarNet++ v2 auf linearen Daten – sichert echte lineare Sterne für Schritt 9.":
        "StarXTerminator or StarNet++ v2 on linear data – preserves true linear stars for Step 9.",
    "z. B. %LOCALAPPDATA%\\siril\\cosmic_clarity": "e.g. %LOCALAPPDATA%\\siril\\cosmic_clarity",
    "Cosmic Clarity Modelle (Ordner):": "Cosmic Clarity Models (Folder):",
    "Cosmic Clarity GPU-Beschleunigung nutzen (CUDA / DirectML)":
        "Use GPU acceleration for Cosmic Clarity (CUDA / DirectML)",
    "Ordner…": "Folder…",
    "Modell-Ordner wählen": "Select Models Directory",
    "Auto-PSF erkennen (empfohlen)": "Auto-detect PSF (recommended)",
    "PSF-Radius (1–8):": "PSF Radius (1–8):",
    "Farbkanäle getrennt schärfen (R/G/B)": "Sharpen color channels separately (R/G/B)",
    "Pre-Stretch erzwingen (lineare Daten)": "Force pre-stretch (linear / dark data)",
    "▶ Cosmic Clarity Sharpen starten": "▶ Run Cosmic Clarity Sharpen",
    "⬇ AI4-Modelle herunterladen (~2.4 GB)": "⬇ Download AI4 Models (~2.4 GB)",
    "Luma-Stärke:": "Luma Strength:",
    "Farb-Stärke:": "Color Strength:",
    "Lite (schneller, weniger VRAM)": "Lite (faster, less VRAM)",
    "Modell-Variante:": "Model Variant:",
    "▶ Cosmic Clarity Denoise starten": "▶ Run Cosmic Clarity Denoise",
    "GraXpert AI Denoise (extern, Free)": "GraXpert AI Denoise (external, Free)",
    "Denoise-Stärke:": "Denoise Strength:",
    "Sanft (0.45)": "Gentle (0.45)",
    "Kräftig (0.85)": "Strong (0.85)",
    "▶ GraXpert Denoise mit Regler starten": "▶ Run GraXpert Denoise with Slider",
    "Lineare Sternentfernung (StarXTerminator)": "Linear Star Removal (StarXTerminator)",
    "Lineare Sternentfernung (StarNet++ v2, Free)": "Linear Star Removal (StarNet++ v2, Free)",
    "Nutzt <b>starnet++.exe</b> mit automatischem, exakt umkehrbarem MTF Pre-Stretch &amp; Unstretch.<br><br>"
    "• Ergebnis bleibt vollständig <b>linear</b> für Schritt 7.<br>"
    "• Echte lineare Sterne (<code>linear − sternlos</code>) werden automatisch für Schritt 9 gesichert.":
        "Uses <b>starnet++.exe</b> with automatic, exactly invertible MTF pre-stretch &amp; unstretch.<br><br>"
        "• Result stays fully <b>linear</b> for Step 7.<br>"
        "• True linear stars (<code>linear − starless</code>) are saved automatically for Step 9.",
    "▶ StarNet++ v2 (linear) starten": "▶ Run StarNet++ v2 (Linear)",
    "⚠ onnxruntime fehlt (pip install onnxruntime-directml)": "⚠ onnxruntime missing (pip install onnxruntime-directml)",
    "⚠ Sharpen-Modelle fehlen – Ordner in ⚙ wählen oder herunterladen":
        "⚠ Sharpen models missing – set folder in ⚙ Settings or download",
    "⚠ Denoise-Modelle fehlen – Ordner in ⚙ wählen oder herunterladen":
        "⚠ Denoise models missing – set folder in ⚙ Settings or download",
    "Cosmic Clarity AI4 Modelle herunterladen": "Download Cosmic Clarity AI4 Models",
    "Möchtest du das Cosmic-Clarity-AI4-Archiv (~2.4 GB von HuggingFace) herunterladen und die Sharpen-/Denoise-Modelle hier installieren?\n\n{path}\n\n"
    "(Tipp: Falls du Cosmic Clarity bereits in Siril nutzt, kannst du den Ordner einfach direkt in ⚙ Einstellungen auswählen!)":
        "Download the Cosmic Clarity AI4 archive (~2.4 GB from HuggingFace) and install the Sharpen/Denoise ONNX models to:\n\n{path}\n\n"
        "(Tip: If you already use Cosmic Clarity in Siril, simply pick that existing folder in ⚙ Settings!)",
    "{n} ONNX-Modelle erfolgreich installiert!": "{n} ONNX models installed successfully!",
    "Cosmic Clarity AI4 Denoise (Nach-Entrauschen)": "Cosmic Clarity AI4 Denoise (Post-Denoise)",
    "▶ Cosmic Clarity Denoise anwenden": "▶ Apply Cosmic Clarity Denoise",
    "GraXpert AI Denoise (extern)": "GraXpert AI Denoise (external)",
    "▶ GraXpert Denoise anwenden": "▶ Apply GraXpert Denoise",
    "Cosmic Clarity AI4 Sharpen (Nebel-Nachschärfung)": "Cosmic Clarity AI4 Sharpen (Nebula Sharpening)",
    "▶ Cosmic Clarity auf Nebel anwenden": "▶ Apply Cosmic Clarity to Nebula",
    "Letzter Schliff (Schärfen)": "Final Touch (Sharpening)",

    # --- History Browser, Quick-Save & TIFF Load ---
    "Verlauf (History-Browser)": "History Browser",
    "Alle gespeicherten Stände (Doppelklick zum Springen):": "All saved states (double-click to jump):",
    "Gestreckt": "Stretched",
    "AKTUELL": "CURRENT",
    "Vorschau…": "Preview…",
    "Hinweis: Beim Springen bleibt der restliche Verlauf erhalten, bis ein neuer Schritt ausgeführt wird.":
        "Note: Jumping preserves the remaining history until a new step is executed.",
    "💾 Diesen Stand speichern…": "💾 Save This State…",
    "✔ Zu diesem Stand springen": "✔ Jump to This State",
    "Schließen": "Close",
    "Lineare Sterne": "Linear Stars",
    "Schritt": "Step",
    "Vorschau nicht verfügbar": "Preview unavailable",
    "FITS- / TIFF-Datei öffnen (Draco SHO, Dualband / RGB)": "Open FITS / TIFF File (Draco SHO, Dualband / RGB)",
    "Zwei getrennte Stacks öffnen (FITS / TIFF: SO + HO → SHO)": "Open Two Separate Stacks (FITS / TIFF: SO + HO → SHO)",
    "FITS- / TIFF-Datei öffnen": "Open FITS / TIFF File",
    "📜 Verlauf": "📜 History",
    "History-Browser öffnen (zu jedem Stand springen oder speichern)": "Open History Browser (jump to or export any state)",
    "💾 Speichern": "💾 Save",
    "Aktuellen Bildstand sofort speichern (FITS / TIFF / PNG / JPEG)": "Save current image state (FITS / TIFF / PNG / JPEG)",
    "Stand speichern": "Save State",

    # --- Interactive Crop & Free Rotation ---
    "Freier Zuschnitt & Rotation": "Free Crop & Rotation",
    "Frei": "Free",
    "Verhältnis-Sperre:": "Aspect Lock:",
    "Drehwinkel auf 0° zurücksetzen": "Reset rotation angle to 0°",
    "Drehwinkel (°):": "Rotation (°):",
    "Ecken/Kanten ziehen ändert die Größe, innen verschiebt, knapp außerhalb dreht das Bild live.":
        "Drag corners/edges to resize, drag inside to move, drag just outside to rotate live.",
    "Feinzuschnitt & Rotation vor dem Export": "Final Crop & Rotation before Export",

    # --- v0.8: Arcsinh / Two-Point Deep / GHS ---
    "⊞ 6er Stretch-Vergleich öffnen (HMS & Arcsinh / GHS)": "⊞ Open 6-Tile Stretch Comparison (HMS & Arcsinh / GHS)",
    "Zeigt 6 Varianten nebeneinander – oben im Vergleichsfenster umschaltbar zwischen VeraLux HMS und Arcsinh / Deep / GHS.":
        "Shows 6 variants side-by-side – switch between VeraLux HMS and Arcsinh / Deep / GHS in the top bar.",
    "Faktor:": "Factor:",
    "Form (b):": "Shape (b):",
    "Symmetry Point automatisch auf Himmel setzen": "Auto-set Symmetry Point to sky level",
    "✔ Arcsinh / GHS anwenden": "✔ Apply Arcsinh / GHS",
    "Arcsinh Sanft (150)": "Arcsinh Gentle (150)",
    "Zurückhaltend, volle Lichter- & Sternreserven": "Gentle stretch, full highlight & star headroom",
    "Arcsinh Normal (350)": "Arcsinh Normal (350)",
    "Ausgewogener Allrounder für Galaxien & Nebel": "Balanced all-rounder for galaxies & nebulae",
    "Arcsinh Kräftig (700)": "Arcsinh Strong (700)",
    "Holt schwache Ausläufer & Staub deutlich hoch": "Brings out faint dust and outer nebulae",
    "Two-Point Deep (Linked)": "Two-Point Deep (Linked)",
    "Himmel 0.13, p99 0.59 + Soft Shoulder – volle Farbtreue": "Sky 0.13, p99 0.59 + Soft Shoulder – full color preservation",
    "Two-Point Deep (Unlinked)": "Two-Point Deep (Unlinked)",
    "Himmel 0.13, p99 0.59 getrennt – neutraler Hintergrund": "Sky 0.13, p99 0.59 unlinked – neutral background",
    "GHS Kräftig (D=6.5, b=2.0)": "GHS Strong (D=6.5, b=2.0)",
    "Generalised Hyperbolic Stretch für lineare Daten": "Generalised Hyperbolic Stretch for linear data",

    # --- Survey Reference Gradient Correction (SRGC-Light) ---
    "Noch kein Bild geladen.": "No image loaded yet.",
    "Stärke (%):": "Strength (%):",
    "Polynom-Grad:": "Polynomial Degree:",
    "RBF-Verfeinerung (empfohlen)": "RBF Refinement (recommended)",
    "Hellste ausschließen (%):": "Exclude Brightest (%):",
    "Ideal für bildfüllende Nebel: vergleicht dein Bild per WCS mit echten Himmels-Surveys (NSNS/DSS2).":
        "Ideal for frame-filling nebulae: compares your image via WCS against real sky surveys (NSNS/DSS2).",
    "▶ SRGC starten": "▶ Run SRGC",
    "⚠ Kein WCS im FITS-Header – SRGC benötigt ein plate-solvetes FITS.":
        "⚠ No WCS in FITS header – SRGC requires a plate-solved FITS file.",
    "Vertikales Bildfeld (FOV) in Grad. 0 = automatisch aus Header/Blind-Solve.":
        "Vertical field of view (FOV) in degrees. 0 = automatic from header / blind solve.",

    # --- v0.9: Header Buttons, Tool Visibility & Updated Step Subtitles ---
    " Einstellungen": " Settings",
    " Über": " About",
    "Einstellungen (Sprache, sichtbare Tools, Pfade & Aufräumen)": "Settings (Language, Visible Tools, Paths & Cleanup)",
    "Allgemein": "General",
    "Angezeigte Tools im Workflow (ausblenden, was du nicht nutzt)": "Visible Tools in Workflow (hide what you don't use)",
    "Programmpfade & KI-Modelle": "Executable Paths & AI Models",
    "Gradienten mit integriertem AutoGradientRemoval, Survey (SRGC) oder optional GraXpert entfernen.":
        "Remove gradients with built-in AutoGradientRemoval, Survey (SRGC), or optional GraXpert.",
    "Optional Kern zähmen (HDR), 6er Stretch-Vergleich oder manuelles Feintuning mit VeraLux HMS, GHS & SAS.":
        "Optional linear core HDR, 6-tile stretch comparison or manual tuning with VeraLux HMS, GHS & SAS.",
    "Paletten-Tuner, stapelbarer Feinschliff, VeraLux Curves, Revela sowie KI-Schärfen/Entrauschen.":
        "Palette tuner, stackable polish tools, VeraLux Curves, Revela, plus AI sharpening/denoising.",
    "Letzter Bildausschnitt, finaler KI-Schliff und Export als TIFF, FITS, PNG oder JPEG.":
        "Final framing crop, optional final AI sharpening pass, and export to TIFF, FITS, PNG or JPEG.",
}

ABOUT_HTML_EN = """
<h2 style="color:#8f96ff; margin-bottom:2px;">SmartStretch {app_version}</h2>
<p style="color:#a6aac2; margin-top:0;">Linear Narrowband &amp; Dualband Astrophotography Workflow for Windows (Python / PySide6)</p>

<p><b>License:</b> This program is Free Software licensed under the
<b>GNU General Public License v3.0 or later (GPL-3.0-or-later)</b>.<br>
It is provided without any warranty. License text:
<a style="color:#8f96ff;" href="https://www.gnu.org/licenses/gpl-3.0.html">gnu.org/licenses/gpl-3.0.html</a></p>

<h3 style="color:#ffd978;">Included Algorithms &amp; Ported Scripts</h3>
<ul>
  <li><b>VeraLux Suite</b> (HyperMetric Stretch v1.5.2, Curves v1.0.1, Revela v1.0.2, StarComposer v2.1.1, Alchemy)<br>
      Author: <b>Riccardo Paterniti (2025)</b> · License: <b>GPL-3.0-or-later</b><br>
      <a style="color:#8f96ff;" href="https://gitlab.com/free-astro/siril-scripts">gitlab.com/free-astro/siril-scripts</a></li><br>
  <li><b>Cosmic Clarity AI4 Engine</b> (Sharpen &amp; Denoise ONNX inference, adapted from Cosmic Clarity AI4 for Siril)<br>
      Siril adaptation: <b>Adrian Knagg-Baugh (2026)</b> · Models &amp; design: <b>Franklin Marek / SetiAstro</b> · License: <b>GPL-3.0-or-later</b></li><br>
  <li><b>Statistical Stretch v3.1.3</b> (Seti Astro Port: Lower-Half MAD, Luma Blend &amp; HDR Highlight Compress)<br>
      Author: <b>Cyril Richard / Seti Astro (2026)</b> · License: <b>GPL-3.0-or-later</b></li><br>
  <li><b>Survey Reference Gradient Correction (SRGC-Light)</b> (HiPS sky-survey reference gradient modeling)<br>
      Derived from SetiAstro Suite Pro by <b>Franklin Marek / SetiAstro</b> · License: <b>GPL-3.0-or-later</b></li><br>
  <li><b>AutoGradientRemoval v1.1.0</b> (Multiscale background extraction with structure protection)<br>
      Author: <b>Cyril Richard (2026)</b> · License: <b>GPL-3.0-or-later</b></li><br>
  <li><b>AutoCrop v1.1</b> (Contour &amp; Largest-Interior-Rectangle approach for Hybrid AutoCrop)<br>
      Author: <b>Gottfried Rotter (2025)</b> · License: <b>MIT License</b></li><br>
  <li><b>Nebulist (DracoSHO)</b> (Draco multi-HDU detection, CIE L*a*b* LRGB, NarrowbandNormalization, PSCM &amp; rc-astro JSON porting)<br>
      Author: <b>Bernd Zweverink (2026)</b> · License: <b>GPL-3.0-or-later</b></li><br>
  <li><b>NarrowbandNormalization</b> (Palettes &amp; synthetic green, based on the published method)<br>
      Authors: <b>Bill Blanshan &amp; Mike Cranfield (Cosmic Photons)</b></li><br>
  <li><b>Planck Star Color Mapping (PSCM)</b> (Star color calibration method)<br>
      Author: <b>DrRaupach</b> · <a style="color:#8f96ff;" href="https://drraupach.github.io/PSCM/">drraupach.github.io/PSCM/</a></li>
</ul>

<h3 style="color:#ffd978;">External Tools (installed separately, no proprietary code included)</h3>
<ul>
  <li><b>BlurXTerminator, NoiseXTerminator, StarXTerminator (rc-astro CLI)</b> – Russell Croman / RC-Astro (commercial, separate license required)</li>
  <li><b>GraXpert</b> – Steffen Hirtle &amp; Contributors (GPL-3.0)</li>
  <li><b>StarNet++ v2 CLI</b> – Nikita Misiura (freeware, installed separately)</li>
</ul>

<h3 style="color:#ffd978;">Open-Source Libraries Used</h3>
<p style="color:#b8bcd4;">PySide6 / Qt (LGPL-3.0), NumPy, SciPy, Astropy, tifffile (BSD-3), OpenCV (Apache-2.0).</p>
"""