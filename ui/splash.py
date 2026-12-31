"""
Splash screen animasi GuruPro -- "KNOWLEDGE IN MOTION".

Urutan (~3.2 detik, klik untuk lewati):
  1. Latar slate gelap fade-in + grid titik akademik subtle.
  2. Mark buku terbuka terbentuk perlahan.
  3. Simbol akademik (A B C ∑ π √ x² f(x)) muncul di tepi.
  4. Simbol melayang menuju pusat.
  5. Wordmark GURU PRO + tagline muncul.
  6. Hairline progress bawah.

Dirender penuh via QPainter pada QWidget frameless: ringan dan stabil.
"""

import math
import random
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

_DURASI_MS = 3200
_FPS = 30
_SIMBOL = ["A", "B", "C", "∑", "π", "√", "x²", "f(x)"]


class SplashOverlay(QWidget):

    def __init__(self, on_selesai=None):
        super().__init__(None,
                         Qt.WindowType.FramelessWindowHint |
                         Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setCursor(Qt.CursorShape.PointingHandCursor)  # klik = skip

        self._on_selesai = on_selesai
        self._progress = 0.0
        self._mulai = 0.0
        self._rng = random.Random(20260824)

        n = len(_SIMBOL)
        self._simbol = []
        for i, teks in enumerate(_SIMBOL):
            sudut = math.tau * (i / n) - math.pi / 2
            self._simbol.append({
                "teks": teks,
                "sudut": sudut,
                "size": self._rng.uniform(15, 23),
                "offset": self._rng.uniform(-10, 10),
            })

        self._timer = QTimer(self)
        self._timer.setInterval(int(1000 / _FPS))
        self._timer.timeout.connect(self._tick)

    # -------------------------------------------------- lifecycle
    def start(self):
        self.showMaximized()
        self._mulai = time.monotonic()
        self._timer.start()

    def _tick(self):
        elapsed = (time.monotonic() - self._mulai) * 1000.0
        self._progress = min(1.0, elapsed / _DURASI_MS)
        self.update()
        if self._progress >= 1.0:
            self._timer.stop()
            QTimer.singleShot(350, self._selesai)

    def mousePressEvent(self, event):
        self._timer.stop()
        self._selesai()

    def _selesai(self):
        cb = self._on_selesai
        self.close()
        if cb:
            cb()

    # -------------------------------------------------- painting
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        pr = self.ease(self._progress)

        # 1. Background fade-in
        alpha_bg = min(1.0, pr / 0.25)
        p.fillRect(self.rect(), QColor(15, 23, 42, int(255 * alpha_bg)))

        cx, cy = w / 2, h / 2 - 20

        # Grid titik subtle
        p.setPen(QPen(QColor(148, 163, 184, int(26 * alpha_bg)), 1))
        step = 46
        for gx in range(step // 2, w, step):
            for gy in range(step // 2, h, step):
                p.drawPoint(gx, gy)

        # 2. Simbol akademik: fade di tepi (0.32-0.55), drift ke pusat (0.55-0.95)
        simbol_a = self.seg(pr, 0.32, 0.55)
        drift = self.seg(pr, 0.55, 0.95)
        for s in self._simbol:
            a = int(200 * simbol_a)
            if a <= 4:
                continue
            rr = 1.0 - 0.62 * drift
            jarak = min(w, h) * 0.36 * rr
            sx = cx + math.cos(s["sudut"]) * jarak
            sy = cy + math.sin(s["sudut"]) * jarak + s["offset"]
            if drift < 0.98:
                warna = QColor(96, 165, 250, a)
            else:
                warna = QColor(96, 165, 250, int(120 * (1.0 - drift)))
            p.setPen(QPen(warna))
            f = QFont("Segoe UI", int(s["size"]))
            p.setFont(f)
            p.drawText(QPointF(sx, sy), s["teks"])

        # 3. Mark buku terbuka (0.05-0.45)
        mark_a = self.seg(pr, 0.05, 0.45)
        if mark_a > 0:
            ukuran = 92 + 8 * math.sin(min(1.0, pr) * math.pi)
            bw, bh = ukuran * 1.5, ukuran
            path = QPainterPath()
            path.moveTo(cx, cy + bh * 0.28)
            path.cubicTo(cx - bw * 0.45, cy - bh * 0.10,
                         cx - bw * 0.22, cy - bh * 0.52, cx, cy - bh * 0.02)
            path.cubicTo(cx + bw * 0.22, cy - bh * 0.52,
                         cx + bw * 0.45, cy - bh * 0.10,
                         cx, cy + bh * 0.28)
            p.setPen(QPen(QColor(59, 130, 246, int(255 * mark_a)), 3))
            p.setBrush(QColor(37, 99, 235, int(46 * mark_a)))
            p.drawPath(path)
            p.setPen(QPen(QColor(147, 197, 253, int(230 * mark_a)), 2.4))
            p.drawLine(QPointF(cx, cy - bh * 0.02),
                       QPointF(cx, cy + bh * 0.28))

        # 4. Wordmark + tagline (0.60-0.85)
        teks_a = self.seg(pr, 0.60, 0.85)
        if teks_a > 0:
            y0 = h * 0.70
            p.setPen(QColor(248, 250, 252, int(255 * teks_a)))
            f = QFont("Segoe UI", 30)
            f.setBold(True)
            f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 5.0)
            p.setFont(f)
            p.drawText(QRectF(0, y0, w, 48),
                       Qt.AlignmentFlag.AlignCenter, "GURU PRO")
            p.setPen(QColor(148, 163, 184, int(220 * teks_a)))
            f2 = QFont("Segoe UI", 11)
            f2.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 2.0)
            p.setFont(f2)
            p.drawText(QRectF(0, y0 + 50, w, 24),
                       Qt.AlignmentFlag.AlignCenter,
                       "Smart Academic Management")

        # 5. Hairline progress bawah
        bar_w = w * 0.30
        bx = (w - bar_w) / 2
        by = h - 46
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(51, 65, 85))
        p.drawRoundedRect(QRectF(bx, by, bar_w, 3), 1.5, 1.5)
        p.setBrush(QColor(59, 130, 246))
        p.drawRoundedRect(QRectF(bx, by, bar_w * pr, 3), 1.5, 1.5)

        # Hint skip
        p.setPen(QPen(QColor(100, 116, 139, 150)))
        f3 = QFont("Segoe UI", 9)
        p.setFont(f3)
        p.drawText(QRectF(0, h - 26, w, 18),
                   Qt.AlignmentFlag.AlignCenter, "klik untuk melewati")

        p.end()

    # -------------------------------------------------- util easing
    @staticmethod
    def ease(t: float) -> float:
        """OutCubic."""
        t = max(0.0, min(1.0, t))
        return 1 - (1 - t) ** 3

    @staticmethod
    def seg(t: float, mulai: float, akhir: float) -> float:
        """Progres 0..1 dalam sub-segmen [mulai, akhir] dari t global."""
        if akhir <= mulai:
            return 1.0
        return max(0.0, min(1.0, (t - mulai) / (akhir - mulai)))


def tampilkan(on_selesai=None) -> "SplashOverlay":
    """Buat & mulai splash; panggil sebelum login disiapkan."""
    sp = SplashOverlay(on_selesai)
    sp.start()
    return sp
