# SmartStretch — Generates multi-resolution Windows icon (assets/smartstretch.ico)
# Matching the NebulaSplash emblem, using only PySide6 + Python stdlib.
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations
from pathlib import Path
import struct
import sys

from PySide6.QtCore import QBuffer, QIODevice, QPointF, Qt
from PySide6.QtGui import (
    QColor, QGuiApplication, QImage, QPainter, QPainterPath, QPen, QRadialGradient,
)

ICON_SIZES = (16, 24, 32, 48, 64, 128, 256)


def _render_icon_png(size: int) -> bytes:
    """Rendert das SmartStretch-Logo als PNG-Bytes in der gewünschten Größe."""
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(Qt.transparent)

    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)

    s = float(size)
    cx = cy = s / 2.0
    rad = s * 0.44

    # Äußerer Nebel-Glow (violett → blau → transparent)
    glow = QRadialGradient(cx, cy, rad * 1.12)
    glow.setColorAt(0.0, QColor(140, 115, 255, 235))
    glow.setColorAt(0.58, QColor(52, 130, 215, 165))
    glow.setColorAt(1.0, QColor(22, 24, 34, 0))
    p.setBrush(glow)
    p.setPen(Qt.NoPen)
    p.drawEllipse(QPointF(cx, cy), rad * 1.12, rad * 1.12)

    # Dunkler Kern mit leuchtendem Ring
    ring_w = max(1.0, s * 0.045)
    p.setBrush(QColor(20, 23, 36))
    p.setPen(QPen(QColor(138, 148, 255), ring_w))
    p.drawEllipse(QPointF(cx, cy), rad * 0.78, rad * 0.78)

    # 4-strahliger goldener Astro-Stern (identisch zum NebulaSplash)
    dirs = [
        (1.0, 0.0), (0.707, 0.707), (0.0, 1.0), (-0.707, 0.707),
        (-1.0, 0.0), (-0.707, -0.707), (0.0, -1.0), (0.707, -0.707),
    ]
    r_long = rad * 0.50
    r_short = rad * 0.14
    star = QPainterPath()
    for idx, (dx, dy) in enumerate(dirs):
        rr = r_long if idx % 2 == 0 else r_short
        pt = QPointF(cx + rr * dx, cy + rr * dy)
        if idx == 0:
            star.moveTo(pt)
        else:
            star.lineTo(pt)
    star.closeSubpath()

    p.setBrush(QColor(255, 225, 135))
    p.setPen(Qt.NoPen)
    p.drawPath(star)
    p.end()

    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())


def build_ico(out_path: Path) -> None:
    """Packt alle PNG-Größen in eine standardkonforme Windows-.ico-Datei."""
    frames = [(sz, _render_icon_png(sz)) for sz in ICON_SIZES]
    out_path.parent.mkdir(parents=True, exist_ok=True)

    header = struct.pack("<HHH", 0, 1, len(frames))
    offset = 6 + 16 * len(frames)
    entries = []
    blobs = []

    for sz, png_bytes in frames:
        w_byte = 0 if sz >= 256 else sz
        h_byte = 0 if sz >= 256 else sz
        entries.append(struct.pack("<BBBBHHII", w_byte, h_byte, 0, 0, 1, 32, len(png_bytes), offset))
        blobs.append(png_bytes)
        offset += len(png_bytes)

    out_path.write_bytes(header + b"".join(entries) + b"".join(blobs))


def main() -> None:
    _app = QGuiApplication(sys.argv)
    target = Path(__file__).resolve().parent / "assets" / "smartstretch.ico"
    build_ico(target)
    print(f"Icon erstellt: {target}")


if __name__ == "__main__":
    main()