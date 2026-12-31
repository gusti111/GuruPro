"""Debug: verifikasi kartu kelas & perangkat masuk layout setelah injeksi dummy."""
import os
import sys
from datetime import datetime, timedelta, timezone

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from PySide6.QtWidgets import QApplication

app = QApplication(sys.argv)
from ui import theme
theme.apply(app)

from main import DashboardWindow

dw = DashboardWindow(user_data={"uid": "x", "nip": "30303030",
                                "nama_lengkap": "Gusty Faqikh",
                                "mapel": "Matematika"})
dw.show()

now = datetime.now(timezone.utc)
dw.kelas_ctrl.dataset_kelas = [
    {"id": "k1", "nama_kelas": "Kelas VII-A", "mata_pelajaran": "Matematika",
     "semester": "Ganjil", "jadwal": "Senin 07:30 - 09:00", "jumlah_siswa": 32},
    {"id": "k2", "nama_kelas": "Kelas VIII-B", "mata_pelajaran": "IPA Terpadu",
     "semester": "Genap", "jadwal": "Selasa 09:00 - 10:30", "jumlah_siswa": 30},
]

# Pantau apakah callback gagal menimpa data dummy
_orig_gagal = dw.kelas_ctrl._gagal_muat_kelas


def _spy_gagal(pesan):
    print(f">>> _gagal_muat_kelas DIPANGGIL: {pesan}")
    _orig_gagal(pesan)


dw.kelas_ctrl._gagal_muat_kelas = _spy_gagal

print(">>> sebelum refresh:", len(dw.kelas_ctrl.dataset_kelas))
dw.kelas_ctrl.refresh_tampilan()
app.processEvents()
lay = dw.main.scrollContentKelas.layout()
print(">>> layout count:", lay.count() if lay else None)
print(">>> lblTotalKelas:", dw.main.lblTotalKelas.text())
for i in range(lay.count() if lay else 0):
    w = lay.itemAt(i).widget()
    print(f">>>   item {i}: {type(w).__name__} obj={w.objectName()!r}")
print(">>> sesudah refresh:", len(dw.kelas_ctrl.dataset_kelas))
app.processEvents()
print(">>> setelah processEvents:", len(dw.kelas_ctrl.dataset_kelas),
      "| layout count:", dw.main.scrollContentKelas.layout().count())
print("DEBUG DONE")
app.quit()