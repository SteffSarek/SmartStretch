# SmartStretch — Thread-sicheres Logging (GUI-Queue + rotierende .log-Datei)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import queue
import sys
from typing import Optional

from PySide6.QtCore import QObject, QTimer
from PySide6.QtWidgets import QPlainTextEdit


LOG_NAME = "smartstretch"
LOG_FORMAT = "[%(asctime)s] [%(levelname)s] %(message)s"
LOG_DATEFMT = "%H:%M:%S"


def _resolve_log_file() -> Path:
    """Bestimmt einen beschreibbaren Pfad für smartstretch.log (PyInstaller-sicher)."""
    candidates = []
    if getattr(sys, "frozen", False):
        candidates.append(Path(sys.executable).resolve().parent / "smartstretch.log")
    else:
        candidates.append(Path(__file__).resolve().parent / "smartstretch.log")
    candidates.append(Path.home() / ".smartstretch" / "smartstretch.log")

    for p in candidates:
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            with open(p, "a", encoding="utf-8"):
                pass
            return p
        except OSError:
            continue
    return Path("smartstretch.log")


class QueueLogHandler(logging.Handler):
    """Thread-sicherer Handler, der Log-Einträge in eine Queue für den GUI-Thread legt."""

    def __init__(self, log_queue: "queue.Queue[str]"):
        super().__init__()
        self._queue = log_queue

    def emit(self, record: logging.LogRecord) -> None:
        try:
            msg = self.format(record)
            self._queue.put_nowait(msg)
        except Exception:
            self.handleError(record)


class GuiLogBridge(QObject):
    """Pollt die Log-Queue regelmäßig im GUI-Thread und schreibt mit Auto-Scroll ins Protokollfenster."""

    def __init__(self, text_edit: QPlainTextEdit, log_queue: "queue.Queue[str]", parent=None):
        super().__init__(parent)
        self._edit = text_edit
        self._queue = log_queue
        self._edit.setMaximumBlockCount(1500)

        self._timer = QTimer(self)
        self._timer.setInterval(80)
        self._timer.timeout.connect(self.flush)
        self._timer.start()

    def flush(self) -> None:
        lines = []
        while True:
            try:
                lines.append(self._queue.get_nowait())
            except queue.Empty:
                break
        if not lines:
            return
        self._edit.appendPlainText("\n".join(lines))
        sb = self._edit.verticalScrollBar()
        if sb is not None:
            sb.setValue(sb.maximum())

    def stop(self) -> None:
        self._timer.stop()
        self.flush()


_LOG_QUEUE: "queue.Queue[str]" = queue.Queue()
_LOG_PATH: Optional[Path] = None


def setup_logging(level: int = logging.INFO) -> tuple[logging.Logger, "queue.Queue[str]", Optional[Path]]:
    """Initialisiert Datei- & Queue-Logging einmalig und gibt (logger, log_queue, log_path) zurück."""
    global _LOG_PATH
    logger = logging.getLogger(LOG_NAME)
    logger.setLevel(level)
    logger.propagate = False

    if not logger.handlers:
        fmt = logging.Formatter(LOG_FORMAT, datefmt=LOG_DATEFMT)

        q_handler = QueueLogHandler(_LOG_QUEUE)
        q_handler.setLevel(level)
        q_handler.setFormatter(fmt)
        logger.addHandler(q_handler)

        _LOG_PATH = _resolve_log_file()
        try:
            f_handler = RotatingFileHandler(
                _LOG_PATH, maxBytes=2 * 1024 * 1024, backupCount=2, encoding="utf-8"
            )
            f_handler.setLevel(logging.DEBUG)
            f_handler.setFormatter(fmt)
            logger.addHandler(f_handler)
        except OSError:
            pass

    return logger, _LOG_QUEUE, _LOG_PATH


def get_logger() -> logging.Logger:
    return logging.getLogger(LOG_NAME)