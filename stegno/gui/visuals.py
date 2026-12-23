"""Hand-drawn icons, logo, hero banner and the changed-pixels map. No image files needed."""
import numpy as np
from PIL import Image
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush, QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF,
)
from PySide6.QtWidgets import QFrame

from stegno.gui import theme


def icon_pixmap(name: str, color: str, size: int = 48) -> QPixmap:
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size / 24, size / 24)
    p.setPen(QPen(QColor(color), 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    pt = lambda x, y: QPointF(x, y)
    line = lambda a, b: p.drawLine(pt(*a), pt(*b))

    if name == "home":
        p.drawPolyline(QPolygonF([pt(3, 11), pt(12, 3), pt(21, 11)]))
        p.drawPolyline(QPolygonF([pt(5.5, 10), pt(5.5, 20), pt(18.5, 20), pt(18.5, 10)]))
        p.drawPolyline(QPolygonF([pt(10, 20), pt(10, 14.5), pt(14, 14.5), pt(14, 20)]))
    elif name in ("lock", "unlock"):
        p.drawRoundedRect(QRectF(5, 11, 14, 10), 2.5, 2.5)
        if name == "lock":
            p.drawArc(QRectF(8, 4, 8, 8), 0, 180 * 16)
            line((8, 8), (8, 11))
            line((16, 8), (16, 11))
        else:
            p.drawArc(QRectF(8, 2, 8, 8), 0, 180 * 16)
            line((8, 6), (8, 11))
        p.setBrush(QBrush(QColor(color)))
        p.drawEllipse(pt(12, 16), 1.2, 1.2)
    elif name == "search":
        p.drawEllipse(pt(10.5, 10.5), 6.5, 6.5)
        line((15.5, 15.5), (21, 21))
    elif name == "clock":
        p.drawEllipse(pt(12, 12), 9, 9)
        p.drawPolyline(QPolygonF([pt(12, 7), pt(12, 12), pt(16, 14)]))
    elif name in ("shield", "shieldcheck"):
        path = QPainterPath()
        path.moveTo(12, 3)
        path.lineTo(20, 6)
        path.lineTo(20, 12)
        path.cubicTo(20, 17, 16, 20, 12, 21.5)
        path.cubicTo(8, 20, 4, 17, 4, 12)
        path.lineTo(4, 6)
        path.closeSubpath()
        p.drawPath(path)
        if name == "shieldcheck":
            p.drawPolyline(QPolygonF([pt(8.5, 12), pt(11, 14.5), pt(15.5, 9.5)]))
    elif name == "gear":
        p.drawEllipse(pt(12, 12), 3, 3)
        p.drawEllipse(pt(12, 12), 6.5, 6.5)
        import math
        for k in range(8):
            a = k * math.pi / 4
            line((12 + 6.5 * math.cos(a), 12 + 6.5 * math.sin(a)), (12 + 9.5 * math.cos(a), 12 + 9.5 * math.sin(a)))
    elif name == "info":
        p.drawEllipse(pt(12, 12), 9, 9)
        line((12, 11), (12, 17))
        p.setBrush(QBrush(QColor(color)))
        p.drawEllipse(pt(12, 7.8), 1.1, 1.1)
    elif name == "check":
        p.drawEllipse(pt(12, 12), 9, 9)
        p.drawPolyline(QPolygonF([pt(7.8, 12.3), pt(10.8, 15.2), pt(16.3, 9.2)]))
    elif name == "cross":
        p.drawEllipse(pt(12, 12), 9, 9)
        line((9, 9), (15, 15))
        line((15, 9), (9, 15))
    elif name in ("eye", "eyeoff"):
        path = QPainterPath()
        path.moveTo(2, 12)
        path.cubicTo(6, 5, 18, 5, 22, 12)
        path.cubicTo(18, 19, 6, 19, 2, 12)
        p.drawPath(path)
        p.drawEllipse(pt(12, 12), 3.2, 3.2)
        if name == "eyeoff":
            line((4, 20), (20, 4))
    elif name == "list":
        line((5, 7), (19, 7))
        line((5, 12), (19, 12))
        line((5, 17), (14, 17))
    p.end()
    return pm


def logo_pixmap(size: int = 46) -> QPixmap:
    t = theme.current()
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    g = QLinearGradient(0, 0, size, size)
    g.setColorAt(0, QColor(t["accent"]))
    g.setColorAt(1, QColor(t["accent2"]))
    p.setBrush(QBrush(g))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(QRectF(0, 0, size, size), size * 0.3, size * 0.3)
    p.end()
    glyph = icon_pixmap("lock", "#FFFFFF", int(size * 0.62))
    out = QPainter(pm)
    out.drawPixmap(int(size * 0.19), int(size * 0.19), glyph)
    out.end()
    return pm


class Hero(QFrame):
    """Gradient banner with a pixel-grid picture: a few cells glow = the hidden bits."""

    def paintEvent(self, _event):
        t = theme.current()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect())
        clip = QPainterPath()
        clip.addRoundedRect(r, 20, 20)
        p.setClipPath(clip)
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        g.setColorAt(0, QColor(t["hero_a"]))
        g.setColorAt(1, QColor(t["hero_b"]))
        p.fillRect(r, g)
        cell, gap, cols, rows = 24, 5, 9, 6
        x0 = r.right() - cols * (cell + gap) - 34
        y0 = r.center().y() - rows * (cell + gap) / 2
        seed = 20261218
        p.setPen(Qt.NoPen)
        for row in range(rows):
            for col in range(cols):
                seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
                rect = QRectF(x0 + col * (cell + gap), y0 + row * (cell + gap), cell, cell)
                if seed % 9 == 0:
                    glow = QColor(255, 255, 255, 255)
                    p.setBrush(QColor(255, 255, 255, 60))
                    p.drawRoundedRect(rect.adjusted(-4, -4, 4, 4), 9, 9)
                    p.setBrush(glow)
                else:
                    p.setBrush(QColor(255, 255, 255, 25 + seed % 55))
                p.drawRoundedRect(rect, 6, 6)
        p.end()


def diff_pixmap(cover_path: str, stego_path: str, w: int = 246, h: int = 156):
    """Map of the pixels that really changed. Returns (pixmap, changed_values, total_values)."""
    a = np.array(Image.open(cover_path).convert("RGB"))
    b = np.array(Image.open(stego_path).convert("RGB"))
    changed = a != b
    n, total = int(changed.sum()), int(changed.size)
    mask = changed.any(axis=2)
    H, W = mask.shape
    block = max(1, int(np.ceil(max(W / w, H / h))))
    ph, pw = -(-H // block) * block, -(-W // block) * block
    padded = np.zeros((ph, pw), bool)
    padded[:H, :W] = mask
    pooled = padded.reshape(ph // block, block, pw // block, block).max(axis=(1, 3))
    dil = pooled.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            dil |= np.roll(np.roll(pooled, dy, 0), dx, 1)
    t = theme.current()
    bg, fg = QColor(t["dark"]), QColor(t["accent2"])
    img = np.empty((*dil.shape, 3), np.uint8)
    img[:] = (bg.red(), bg.green(), bg.blue())
    img[dil] = (fg.red(), fg.green(), fg.blue())
    qimg = QImage(img.data, img.shape[1], img.shape[0], img.shape[1] * 3, QImage.Format_RGB888).copy()
    return QPixmap.fromImage(qimg).scaled(w, h, Qt.KeepAspectRatio, Qt.FastTransformation), n, total
