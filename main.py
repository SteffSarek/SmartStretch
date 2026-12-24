# SmartStretch — Application Entry Point
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations
from pathlib import Path
import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from gui.ui_widgets import APP_VERSION, STYLESHEET, NebulaSplash
from utils.i18n import get_lang, init_lang, t
from utils.logger_setup import setup_logging


def _resource_path(rel_path: str) -> Path:
    """Löst Ressourcenpfade sowohl im Dev-Modus als auch in der PyInstaller-.exe auf."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / rel_path


def main() -> None:
    logger, log_queue, log_path = setup_logging()
    init_lang()
    logger.info("SmartStretch %s started (lang=%s, log=%s)", APP_VERSION, get_lang(), log_path)

    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("SmartStretch.App")
        except Exception:
            pass

    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLESHEET)

    icon_path = _resource_path("assets/smartstretch.ico")
    if icon_path.is_file():
        app.setWindowIcon(QIcon(str(icon_path)))

    splash = NebulaSplash()
    splash.show()
    app.processEvents()

    splash.set_progress(25, t("Lade NumPy & OpenCV…"))
    import numpy, cv2  # noqa: F401

    splash.set_progress(55, t("Lade FITS- & TIFF-Engine (Astropy)…"))
    import core.astro_core  # noqa: F401

    splash.set_progress(82, t("Starte Oberfläche…"))
    from gui.main_window import MainWindow

    win = MainWindow(logger, log_queue, log_path)
    splash.set_progress(100, t("Bereit!"))
    win.showMaximized()
    splash.close()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()