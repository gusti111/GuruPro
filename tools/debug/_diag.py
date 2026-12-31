import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

app = QApplication(sys.argv)
from ui import theme
theme.apply(app)

from shiboken6 import isValid

from main import DashboardWindow

dw = DashboardWindow(user_data={"uid": "x", "nip": "1",
                                "nama_lengkap": "Gusty", "mapel": "M"})
dw.resize(1440, 900)
dw.show()


def periksa():
    print("== LABEL YANG DITULIS CONTROLLER ==")
    for nama in ("lblAngkaHadir", "lblAngkaTugas", "lblKelasAktif",
                 "lblSiswaVal", "lblJudulJadwal", "lblIsiJadwal",
                 "lblIsiInfo", "lblJudulInfo", "lblKetHadir", "lblKetTugas",
                 "lblHeroMeta"):
        w = getattr(dw, nama, None)
        if w is None:
            print(f"  {nama}: TIDAK ADA (attr)")
        else:
            ok = isValid(w)
            print(f"  {nama}: {'ALIVE' if ok else 'DELETED!'} "
                  f"({type(w).__name__})")

    print("== WIDGET TIPIS VISIBLE DI pageDashboard (lebar<12) ==")
    pg = dw.pageDashboard

    def walk(w, depth=0):
        for c in w.children():
            if hasattr(c, "isVisible") and c.isVisible():
                g = c.geometry()
                if 0 < g.width() < 12 and g.height() > 40:
                    print(f"  {' '*depth}{type(c).__name__} "
                          f"'{c.objectName()}' {g.x()},{g.y()} "
                          f"{g.width()}x{g.height()}")
            walk(c, depth + 1)

    walk(pg)
    print("== SELESAI ==")
    app.quit()


QTimer.singleShot(1200, periksa)
app.exec()
