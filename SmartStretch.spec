# -*- mode: python ; coding: utf-8 -*-
# SmartStretch — PyInstaller Build Specification (--onedir, Windows)
# SPDX-License-Identifier: GPL-3.0-or-later

from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, copy_metadata

ROOT = Path(SPECPATH).resolve()
ICON_PATH = ROOT / "assets" / "smartstretch.ico"

# --- Dynamische Bibliotheken (ONNX Runtime / DirectML DLLs fuer GPU-Beschleunigung) ---
binaries = []
try:
    binaries += collect_dynamic_libs("onnxruntime")
except Exception:
    pass

# --- Datendateien (Astropy ohne Test-Ordner + optionales App-Icon) ---
datas = []
if ICON_PATH.is_file():
    datas.append((str(ICON_PATH), "assets"))

for src, dst in collect_data_files("astropy"):
    parts = Path(src).parts
    if "tests" not in parts and "test" not in parts:
        datas.append((src, dst))

for pkg in ("astropy", "packaging"):
    try:
        datas += copy_metadata(pkg)
    except Exception:
        pass

# --- Explizite Hidden Imports (da main.py schwere Module nach dem Splashscreen lädt) ---
hiddenimports = [
    # Eigene SmartStretch-Module (core / gui / utils)
    "core.arcsinh_stretch_engine",
    "core.astro_core",
    "core.autocrop_engine",
    "core.cosmic_clarity_engine",
    "core.external_tools",
    "core.gradient_engine",
    "core.revela_engine",
    "core.srgc_engine",
    "core.stat_stretch_engine",
    "core.veralux_engines",
    "gui.curves_widget",
    "gui.history_dialog",
    "gui.image_viewer",
    "gui.main_window",
    "gui.stretch_gallery",
    "gui.stretch_polish_actions",
    "gui.ui_pages",
    "gui.ui_widgets",
    "gui.workflow_actions",
    "utils.history_manager",
    "utils.i18n",
    "utils.i18n_en",
    "utils.logger_setup",
    # Wissenschaftliche & Bild-Bibliotheken
    "cv2",
    "tifffile",
    "onnxruntime",
    "astropy.io.fits",
    "astropy.io.fits.hdu",
    "astropy.io.fits.hdu.compressed",
    "astropy.utils.iers",
    "astropy.tests.runner",
    "astropy_healpix",
    "astropy_healpix._core",
    "erfa",
    "scipy.interpolate",
    "scipy.interpolate._fitpack2",
    "scipy.interpolate._rbfinterp",
    "scipy.special",
    "scipy.special._cdflib",
    "scipy.special._ufuncs",
    "scipy.special._ufuncs_cxx",
    "scipy.linalg.cython_blas",
    "scipy.linalg.cython_lapack",
]

# --- Ungenutzte Riesen-Pakete ausschließen (spart hunderte MB & Build-Zeit) ---
excludes = [
    "tkinter",
    "_tkinter",
    "PyQt5",
    "PyQt6",
    "wx",
    "matplotlib",
    "pandas",
    "IPython",
    "jupyter",
    "notebook",
    "pytest",
    "sphinx",
    "bokeh",
    "dask",
    "sympy",
    "sklearn",
    "torch",
    "tensorflow",
    "pyarrow",
    "cryptography",
    "h5py",
    "lxml",
    "bs4",
    "html5lib",
    "asdf",
    "fsspec",
    "boto3",
    "botocore",
    "scipy.tests",
    "numpy.tests",
    # Ungenutzte PySide6-Module (SmartStretch nutzt nur QtCore, QtGui, QtWidgets)
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebEngineQuick",
    "PySide6.QtWebChannel",
    "PySide6.Qt3DCore",
    "PySide6.Qt3DRender",
    "PySide6.Qt3DInput",
    "PySide6.Qt3DLogic",
    "PySide6.Qt3DAnimation",
    "PySide6.Qt3DExtras",
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "PySide6.QtQuick",
    "PySide6.QtQuickWidgets",
    "PySide6.QtQuick3D",
    "PySide6.QtQml",
    "PySide6.QtSql",
    "PySide6.QtBluetooth",
    "PySide6.QtNfc",
    "PySide6.QtPositioning",
    "PySide6.QtLocation",
    "PySide6.QtSensors",
    "PySide6.QtSerialPort",
    "PySide6.QtCharts",
    "PySide6.QtDataVisualization",
    "PySide6.QtGraphs",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "PySide6.QtDesigner",
    "PySide6.QtHelp",
    "PySide6.QtTest",
    "PySide6.QtRemoteObjects",
    "PySide6.QtScxml",
    "PySide6.QtStateMachine",
    "PySide6.QtTextToSpeech",
    "PySide6.QtSpatialAudio",
    "PySide6.QtHttpServer",
    "PySide6.QtWebSockets",
]

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=0,
)

# Ungenutzte riesige Qt6-DLLs ausfiltern, falls ein PySide6-Hook sie trotzdem einsammelt
_DROP_QT_PREFIXES = (
    "qt6webengine",
    "qt6quick",
    "qt6qml",
    "qt63d",
    "qt6multimedia",
    "qt6pdf",
    "qt6charts",
    "qt6designer",
    "qt6datavisualization",
    "qt6graphs",
    "qt6spatialaudio",
    "qt6virtualkeyboard",
)
a.binaries = [
    b for b in a.binaries
    if not any(Path(b[0]).name.lower().startswith(pref) for pref in _DROP_QT_PREFIXES)
]

# Grosse Astropy-Testdaten (FITS/CSV) aus a.datas entfernen (astropy.tests.runner.py bleibt im PYZ erhalten!)
a.datas = [
    d for d in a.datas
    if not ("astropy" in Path(d[0]).parts and "tests" in Path(d[0]).parts)
]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="SmartStretch",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,          # UPX aus: vermeidet Windows-Defender-Fehlalarme & DLL-Probleme
    console=False,      # Kein Konsolenfenster (Logs laufen im Live-Protokoll & smartstretch.log)
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ICON_PATH) if ICON_PATH.is_file() else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="SmartStretch",
)