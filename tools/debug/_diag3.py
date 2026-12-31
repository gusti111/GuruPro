import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

OUT = open("_diag3_out.txt", "w", encoding="utf-8")


def log(m):
    OUT.write(m + "\n")
    OUT.flush()


app = QApplication(sys.argv)
from ui import theme
theme.apply(app)

from main import DashboardWindow

dw = DashboardWindow(user_data={"uid": "x", "nip": "1",
                                "nama_lengkap": "Gusty", "mapel": "M"})
dw.resize(1440, 900)
dw.show()


def periksa():
    img = dw.grab().toImage()
    log(f"UKURAN: {img.width()}x{img.height()}")

    # Pindai kolom kiri area konten (x 270..320) cari piksel 'biru primary'
    def biru(c):
        r, g, b = c.red(), c.green(), c.blue()
        return b > 120 and b > r + 40 and 30 < g < 160

    for x in range(265, 325):
        runy = []
        mulai = None
        for y in range(60, img.height() - 10):
            if biru(img.pixelColor(x, y)):
                if mulai is None:
                    mulai = y
            else:
                if mulai is not None and y - mulai > 60:
                    runy.append((mulai, y))
                mulai = None
        if mulai is not None:
            runy.append((mulai, img.height() - 10))
        for a, b_ in runy:
            c = img.pixelColor(x, (a + b_) // 2)
            log(f"BAR BIRU: x={x} y={a}..{b_} warna={c.name()}")

    log("SELESAI")
    OUT.close()
    app.quit()


QTimer.singleShot(1200, periksa)
app.exec()
