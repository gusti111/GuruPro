import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

OUT = open("_diag2_out.txt", "w", encoding="utf-8")


def log(m):
    OUT.write(m + "\n")
    OUT.flush()


app = QApplication(sys.argv)
from ui import theme
theme.set_dark(app, False)
theme.apply(app)

from main import DashboardWindow

dw = DashboardWindow(user_data={"uid": "x", "nip": "1",
                                "nama_lengkap": "Gusty", "mapel": "M"})
dw.resize(1440, 900)
dw.show()


def periksa():
    log("== WIDGET TIPIS VISIBLE (1<=w<=14, h>50) ==")

    def walk(w, path):
        from PySide6.QtWidgets import QWidget as _QW
        for c in w.children():
            if not isinstance(c, _QW):
                continue
            p = f"{path}/{c.objectName() or type(c).__name__}"
            if c.isVisible():
                g = c.geometry()
                if 1 <= g.width() <= 14 and g.height() > 50:
                    log(f"  {p} -> {type(c).__name__} "
                        f"{g.x()},{g.y()} {g.width()}x{g.height()}")
            walk(c, p)

    walk(dw, "win")

    log("== BINDING NILAI ==")
    for nama in ("lblAngkaHadir", "lblAngkaTugas", "lblSiswaVal",
                 "lblKelasAktif"):
        w = getattr(dw, nama, None)
        par = w.parent().objectName() if w is not None and w.parent() else "-"
        txt = w.text() if w is not None else "-"
        log(f"  {nama}: parent={par} text='{txt}'")

    dw.grab().save("_shot_light.png")
    log("SHOT LIGHT SAVED")
    log("DONE")
    OUT.close()
    app.quit()


QTimer.singleShot(1200, periksa)
app.exec()
