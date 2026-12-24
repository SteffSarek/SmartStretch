# SmartStretch — Undo/Redo History Manager (FITS Snapshots + Cleanup)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import shutil
from typing import List, Optional, Tuple
import numpy as np

from core.astro_core import AstroImage, read_fits, resize_proxy, write_fits
from utils.logger_setup import get_logger


@dataclass
class HistoryEntry:
    label: str
    step_idx: int
    ho_path: Path
    so_path: Optional[Path]
    stars_path: Optional[Path]
    stars_ver: int
    lines_paths: Optional[Tuple[Path, Path, Path]]
    lines_ver: int
    is_stretched: bool


class HistoryManager:
    """Verwaltet schrittweise FITS-Snapshots auf Platte für schnelles Undo & Redo."""

    def __init__(self):
        self.entries: List[HistoryEntry] = []
        self.index: int = -1
        self._counter: int = 0

    def clear(self) -> None:
        self.entries.clear()
        self.index = -1

    @property
    def can_undo(self) -> bool:
        return self.index > 0

    @property
    def can_redo(self) -> bool:
        return self.index + 1 < len(self.entries)

    @property
    def current(self) -> Optional[HistoryEntry]:
        return self.entries[self.index] if 0 <= self.index < len(self.entries) else None

    @property
    def next_redo(self) -> Optional[HistoryEntry]:
        return self.entries[self.index + 1] if self.can_redo else None

    def push(self, work_dir: Path, label: str, step_idx: int,
             ho: AstroImage, so: Optional[AstroImage],
             stars: Optional[AstroImage], stars_ver: int,
             lines: Optional[Tuple[np.ndarray, np.ndarray, np.ndarray]], lines_ver: int,
             is_stretched: bool) -> HistoryEntry:
        hist_dir = work_dir / "history"
        hist_dir.mkdir(parents=True, exist_ok=True)
        self._counter += 1
        sid = f"h_{self._counter:04d}"

        ho_p = hist_dir / f"{sid}_ho.fits"
        write_fits(ho, ho_p, [f"SmartStretch: {label}"])

        so_p = None
        if so is not None:
            so_p = hist_dir / f"{sid}_so.fits"
            write_fits(so, so_p)

        prev = self.current
        stars_p = None
        if stars is not None:
            if prev and prev.stars_path and prev.stars_ver == stars_ver:
                stars_p = prev.stars_path
            else:
                stars_p = hist_dir / f"{sid}_stars.fits"
                write_fits(stars, stars_p)

        lines_p = None
        if lines is not None:
            if prev and prev.lines_paths and prev.lines_ver == lines_ver:
                lines_p = prev.lines_paths
            else:
                S, H, O = lines
                pS, pH, pO = hist_dir / f"{sid}_S.fits", hist_dir / f"{sid}_H.fits", hist_dir / f"{sid}_O.fits"
                write_fits(AstroImage(data=S[None], header=ho.header), pS)
                write_fits(AstroImage(data=H[None], header=ho.header), pH)
                write_fits(AstroImage(data=O[None], header=ho.header), pO)
                lines_p = (pS, pH, pO)

        entry = HistoryEntry(label, step_idx, ho_p, so_p, stars_p, stars_ver, lines_p, lines_ver, is_stretched)
        self.entries = self.entries[: self.index + 1]
        self.entries.append(entry)
        self.index = len(self.entries) - 1
        return entry

    def load_entry(self, idx: int, proxy_side: int):
        entry = self.entries[idx]
        self.index = idx
        ho = read_fits(entry.ho_path)
        so = read_fits(entry.so_path) if (entry.so_path and entry.so_path.exists()) else None
        stars = read_fits(entry.stars_path) if (entry.stars_path and entry.stars_path.exists()) else None
        lines = None
        if entry.lines_paths and all(p.exists() for p in entry.lines_paths):
            lines = tuple(read_fits(p).data[0] for p in entry.lines_paths)
        prev_disp = resize_proxy(read_fits(self.entries[idx - 1].ho_path), proxy_side) if idx > 0 else None
        return entry, ho, so, stars, lines, prev_disp


def cleanup_work_dir(work_dir: Optional[Path]) -> bool:
    """Löscht sicher den temporären SmartStretch_work-Ordner (Undo-Snapshots & CLI-Tempdaten)."""
    if work_dir is None or work_dir.name != "SmartStretch_work" or not work_dir.exists():
        return False
    logger = get_logger()
    try:
        shutil.rmtree(work_dir)
        logger.info("Arbeitsordner aufgeräumt: %s", work_dir)
        return True
    except OSError:
        logger.exception("Arbeitsordner konnte nicht vollständig gelöscht werden: %s", work_dir)
        return False