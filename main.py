from controllers.perangkat_controller import PerangkatController
from controllers.pengaturan_controller import PengaturanController
from controllers.mengajar_controller import MengajarController
from controllers.laporan_controller import LaporanController
from controllers.kelas_controller import KelasController
from controllers.jadwal_controller import JadwalController
from controllers.dashboard_controller import DashboardController
from ui import theme
from ui import splash as splash_mod
from ui.activity import add as activity_add, latest as activity_latest
from ui.icons import icon as app_icon, pixmap as app_icon_pixmap
from ui.toast import toast
from backend import database
import os
import re
import sys
import threading
import time
from urllib.parse import urlparse

import requests
from config import BASE_URL
from PySide6.QtCore import (QFile, QIODevice, QEasingCurve,
                            QPropertyAnimation, QSize, Qt, QTimer)
from PySide6.QtGui import QIcon
from PySide6.QtUiTools import QUiLoader
from PySide6.QtWidgets import (
    QApplication,
    QAbstractItemView,
    QButtonGroup,
    QComboBox,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QGridLayout,
    QMenuBar,
    QMessageBox,
    QMenu,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

JUDUL_HALAMAN = {
    0: "Dashboard",
    1: "Kelas",
    2: "Jadwal",
    3: "Absensi",
    4: "Laporan",
    5: "Perangkat",
    6: "Pengaturan",
}

# --- SETUP PATH & IMPORT MODULE ---
sys.path.append(os.path.dirname(os.path.abspath(__file__)))


# ==========================================================
# AUTO-START BACKEND LOKAL (IN-PROCESS)
# ==========================================================
def _is_backend_ready(url: str, timeout: float = 1.5) -> bool:
    """Cek apakah backend API sudah merespons (status apa pun = server hidup)."""
    try:
        requests.get(f"{url}/users/getProfile", timeout=timeout)
        return True
    except requests.exceptions.RequestException:
        return False


def _start_backend_thread() -> None:
    """
    Jalankan server backend API lokal di dalam thread daemon aplikasi ini.

    Keuntungan:
    - `python main.py` langsung berfungsi penuh tanpa langkah tambahan.
    - Menutup aplikasi otomatis menghentikan backend (tidak ada proses yatim).
    - Jika backend sudah berjalan dari instance lain, thread ini tidak dimulai.
    """
    root_dir = os.path.dirname(os.path.abspath(__file__))
    backend_dir = os.path.join(root_dir, "gurupro_remote")

    # 1. Arahkan kredensial default Google ke service account lokal.
    #    Harus diset SEBELUM modul backend diimpor.
    sa_path = os.path.join(backend_dir, "service_account.json")
    if os.path.exists(sa_path):
        os.environ.setdefault("GOOGLE_APPLICATION_CREDENTIALS", sa_path)
    else:
        print(f"WARNING: {sa_path} tidak ditemukan; backend mungkin gagal akses database.")

    # 2. Pastikan direktori backend bisa diimpor (modul auth, app, dll).
    if backend_dir not in sys.path:
        sys.path.insert(0, backend_dir)

    # 3. Impor aplikasi Flask backend.
    try:
        from app import app as flask_app  # noqa: E402  (gurupro_remote/app.py)
    except Exception as e:
        print(f"WARNING: Gagal memuat modul backend: {e}")
        return

    parsed = urlparse(BASE_URL)
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or 8080

    def _run():
        try:
            # Thread daemon: mati otomatis saat aplikasi ditutup.
            flask_app.run(host=host, port=port, debug=False, use_reloader=False)
        except Exception as e:
            print(f"WARNING: Server backend berhenti: {e}")

    threading.Thread(target=_run, daemon=True, name="GuruProBackend").start()


def _start_backend_if_needed() -> None:
    """
    [AUTO-START] Mulai backend API lokal bila belum ada yang merespons.

    Non-blocking: fungsi ini TIDAK menunggu backend siap. Pemeriksaan
    kesiapan dilakukan lewat QTimer di entry point sehingga splash screen
    tetap tampil dan UI tidak membeku.

    - Mode cloud (BASE_URL bukan localhost): tidak melakukan apa pun;
      ketersediaan server divalidasi saat login.
    - Mode lokal: jika belum ada backend yang merespons, jalankan server
      di dalam thread aplikasi ini.
    """
    if not BASE_URL.startswith(("http://127.0.0.1", "http://localhost")):
        return

    if _is_backend_ready(BASE_URL):
        print("SYSTEM: Backend lokal sudah berjalan.")
        return

    print("SYSTEM: Menjalankan backend API lokal...")
    _start_backend_thread()


# ==========================================================
# RESOURCE PATH & UI LOADER
# ==========================================================
def resource_path(relative_path: str) -> str:
    """Dapatkan path absolut ke resource, kompatibel dengan script & PyInstaller EXE."""
    try:
        base_path = sys._MEIPASS  # type: ignore
    except Exception:
        base_path = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_path, relative_path)


def loadUi(ui_file: str, widget: QMainWindow):
    """Memuat file .ui ke widget utama dan mengikat seluruh child widget sebagai atribut.

    Mendukung dua bentuk file .ui:
    - Root QMainWindow dengan 'centralwidget' yang benar (ui_main.ui).
    - Root QMainWindow TANPA centralwidget, kontennya langsung menjadi
      anak QMainWindow (ui_login.ui & ui_signup.ui). Pada kasus kedua,
      widget konten diambil lalu dipasang sebagai centralWidget jendela
      kita agar tidak muncul jendela putih kosong.
    """
    if not os.path.exists(ui_file):
        raise FileNotFoundError(f"File UI tidak ditemukan: {ui_file}")

    file = QFile(ui_file)
    if not file.open(QIODevice.OpenModeFlag.ReadOnly):
        raise IOError(f"Gagal membaca file UI: {ui_file}")

    loader = QUiLoader()
    ui_widget = loader.load(file, None)
    file.close()

    if ui_widget is None:
        raise IOError(f"Gagal memuat UI: {ui_file}")

    # Ambil ukuran jendela yang dimaksudkan dari root form (.ui)
    root_size = ui_widget.size()

    # Tentukan widget konten yang sebenarnya
    content = ui_widget
    if isinstance(ui_widget, QMainWindow):
        content = ui_widget.centralWidget()
        if content is None:
            # Konten langsung menjadi anak QMainWindow (tanpa centralwidget).
            for child in ui_widget.children():
                if isinstance(child, QWidget) and not isinstance(child, (QMenuBar, QStatusBar)):
                    content = child
                    break

    if content is not None and content is not ui_widget:
        # Lepas dari form root lama sebelum dipasang ke jendela utama
        content.setParent(None)

    widget.setCentralWidget(content)

    # Terapkan ukuran jendela dari file .ui (agar tidak terlalu kecil/besar)
    if root_size.isValid() and root_size.width() > 0:
        widget.resize(root_size)

    # Binding otomatis semua komponen anak ke instance widget
    if content is not None:
        for child in content.findChildren(QWidget):
            name = child.objectName()
            if name:
                setattr(widget, name, child)
    return widget


# ==========================================================
# HELPER VISUAL LOGIN / REGISTER (Modern Academic SaaS)
# ==========================================================
def _fitur_row(teks: str) -> QWidget:
    """Baris kecil ikon + teks untuk panel branding."""
    p = theme.palette()
    w = QWidget()
    h = QHBoxLayout(w)
    h.setContentsMargins(0, 0, 0, 0)
    h.setSpacing(12)
    ic = QLabel()
    ic.setPixmap(app_icon_pixmap("check-circle", p["PRIMARY_HOVER"], 18))
    ic.setFixedSize(18, 18)
    h.addWidget(ic)
    lbl = QLabel(teks)
    lbl.setStyleSheet(f"color:{p['SIDEBAR_TEXT']}; font-size:13px; background:transparent;")
    h.addWidget(lbl)
    h.addStretch()
    return w


def _panel_branding() -> QFrame:
    """Panel kiri halaman login/daftar: identitas GuruPro (mengikuti token, bukan hardcode)."""
    p = theme.palette()
    panel = QFrame()
    panel.setObjectName("brandPanel")
    panel.setFixedWidth(400)
    panel.setStyleSheet(
        f"QFrame#brandPanel {{ background-color: {p['SIDEBAR_BG']}; border: none; }}")

    v = QVBoxLayout(panel)
    v.setContentsMargins(44, 48, 44, 40)
    v.setSpacing(10)

    logo = QLabel()
    logo.setPixmap(app_icon_pixmap("book-open", p["PRIMARY"], 46))
    v.addWidget(logo)

    judul = QLabel("GURU PRO")
    judul.setStyleSheet(
        "color:#F8FAFC; font-size:30px; font-weight:800; letter-spacing:2px;"
        "background:transparent;")
    v.addWidget(judul)

    tag = QLabel("Smart Academic Management")
    tag.setStyleSheet(f"color:{p['MUTED']}; font-size:13px; background:transparent;")
    v.addWidget(tag)
    v.addSpacing(34)

    garis = QFrame()
    garis.setFixedHeight(1)
    garis.setStyleSheet(f"background-color:{p['BORDER']}; border:none;")
    v.addWidget(garis)
    v.addSpacing(22)

    v.addWidget(_fitur_row("Kelola kelas dan data siswa"))
    v.addWidget(_fitur_row("Absensi cepat dalam hitungan detik"))
    v.addWidget(_fitur_row("Laporan akademik otomatis"))

    v.addStretch()

    hak = QLabel("© 2026 GuruPro — Production Ready")
    hak.setStyleSheet(f"color:{p['DISABLED']}; font-size:11px; background:transparent;")
    v.addWidget(hak)
    return panel


def _label_form(teks: str) -> QLabel:
    p = theme.palette()
    lbl = QLabel(teks)
    lbl.setStyleSheet(
        f"color:{p['TEXT2']}; font-size:12px; font-weight:700; background:transparent;")
    return lbl


def _kartu_form(judul: str, sub: str) -> tuple:
    """Panel kanan berisi kartu form terpusat. Kembalikan (widget, inner_layout).

    Kartu mengikuti tema: SURFACE_RAISED di dark, SURFACE di light (bukan putih
    statis). Properti QSS global #authCard mampu menimpa bila perlu.
    """
    p = theme.palette()
    wrapper = QWidget()
    outer = QVBoxLayout(wrapper)
    outer.setContentsMargins(56, 40, 56, 40)
    outer.setAlignment(Qt.AlignmentFlag.AlignCenter)

    kartu = QFrame()
    kartu.setObjectName("authCard")
    kartu.setFixedWidth(430)
    kartu.setStyleSheet(
        f"QFrame#authCard {{ background-color: {p['SURFACE_RAISED']};"
        f" border: 1px solid {p['BORDER']};"
        f" border-radius: 14px; }}")

    v = QVBoxLayout(kartu)
    v.setContentsMargins(36, 34, 36, 30)
    v.setSpacing(8)

    t = QLabel(judul)
    t.setStyleSheet(f"font-size:24px; font-weight:700; color:{p['TEXT']};"
                    "background:transparent;")
    v.addWidget(t)
    s = QLabel(sub)
    s.setStyleSheet(f"font-size:13px; color:{p['MUTED']}; background:transparent;")
    v.addWidget(s)
    v.addSpacing(16)

    outer.addWidget(kartu)
    return wrapper, v


# ==========================================================
# 1. HALAMAN LOGIN
# ==========================================================
class LoginWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Masuk — GuruPro")
        self.resize(1000, 660)
        self.setMinimumSize(880, 600)

        try:
            icon_path = resource_path(os.path.join("asset", "logo.ico"))
            if os.path.exists(icon_path):
                self.setWindowIcon(QIcon(icon_path))
        except Exception:
            pass

        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(_panel_branding())

        form_wrap, form = _kartu_form(
            "Selamat Datang", "Masuk ke akun Anda untuk melanjutkan.")

        # --- Inline error alert (hidden default) ---
        p_auth = theme.palette()
        self.lblError = QLabel(form.parentWidget())
        self.lblError.setObjectName("authError")
        self.lblError.setStyleSheet(
            f"QLabel#authError {{ background-color:{p_auth['DANGER_SOFT']};"
            f" color:{p_auth['ERROR']}; border:1px solid rgba(239,68,68,0.35);"
            f" border-radius:8px; padding:9px 12px; font-size:12.5px; font-weight:600; }}")
        self.lblError.hide()
        form.addWidget(self.lblError)

        # --- NIP ---
        form.addWidget(_label_form("NIP"))
        self.inputUser = QLineEdit()
        self.inputUser.setPlaceholderText("Contoh: 30303030")
        self.inputUser.setMinimumHeight(42)
        form.addWidget(self.inputUser)
        form.addSpacing(10)

        # --- Password + show/hide ---
        form.addWidget(_label_form("Password"))
        pass_row = QHBoxLayout()
        pass_row.setSpacing(6)
        self.inputPass = QLineEdit()
        self.inputPass.setPlaceholderText("Kata sandi Anda")
        self.inputPass.setEchoMode(QLineEdit.EchoMode.Password)
        self.inputPass.setMinimumHeight(42)
        pass_row.addWidget(self.inputPass)

        self.btnEye = QPushButton()
        self.btnEye.setIcon(app_icon("eye", "#64748B", 18))
        self.btnEye.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btnEye.setFixedSize(40, 42)
        self.btnEye.setStyleSheet(
            f"QPushButton{{background-color:{p_auth['SURFACE_INPUT']};"
            f" border:1px solid {p_auth['BORDER']}; border-radius:10px;}}"
            f" QPushButton:hover{{background-color:{p_auth['SOFT']};}}")
        self.btnEye.setToolTip("Tampilkan / sembunyikan password")
        self._pass_visible = False
        self.btnEye.clicked.connect(self.toggle_password)
        pass_row.addWidget(self.btnEye)
        form.addLayout(pass_row)

        # Lupa password (kanan)
        row_lupa = QHBoxLayout()
        row_lupa.addStretch()
        btnLupa = QPushButton("Lupa password?")
        btnLupa.setCursor(Qt.CursorShape.PointingHandCursor)
        btnLupa.setStyleSheet(
            f"QPushButton{{color:{p_auth['PRIMARY']}; background:transparent; font-size:12px;"
            "font-weight:600; padding:2px;} QPushButton:hover{text-decoration:underline;}")
        btnLupa.clicked.connect(self.info_lupa_password)
        row_lupa.addWidget(btnLupa)
        form.addLayout(row_lupa)
        form.addSpacing(8)

        # --- Tombol MASUK ---
        self.btnLogin = QPushButton("MASUK")
        self.btnLogin.setObjectName("btnPrimary")
        self.btnLogin.setMinimumHeight(46)
        self.btnLogin.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btnLogin.clicked.connect(self.proses_login)
        form.addWidget(self.btnLogin)
        form.addSpacing(14)

        # --- Link ke Register ---
        row_daftar = QHBoxLayout()
        row_daftar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        txt = QLabel("Belum punya akun?")
        txt.setStyleSheet(f"color:{p_auth['MUTED']}; font-size:12.5px; background:transparent;")
        link = QPushButton("Daftar sekarang")
        link.setCursor(Qt.CursorShape.PointingHandCursor)
        link.setStyleSheet(
            f"QPushButton{{color:{p_auth['PRIMARY']}; background:transparent; font-size:12.5px;"
            "font-weight:700; padding:2px;} QPushButton:hover{text-decoration:underline;}")
        link.clicked.connect(self.buka_register)
        row_daftar.addWidget(txt)
        row_daftar.addWidget(link)
        form.addLayout(row_daftar)

        form.addStretch()
        root.addWidget(form_wrap, 1)

        # Event binding (alur auth existing dipertahankan penuh)
        self.inputUser.returnPressed.connect(self.proses_login)
        self.inputPass.returnPressed.connect(self.proses_login)
        for w in (self.inputUser, self.inputPass):
            w.textChanged.connect(lambda: self.lblError.hide())

    def toggle_password(self):
        """Show/hide password sesuai spesifikasi UX."""
        self._pass_visible = not self._pass_visible
        if self._pass_visible:
            self.inputPass.setEchoMode(QLineEdit.EchoMode.Normal)
            self.btnEye.setIcon(app_icon("eye-off", "#2563EB", 18))
        else:
            self.inputPass.setEchoMode(QLineEdit.EchoMode.Password)
            self.btnEye.setIcon(app_icon("eye", "#64748B", 18))

    def tampilkan_error_login(self, pesan: str):
        """Error inline dekat form -- tanpa dialog teknis."""
        self.lblError.setText(f"⚠  {pesan}")
        self.lblError.show()

    def proses_login(self):
        nip = self.inputUser.text().strip() if hasattr(self, "inputUser") else ""
        password = self.inputPass.text().strip() if hasattr(self, "inputPass") else ""

        if not nip or not password:
            QMessageBox.warning(
                self, "Kosong", "NIP dan Password wajib diisi!")
            return

        self.setCursor(Qt.CursorShape.WaitCursor)
        self.btnLogin.setText("Memuat...")
        self.btnLogin.setEnabled(False)

        # Jalankan pengecekan login via timer agar UI tetap responsif.
        # Penanganan error dilakukan di dalam eksekusi_cek_login karena
        # exception tidak bisa ditangkap dari pemanggilan QTimer ini.
        QTimer.singleShot(100, lambda: self.eksekusi_cek_login(nip, password))

    def eksekusi_cek_login(self, nip, password):
        try:
            sukses, hasil = database.secure_login(nip, password)
        except Exception as e:
            # Tangkap error tak terduga (jaringan, konfigurasi, dll) agar UI tidak crash
            print(f"[-] Login exception: {e}")
            sukses, hasil = False, f"Terjadi kesalahan sistem: {e}"

        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.btnLogin.setEnabled(True)

        if sukses:
            self.btnLogin.setText("Berhasil!")
            try:
                activity_add("success", "Masuk ke aplikasi")
            except Exception:
                pass
            try:
                self.main_window = DashboardWindow(user_data=hasil)
                self.main_window.show()
                self.close()
            except Exception as e:
                print(f"[-] Gagal membuka dashboard: {e}")
                import traceback
                traceback.print_exc()
                self.reset_login_button()
                QMessageBox.critical(
                    self, "Error Aplikasi",
                    f"Gagal membuka halaman utama:\n{e}")
        else:
            # [UX] Pesan ramah pengguna -- tanpa detail teknis (HTTP/token).
            pesan_asli = str(hasil)
            rendah = pesan_asli.lower()
            if any(k in rendah for k in ("401", "password", "sandi",
                                         "invalid", "credential", "salah")):
                pesan = "NIP atau kata sandi tidak benar."
            elif any(k in rendah for k in ("backend", "koneksi", "network",
                                           "connection", "unreachable")):
                pesan = "Tidak dapat menghubungi server. Periksa koneksi Anda."
            else:
                pesan = pesan_asli.split("\n")[0][:120]
            self.btnLogin.setEnabled(False)
            self.btnLogin.setText("Coba Lagi")
            QTimer.singleShot(2500, self.reset_login_button)
            self.tampilkan_error_login(pesan)

    def reset_login_button(self):
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.btnLogin.setEnabled(True)
        self.btnLogin.setText("MASUK")

    def info_lupa_password(self):
        QMessageBox.information(
            self,
            "Lupa Password",
            "Silakan hubungi Admin sistem untuk melakukan reset kata sandi akun Anda.",
        )

    def buka_register(self):
        self.reg_window = RegisterWindow()
        self.reg_window.show()
        self.close()


# ==========================================================
# 2. HALAMAN DAFTAR (SIGN UP)
# ==========================================================
class RegisterWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Daftar — GuruPro")
        self.resize(1000, 660)
        self.setMinimumSize(880, 600)

        try:
            icon_path = resource_path(os.path.join("asset", "logo.ico"))
            if os.path.exists(icon_path):
                self.setWindowIcon(QIcon(icon_path))
        except Exception:
            pass

        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(_panel_branding())

        form_wrap, form = _kartu_form(
            "Buat Akun Guru", "Lengkapi data berikut untuk memulai.")

        self.lblErrReg = QLabel(form.parentWidget())
        self.lblErrReg.setObjectName("authError")
        p_auth = theme.palette()
        self.lblErrReg.setStyleSheet(
            f"QLabel#authError {{ background-color:{p_auth['DANGER_SOFT']};"
            f" color:{p_auth['ERROR']}; border:1px solid rgba(239,68,68,0.35);"
            f" border-radius:8px; padding:9px 12px; font-size:12.5px; font-weight:600; }}")
        self.lblErrReg.hide()
        form.addWidget(self.lblErrReg)

        # --- Seksi: Informasi Akun ---
        cap1 = QLabel("INFORMASI AKUN")
        cap1.setStyleSheet(f"color:{p_auth['MUTED']}; font-size:10.5px; font-weight:700;"
                           "letter-spacing:1px; background:transparent;")
        form.addWidget(cap1)
        form.addWidget(_label_form("NIP"))
        self.inputNipReg = QLineEdit()
        self.inputNipReg.setPlaceholderText("Nomor Induk Pegawai")
        self.inputNipReg.setMinimumHeight(42)
        form.addWidget(self.inputNipReg)
        form.addSpacing(8)
        form.addWidget(_label_form("Password (min. 6 karakter)"))
        self.inputPassReg = QLineEdit()
        self.inputPassReg.setPlaceholderText("Kata sandi Anda")
        self.inputPassReg.setEchoMode(QLineEdit.EchoMode.Password)
        self.inputPassReg.setMinimumHeight(42)
        form.addWidget(self.inputPassReg)
        form.addSpacing(16)

        # --- Seksi: Informasi Profil ---
        cap2 = QLabel("INFORMASI PROFIL")
        cap2.setStyleSheet(f"color:{p_auth['MUTED']}; font-size:10.5px; font-weight:700;"
                           "letter-spacing:1px; background:transparent;")
        form.addWidget(cap2)
        form.addWidget(_label_form("Nama Lengkap"))
        self.inputNamaReg = QLineEdit()
        self.inputNamaReg.setPlaceholderText("Nama lengkap Anda")
        self.inputNamaReg.setMinimumHeight(42)
        form.addWidget(self.inputNamaReg)
        form.addSpacing(8)
        form.addWidget(_label_form("Mata Pelajaran"))
        self.inputMapelReg = QLineEdit()
        self.inputMapelReg.setPlaceholderText("Contoh: Matematika")
        self.inputMapelReg.setMinimumHeight(42)
        form.addWidget(self.inputMapelReg)
        form.addSpacing(16)

        # --- Konfirmasi & Submit ---
        self.btnDaftar = QPushButton("DAFTAR")
        self.btnDaftar.setObjectName("btnPrimary")
        self.btnDaftar.setMinimumHeight(46)
        self.btnDaftar.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btnDaftar.clicked.connect(self.proses_daftar)
        form.addWidget(self.btnDaftar)
        form.addSpacing(12)

        row_back = QHBoxLayout()
        row_back.setAlignment(Qt.AlignmentFlag.AlignCenter)
        txt = QLabel("Sudah punya akun?")
        txt.setStyleSheet(f"color:{p_auth['MUTED']}; font-size:12.5px; background:transparent;")
        link = QPushButton("Login")
        link.setCursor(Qt.CursorShape.PointingHandCursor)
        link.setStyleSheet(
            f"QPushButton{{color:{p_auth['PRIMARY']}; background:transparent; font-size:12.5px;"
            "font-weight:700; padding:2px;} QPushButton:hover{text-decoration:underline;}")
        link.clicked.connect(self.buka_login)
        row_back.addWidget(txt)
        row_back.addWidget(link)
        form.addLayout(row_back)

        form.addStretch()
        root.addWidget(form_wrap, 1)

    def _gagal_validasi(self, pesan: str):
        self.lblErrReg.setText(f"⚠  {pesan}")
        self.lblErrReg.show()

    def proses_daftar(self):
        data_baru = {
            "nama_lengkap": self.inputNamaReg.text().strip() if hasattr(self, "inputNamaReg") else "",
            "nip": self.inputNipReg.text().strip() if hasattr(self, "inputNipReg") else "",
            "mapel": self.inputMapelReg.text().strip() if hasattr(self, "inputMapelReg") else "",
            "password": self.inputPassReg.text().strip() if hasattr(self, "inputPassReg") else "",
        }

        if not data_baru["nama_lengkap"] or not data_baru["nip"]:
            QMessageBox.warning(self, "Data Kurang",
                                "Nama Lengkap dan NIP wajib diisi!")
            return

        if len(data_baru["password"]) < 6:
            QMessageBox.warning(
                self, "Password Lemah",
                "Password harus terdiri dari minimal 6 karakter!")
            return

        try:
            sukses, pesan = database.secure_register_user(data_baru)
        except database.SecureBackendError as e:
            QMessageBox.critical(self, "Error Sistem", str(e))
            return

        if sukses:
            QMessageBox.information(
                self, "Sukses", "Akun berhasil dibuat! Silakan Login.")
            self.buka_login()
        else:
            QMessageBox.critical(self, "Gagal", str(pesan))

    def buka_login(self):
        self.login_window = LoginWindow()
        self.login_window.show()
        self.close()


# ==========================================================
# 3. DASHBOARD UTAMA
# ==========================================================
class DashboardWindow(QMainWindow):
    def __init__(self, user_data):
        super().__init__()
        ui_path = resource_path(os.path.join("ui", "ui_main.ui"))
        loadUi(ui_path, self)

        # [SHELL v2] Ganti chrome lama dengan Sidebar + Topbar modern
        self._bangun_shell()

        try:
            icon_path = resource_path(os.path.join("asset", "logo.ico"))
            if os.path.exists(icon_path):
                self.setWindowIcon(QIcon(icon_path))
        except Exception:
            pass

        self.user = user_data or {}
        if hasattr(self, "lblNamaUser"):
            self.lblNamaUser.setText(self.user.get("nama_lengkap", "Guru"))

        # Inisialisasi Controller
        self.dashboard_ctrl = DashboardController(self)
        self.kelas_ctrl = KelasController(self)
        self.mengajar_ctrl = MengajarController(self)
        self.laporan_ctrl = LaporanController(self)
        self.pengaturan_ctrl = PengaturanController(self)
        self.perangkat_ctrl = PerangkatController(self)
        self.jadwal_ctrl = JadwalController(self)

        # Setup Halaman
        self.dashboard_ctrl.setup_halaman_dashboard()
        self.kelas_ctrl.setup_halaman_kelas()
        self.mengajar_ctrl.setup_halaman_mengajar()
        self.laporan_ctrl.setup_halaman_laporan()
        self.pengaturan_ctrl.setup_halaman_pengaturan()
        self.perangkat_ctrl.setup_halaman_perangkat()
        self.jadwal_ctrl.setup_halaman_jadwal()

        self.setup_navigasi()

        sw = getattr(self, "stackedWidget", None)
        if sw is not None:
            sw.setCurrentIndex(0)
            page_dashboard = getattr(self, "pageDashboard", None)
            if page_dashboard is not None:
                sw.setCurrentWidget(page_dashboard)
            if hasattr(self, "pageTitle"):
                self.pageTitle.setText(JUDUL_HALAMAN.get(0, "Dashboard"))

        if hasattr(self, "btnNavDashboard"):
            self.btnNavDashboard.setChecked(True)
        QTimer.singleShot(100, lambda: self.pindah_halaman(0))

    # ==============================================================
    # SHELL v2 — SIDEBAR + TOPBAR + CONTENT (Modern Academic SaaS)
    # ==============================================================
    def _bangun_shell(self):
        """Rekonstruksi kerangka: sidebar baru, topbar, area konten.

        objectName widget DI DALAM halaman tidak berubah sehingga seluruh
        controller tetap ter-binding sempurna."""
        sw = getattr(self, "stackedWidget")
        self._chrome_lama = []
        sw.setParent(None)

        for name in ("sidebarFrame", "headerFrame"):
            w = getattr(self, name, None)
            if w is not None:
                w.hide()

        # [PENTING] Simpan central widget lama UTUH -- jangan biarkan
        # setCentralWidget menghapusnya, karena controller masih memakai
        # beberapa label di dalamnya (jam, tanggal, dll).
        old_central = self.centralWidget()

        outer = QWidget()
        h = QHBoxLayout(outer)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        sidebar = self._buat_sidebar()
        self.sidebar = sidebar
        h.addWidget(sidebar)

        kolom = QWidget()
        v = QVBoxLayout(kolom)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        v.addWidget(self._buat_topbar())

        content = QWidget()
        content.setObjectName("contentArea")
        self.contentArea = content
        cl = QVBoxLayout(content)
        cl.setContentsMargins(28, 24, 28, 28)
        cl.setSpacing(16)
        sw.setParent(content)
        cl.addWidget(sw, 1)
        v.addWidget(content, 1)

        # Kartu ke-4 dashboard -> Total Siswa (dari data agregat server)
        if hasattr(self, "cardInfo") and hasattr(self, "lblJudulInfo"):
            self.lblJudulInfo.setText("Total Siswa")
            if not hasattr(self, "lblSiswaVal"):
                self.lblSiswaVal = QLabel("0")
                self.lblSiswaVal.setObjectName("statValue")
                lay_info = self.cardInfo.layout()
                if lay_info is not None:
                    lay_info.addWidget(self.lblSiswaVal)

        h.addWidget(kolom, 1)

        # [UX] Rebuild dashboard (Hero -> Stats -> Main 2:1)
        self._bangun_dashboard()
        # [PHASE 1] Tambah halaman Jadwal agar navigasi global sesuai spec.
        self._bangun_page_jadwal()
        self._normalisasi_urutan_halaman()
        # [UX] Rapikan halaman lain (margin/spacing/toolbar)
        self._rapikan_halaman()

        # Lepaskan central lama dari jendela (tetap hidup, hanya tersembunyi)
        if old_central is not None:
            old_central.setParent(None)
            old_central.hide()
            self._chrome_lama.append(old_central)
        self.setCentralWidget(outer)
        # Ukuran default & minimum mengikuti spesifikasi shell modern
        self.setMinimumSize(1100, 700)
        self.resize(max(self.width(), 1280), max(self.height(), 800))

    def _nav_item(self, icon_name, teks, obj_name, nav_kind=True) -> QPushButton:
        btn = QPushButton(teks)
        btn.setObjectName(obj_name)
        btn.setProperty("navBtn", nav_kind)
        btn.setIcon(app_icon(icon_name, "#94A3B8", 18))
        btn.setIconSize(QSize(18, 18))
        btn.setMinimumHeight(42)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        return btn

    def _buat_sidebar(self):
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(250)
        v = QVBoxLayout(sidebar)
        v.setContentsMargins(16, 22, 16, 18)
        v.setSpacing(8)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(12)
        badge = QLabel("G")
        badge.setObjectName("logoBadge")
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setFixedSize(38, 38)
        brand_row.addWidget(badge)
        col = QVBoxLayout()
        col.setSpacing(1)
        b1 = QLabel("GuruPro")
        b1.setObjectName("sidebarBrand")
        b2 = QLabel("Academic Management")
        b2.setObjectName("sidebarBrandSub")
        col.addWidget(b1)
        col.addWidget(b2)
        brand_row.addLayout(col)
        v.addLayout(brand_row)
        v.addSpacing(20)

        divider = QFrame()
        divider.setObjectName("sidebarDivider")
        divider.setFixedHeight(1)
        v.addWidget(divider)
        v.addSpacing(8)

        nav_items = [
            ("dashboard", "Dashboard", "btnNavDashboard"),
            ("users", "Kelas", "btnNavKelas"),
            ("calendar", "Jadwal", "btnNavJadwal"),
            ("clipboard", "Absensi", "btnNavMengajar"),
            ("chart", "Laporan", "btnNavLaporan"),
            ("monitor", "Perangkat", "btnPerangkat"),
        ]
        for icon_name, teks, obj in nav_items:
            btn = self._nav_item(icon_name, teks, obj)
            setattr(self, obj, btn)
            v.addWidget(btn)

        v.addSpacing(14)
        div2 = QFrame()
        div2.setObjectName("sidebarDivider")
        div2.setFixedHeight(1)
        v.addWidget(div2)
        v.addSpacing(8)

        setbtn = self._nav_item("settings", "Pengaturan", "btnNavPengaturan")
        setattr(self, "btnNavPengaturan", setbtn)
        v.addWidget(setbtn)

        v.addStretch()

        footer = QHBoxLayout()
        footer.setSpacing(8)
        self.btnTema = QPushButton()
        self.btnTema.setObjectName("iconBtn")
        self.btnTema.setIcon(app_icon(
            "sun" if theme.is_dark() else "moon", "#94A3B8", 18))
        self.btnTema.setToolTip("Ganti mode gelap / terang")
        self.btnTema.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btnTema.clicked.connect(self.ganti_tema)
        footer.addWidget(self.btnTema)

        keluar = self._nav_item("logout", "Keluar", "btnNavKeluar", nav_kind="logout")
        setattr(self, "btnNavKeluar", keluar)
        footer.addWidget(keluar, 1)
        v.addLayout(footer)
        return sidebar

    def _buat_topbar(self):
        bar = QWidget()
        bar.setObjectName("topbar")
        bar.setFixedHeight(64)
        h = QHBoxLayout(bar)
        h.setContentsMargins(28, 12, 28, 12)
        h.setSpacing(12)

        self.pageTitle = QLabel(JUDUL_HALAMAN.get(0, "Dashboard"))
        self.pageTitle.setObjectName("pageTitle")
        h.addWidget(self.pageTitle)
        h.addStretch()

        # Bell aktivitas
        self.btnBell = QPushButton(bar)
        self.btnBell.setObjectName("iconBtn")
        self.btnBell.setIcon(app_icon("bell", "#64748B", 19))
        self.btnBell.setToolTip("Aktivitas terbaru")
        self.btnBell.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btnBell.setFixedSize(40, 40)
        self.btnBell.clicked.connect(self.buka_aktivitas)
        h.addWidget(self.btnBell)

        self.lblBellDot = QLabel(self.btnBell)
        self.lblBellDot.setStyleSheet(
            "background-color:#DC2626; border-radius:4px;")
        self.lblBellDot.setFixedSize(8, 8)
        self.lblBellDot.move(25, 7)
        self.lblBellDot.hide()

        # Profile chip -- reparent label legacy agar binding controller utuh
        chip = QPushButton(bar)
        chip.setObjectName("profileChip")
        chip.setMinimumHeight(48)
        chip.setCursor(Qt.CursorShape.PointingHandCursor)
        chip.setStyleSheet(
            "QPushButton#profileChip::menu-indicator{width:0;}")
        chip_lay = QHBoxLayout(chip)
        chip_lay.setContentsMargins(6, 6, 10, 6)
        chip_lay.setSpacing(10)

        avatar = getattr(self, "lblFotoUser", None)
        if avatar is not None:
            avatar.setParent(chip)
            avatar.setFixedSize(36, 36)
            avatar.setScaledContents(True)
            chip_lay.addWidget(avatar, 0, Qt.AlignmentFlag.AlignVCenter)

        kol = QVBoxLayout()
        kol.setSpacing(0)
        nama_chip = getattr(self, "lblNamaUser", None)
        if nama_chip is not None:
            nama_chip.setParent(chip)
            kol.addWidget(nama_chip)
        nip_txt = str(self.user.get("nip", "-")) if hasattr(self, "user") else "-"
        sub = QLabel(nip_txt, chip)
        sub.setObjectName("chipSub")
        kol.addWidget(sub)
        chip_lay.addLayout(kol, 1)

        chev = QLabel(chip)
        chev.setPixmap(app_icon_pixmap("chevron-down", "#94A3B8", 14))
        chev.setFixedSize(14, 14)
        chip_lay.addWidget(chev, 0, Qt.AlignmentFlag.AlignVCenter)

        menu = QMenu(chip)
        a_profil = menu.addAction(
            app_icon("user", "#2563EB", 16), "Profil Saya")
        a_set = menu.addAction(
            app_icon("settings", "#64748B", 16), "Pengaturan")
        menu.addSeparator()
        a_out = menu.addAction(app_icon("logout", "#DC2626", 16), "Keluar")
        a_profil.triggered.connect(lambda: self.pindah_halaman(6))
        a_set.triggered.connect(lambda: self.pindah_halaman(6))
        a_out.triggered.connect(self.logout)
        chip.setMenu(menu)
        self.profileChip = chip
        h.addWidget(chip)
        self.topbar = bar
        return bar

    def buka_aktivitas(self):
        """Popover daftar aktivitas sesi ini -- bell jadi fungsional."""
        menu = QMenu(self)
        header = menu.addAction("Aktivitas Terbaru")
        header.setEnabled(False)
        entries = activity_latest(8)
        if not entries:
            kosong = menu.addAction("Belum ada aktivitas pada sesi ini")
            kosong.setEnabled(False)
        else:
            from ui.activity import warna as _w, ikon as _i
            for e in entries:
                menu.addAction(
                    app_icon(_i(e["kind"]), _w(e["kind"]), 15),
                    f"{e['waktu']}   {e['pesan']}")
        menu.exec(self.btnBell.mapToGlobal(self.btnBell.rect().bottomRight()))
        if hasattr(self, "lblBellDot"):
            self.lblBellDot.hide()

    def ganti_tema(self):
        dark = theme.toggle(QApplication.instance())
        self.btnTema.setIcon(app_icon(
            "sun" if dark else "moon", "#94A3B8", 18))
        # Segarkan ikon & warna halaman mengikuti palet baru
        self._rapikan_halaman()
        self._rapikan_pengaturan()
        self._rapikan_laporan()
        # [THEME REACTIVITY] Laporan: restyle tabella/label col token attuali
        # SENZA refetch dati (nessun network, nessun reset).
        lc = getattr(self, "laporan_ctrl", None)
        if lc is not None:
            try:
                lc.rerender_theme()
            except Exception as e:
                print(f"⚠️ rerender tema laporan: {e}")
        p = theme.palette()
        gaya_lbl = (f"color:{p['MUTED']}; font-size:11px; font-weight:700;"
                    "background:transparent;")
        for nm in ("labelMateri", "inputCatatanJurnal"):
            w = getattr(self, nm, None)
            if w is not None:
                w.setStyleSheet(gaya_lbl)
        for nm, ik in (("btnMulaiSesi", "play"),
                       ("btnSimpanAbsensi", "save")):
            b = getattr(self, nm, None)
            if b is not None:
                b.setIcon(app_icon(ik, "#FFFFFF", 16))
        self.show_toast(
            "Mode Gelap aktif" if dark else "Mode Terang aktif", "info")

    def show_toast(self, pesan: str, kind: str = "success"):
        """Toast notification non-blocking untuk feedback sukses/info."""
        toast(self, pesan, kind)

    def catat_aktivitas(self, pesan: str, kind: str = "success"):
        """Catat + tampilkan indikator bell baru."""
        activity_add(kind, pesan)
        if hasattr(self, "lblBellDot"):
            self.lblBellDot.show()

    # ---------- Render dashboard (dipanggil controller lewat hook) ----------
    def render_stat_countup(self, nilai: dict):
        """Animasi count-up angka statistik (halus, 500-800ms)."""

        def anim(label, target, persen=False):
            if label is None:
                return
            langkah = max(1, int(650 / 30))
            state = {"i": 0}

            def tick():
                state["i"] += 1
                t = min(1.0, state["i"] / langkah)
                eased = 1 - (1 - t) ** 3
                val = target * eased
                if persen:
                    label.setText(f"{val:.1f}%")
                else:
                    label.setText(str(int(round(val))))
                if state["i"] < langkah:
                    QTimer.singleShot(30, tick)

            tick()

        anim(getattr(self, "lblKelasAktif", None), nilai.get("kelas", 0))
        anim(getattr(self, "lblAngkaHadir", None),
             nilai.get("kehadiran", 0.0), persen=True)
        anim(getattr(self, "lblAngkaTugas", None), nilai.get("tugas", 0))
        anim(getattr(self, "lblSiswaVal", None), nilai.get("siswa", 0))
        meta = getattr(self, "lblHeroMeta", None)
        if meta is not None:
            meta.setText(f"{nilai.get('kelas', 0)} Kelas  \u00b7  "
                         f"{nilai.get('siswa', 0)} Siswa")

    def render_timeline(self, classes_today):
        """Isi timeline jadwal (tanpa dekorasi titik/garis)."""
        lay = getattr(self, "_jadwal_lay", None)
        if lay is None:
            return
        while lay.count():
            it = lay.takeAt(0)
            w = it.widget() if it is not None else None
            if w is not None:
                w.deleteLater()

        if not classes_today:
            note = QLabel("Tidak ada kelas terjadwal hari ini.")
            note.setObjectName("emptyNote")
            lay.addWidget(note)
            return

        for kls in classes_today[:5]:
            row = QWidget()
            h = QHBoxLayout(row)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(14)

            cocok = re.search(r"\d{1,2}[.:]\d{2}",
                              str(kls.get("jadwal", "")))
            jam = cocok.group(0).replace(".", ":") if cocok else "--:--"
            tjam = QLabel(jam)
            tjam.setObjectName("timelineTime")
            tjam.setFixedWidth(56)
            h.addWidget(tjam)

            info = QVBoxLayout()
            info.setSpacing(2)
            t1 = QLabel(kls.get("nama_kelas", "Kelas"))
            t1.setObjectName("timelineTitle")
            t2 = QLabel(kls.get("mata_pelajaran", ""))
            t2.setObjectName("timelineSub")
            info.addWidget(t1)
            info.addWidget(t2)
            h.addLayout(info, 1)

            status = QLabel("Berlangsung")
            status.setObjectName("timelineStatus")
            status.setAlignment(Qt.AlignmentFlag.AlignCenter)
            h.addWidget(status)
            lay.addWidget(row)

    # __SHELL2__

    def _kosongkan_layout(self, lay):
        """Bongkar layout sepenuhnya: widget dilepas & disembunyikan,
        sub-layout dibongkar secara rekursif (mencegah sub-layout yatim)."""
        if lay is None:
            return
        while lay.count():
            it = lay.takeAt(0)
            w = it.widget() if it is not None else None
            if w is not None:
                w.hide()
                w.setParent(None)
                self._chrome_lama.append(w)
            elif it.layout() is not None:
                self._kosongkan_layout(it.layout())

    def _bangun_dashboard(self):
        """Struktur: Hero -> Stat Grid 4 kolom -> Main 2:1 (tanpa overlap).

        Konten lama dari file .ui dibuang TUNTAS (widget disembunyikan dan
        dilepas dari parent) sehingga tidak ada satupun widget bebas melayang
        di atas Hero/statistik. Konten dibungkus QScrollArea supaya tidak
        pernah terpotong saat jendela diperkecil.
        """
        pg = getattr(self, "pageDashboard")
        btn = getattr(self, "btnMulaiKelas", None)

        # 1) Bongkar layout lama (.ui) sampai tuntas
        old = pg.layout()
        if old is not None:
            self._kosongkan_layout(old)
            _tmp = QWidget()
            _tmp.setLayout(old)
            _tmp.deleteLater()
            pg.setLayout(None)

        # 2) Buang semua turunan .ui yang tersisa (mungkin berada dalam
        #    sub-layout yatim) — pencegah widget melayang di atas konten baru.
        for child in pg.findChildren(QWidget):
            if child is btn:
                continue
            child.hide()
            child.setParent(None)
            self._chrome_lama.append(child)

        # 3) Bangun konten pada widget penampung (di dalam scroll area)
        inner = QWidget()
        inner.setObjectName("dashContent")
        root = QVBoxLayout(inner)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)

        # 1) WELCOME HERO (teks kiri, CTA kanan, AlignVCenter)
        hero = QFrame()
        hero.setObjectName("cardHero")
        hero.setMinimumHeight(170)
        hero.setSizePolicy(QSizePolicy.Policy.Expanding,
                           QSizePolicy.Policy.Preferred)
        hh = QHBoxLayout(hero)
        hh.setContentsMargins(30, 24, 30, 24)
        hh.setSpacing(16)
        kiri = QVBoxLayout()
        kiri.setSpacing(6)
        nama = str(self.user.get("nama_lengkap", "Guru")) \
            if hasattr(self, "user") else "Guru"
        t = QLabel(f"Selamat datang, {nama}")
        t.setObjectName("heroTitle")
        t.setWordWrap(True)
        s = QLabel("Kelola kelas, absensi, dan aktivitas akademik Anda.")
        s.setObjectName("heroSub")
        s.setWordWrap(True)
        kiri.addWidget(t)
        kiri.addWidget(s)
        kiri.addSpacing(8)
        meta = QLabel("-")
        meta.setObjectName("heroMeta")
        kiri.addWidget(meta)
        kiri.addStretch()
        hh.addLayout(kiri, 1)
        if btn is not None:
            btn.setParent(hero)
            btn.setText("Mulai Kelas")
            btn.setMinimumSize(170, 48)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setIcon(app_icon("play", "#FFFFFF", 16))
            hh.addWidget(btn, 0,
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight)
        self.lblHeroMeta = meta
        root.addWidget(hero)

        quick_actions = QWidget()
        quick_actions.setObjectName("quickActionRow")
        qlayout = QHBoxLayout(quick_actions)
        qlayout.setContentsMargins(0, 0, 0, 0)
        qlayout.setSpacing(10)
        quick_specs = [
            ("Buat Kelas", "plus", 1),
            ("Absensi", "clipboard", 3),
            ("Tambah Nilai", "pencil", 3),
            ("Lihat Laporan", "chart", 4),
            ("Jadwal", "calendar", 2),
        ]
        for text, icon_name, page_index in quick_specs:
            btn = QPushButton(text)
            btn.setObjectName("quickAction")
            btn.setIcon(app_icon(icon_name, "#FFFFFF", 15))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _, idx=page_index: self.pindah_halaman(idx))
            qlayout.addWidget(btn)
        root.addWidget(quick_actions)

        # 2) STATISTICS GRID (4 kolom equal)
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(16)
        stat_defs = [
            ("KEHADIRAN HARI INI", "lblAngkaHadir", "Hadir",
             "activity", "0.0%"),
            ("PERLU DINILAI", "lblAngkaTugas", "Tugas perlu diperiksa",
             "pencil", "0"),
            ("TOTAL SISWA", "lblSiswaVal", "Siswa aktif", "users", "0"),
            ("TOTAL KELAS", "lblKelasAktif", "Kelas aktif",
             "book-open", "0"),
        ]
        for kol, (judul, obj_nama, support, ik, nilai) in enumerate(stat_defs):
            kartu = QFrame()
            kartu.setObjectName("statCard")
            kartu.setMinimumHeight(132)
            kartu.setSizePolicy(QSizePolicy.Policy.Expanding,
                                QSizePolicy.Policy.Expanding)
            v = QVBoxLayout(kartu)
            v.setContentsMargins(18, 16, 18, 16)
            v.setSpacing(6)
            head = QHBoxLayout()
            head.setSpacing(8)
            cap = QLabel(judul)
            cap.setObjectName("statCaption")
            head.addWidget(cap)
            head.addStretch()
            ic = QLabel(kartu)
            ic.setPixmap(app_icon_pixmap(ik, theme.palette()["PRIMARY"], 18))
            ic.setFixedSize(18, 18)
            head.addWidget(ic)
            v.addLayout(head)
            val = QLabel(nilai)
            val.setObjectName(obj_nama)
            setattr(self, obj_nama, val)  # controller menulis ke label BARU ini
            v.addWidget(val)
            v.addSpacing(2)
            sup = QLabel(support)
            sup.setObjectName("statSupport")
            v.addWidget(sup)
            v.addStretch()
            grid.addWidget(kartu, 0, kol)
            grid.setColumnStretch(kol, 1)
        root.addLayout(grid)

        # 3) MAIN CONTENT: Jadwal (2) : Aktivitas (1)
        main_grid = QGridLayout()
        main_grid.setContentsMargins(0, 0, 0, 0)
        main_grid.setHorizontalSpacing(16)
        jadwal_card = QFrame()
        jadwal_card.setObjectName("card")
        jv = QVBoxLayout(jadwal_card)
        jv.setContentsMargins(20, 18, 20, 18)
        jv.setSpacing(12)
        jt = QLabel("Jadwal Hari Ini")
        jt.setObjectName("sectionTitle")
        jv.addWidget(jt)
        jbox = QWidget()
        self._jadwal_lay = QVBoxLayout(jbox)
        self._jadwal_lay.setContentsMargins(0, 0, 0, 0)
        self._jadwal_lay.setSpacing(12)
        jv.addWidget(jbox)
        jv.addStretch()
        note = QLabel("Memuat jadwal...")
        note.setObjectName("emptyNote")
        self._jadwal_lay.addWidget(note)

        akt_card = QFrame()
        akt_card.setObjectName("card")
        av = QVBoxLayout(akt_card)
        av.setContentsMargins(20, 18, 20, 18)
        av.setSpacing(12)
        at = QLabel("Aktivitas Terbaru")
        at.setObjectName("sectionTitle")
        av.addWidget(at)
        abox = QWidget()
        self._aktivitas_lay = QVBoxLayout(abox)
        self._aktivitas_lay.setContentsMargins(0, 0, 0, 0)
        self._aktivitas_lay.setSpacing(10)
        av.addWidget(abox)
        av.addStretch()
        main_grid.addWidget(jadwal_card, 0, 0)
        main_grid.addWidget(akt_card, 0, 1)
        main_grid.setColumnStretch(0, 2)
        main_grid.setColumnStretch(1, 1)
        main_grid.setVerticalSpacing(16)
        main_grid.setRowStretch(0, 1)
        root.addLayout(main_grid)
        self.render_aktivitas()

        # 4) Bungkus konten dalam QScrollArea — konten tidak pernah terpotong
        #    ketika jendela diperkecil / scaling Windows berbeda.
        scroll = QScrollArea()
        scroll.setObjectName("dashboardScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setWidget(inner)

        outer = QVBoxLayout(pg)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(scroll, 1)

    def render_aktivitas(self):
        """Isi kartu Aktivitas Terbaru dari log sesi."""
        lay = getattr(self, "_aktivitas_lay", None)
        if lay is None:
            return
        while lay.count():
            it = lay.takeAt(0)
            w = it.widget() if it is not None else None
            if w is not None:
                w.deleteLater()
        from ui.activity import latest, warna as _w, ikon as _i
        entries = latest(6)
        if not entries:
            note = QLabel("Belum ada aktivitas pada sesi ini.")
            note.setObjectName("emptyNote")
            lay.addWidget(note)
            return
        for e in entries:
            row = QWidget()
            h = QHBoxLayout(row)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(10)
            ic = QLabel(row)
            ic.setPixmap(app_icon_pixmap(_i(e["kind"]), _w(e["kind"]), 15))
            ic.setFixedSize(15, 15)
            h.addWidget(ic)
            txt = QLabel(e["pesan"], row)
            txt.setObjectName("activityText")
            h.addWidget(txt, 1)
            jam = QLabel(e["waktu"], row)
            jam.setObjectName("activityTime")
            h.addWidget(jam)
            lay.addWidget(row)


    def _hapus_inline_styles(self, *widgets):
        """Bersihkan stylesheet inline (terang-statis) dari halaman & turunannya
        agar seluruh tampilan mengikuti tema global (light/dark)."""
        for w in widgets:
            if w is None:
                continue
            try:
                w.setStyleSheet("")
                for child in w.findChildren(QWidget):
                    try:
                        child.setStyleSheet("")
                    except Exception:
                        pass
            except Exception:
                pass

    def _normalisasi_urutan_halaman(self):
        """Pastikan urutan halaman di stackedWidget sesuai kontrak navigasi."""
        sw = getattr(self, "stackedWidget", None)
        if sw is None:
            return

        urutan = [
            ("pageDashboard", 0),
            ("pageKelas", 1),
            ("pageJadwal", 2),
            ("pageMengajar", 3),
            ("pageLaporan", 4),
            ("pagePerangkat", 5),
            ("pagePengaturan", 6),
        ]

        for name, idx in urutan:
            page = getattr(self, name, None)
            if page is None:
                continue

            current_index = sw.indexOf(page)
            if current_index == idx:
                continue
            if current_index >= 0:
                sw.removeWidget(page)
            sw.insertWidget(idx, page)

    def _rapikan_halaman(self):
        """Normalisasi margin/spacing halaman lain (bukan dashboard)."""
        for name in ("pageKelas", "pageMengajar",
                     "pageLaporan", "pagePengaturan"):
            pg = getattr(self, name, None)
            lay = pg.layout() if pg is not None else None
            if lay is not None:
                lay.setContentsMargins(0, 0, 0, 0)
                lay.setSpacing(16)

        # Pastikan QSS background halaman benar-benar dilukis (QWidget polos
        # hanya melukis background stylesheet jika WA_StyledBackground aktif).
        for name in ("pageDashboard", "pageKelas", "pageMengajar",
                     "pageLaporan", "pagePerangkat", "pagePengaturan"):
            pg = getattr(self, name, None)
            if pg is not None:
                pg.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        sw = getattr(self, "stackedWidget", None)
        if sw is not None:
            sw.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        # Bersihkan stylesheet inline terang-statis dari .ui agar tema
        # global (light/dark) berlaku konsisten di SEMUA halaman.
        self._hapus_inline_styles(
            getattr(self, "stackedWidget", None),
            getattr(self, "pageDashboard", None),
            getattr(self, "pageKelas", None),
            getattr(self, "pageMengajar", None),
            getattr(self, "pageLaporan", None),
            getattr(self, "pagePerangkat", None),
            getattr(self, "pagePengaturan", None),
        )

        self._rapikan_kelas()
        self._rapikan_mengajar()
        self._rapikan_laporan()
        self._rapikan_pengaturan()

    def _rapikan_kelas(self):
        cari = getattr(self, "inputCariKelas", None)
        if cari is not None:
            cari.setFixedWidth(260)
            cari.setMinimumHeight(40)
            cari.setPlaceholderText("Cari kelas / mata pelajaran...")
        btn = getattr(self, "btnBuatKelas", None)
        if btn is not None:
            btn.setMinimumHeight(40)
            btn.setIcon(app_icon("plus", "#FFFFFF", 16))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
        combo = getattr(self, "comboFilterSemester", None)
        if combo is not None:
            combo.setMinimumHeight(38)
            combo.setFixedWidth(180)

    def _rapikan_mengajar(self):
        """Toolbar Absensi + form Materi/Catatan, robusto e idempotente.

        Il layout .ui originale usa QGridLayout annidato con sub-QHBoxLayout;
        estrarre con QLayoutItem.widget() perde i widget dentro i sub-layout.
        Qui raccogliamo i widget per objectName (riferimenti stabili) e
        ricostruiamo un'unica barra lineare leggibile, una sola volta.
        """
        p = theme.palette()
        gaya_lbl = (f"color:{p['MUTED']}; font-size:11px; font-weight:700;"
                    "background:transparent;")

        ff = getattr(self, "frameFilterMengajar", None)
        if ff is not None and not getattr(self, "_absensi_toolbar_siap", False):
            old = ff.layout()
            combo_k = getattr(self, "comboPilihKelas", None)
            combo_p = getattr(self, "comboPertemuan", None)
            mulai = getattr(self, "btnMulaiSesi", None)
            for lbl in (getattr(self, "label_3", None),
                        getattr(self, "label_5", None)):
                if lbl is not None:
                    lbl.hide()
            if old is not None:
                _tmp = QWidget()
                _tmp.setLayout(old)
                _tmp.deleteLater()

            bar = QHBoxLayout(ff)
            bar.setContentsMargins(16, 12, 16, 12)
            bar.setSpacing(10)

            for c in (combo_k, combo_p):
                if c is not None:
                    if hasattr(c, "setMinimumHeight"):
                        c.setMinimumHeight(40)
                    c.setMinimumWidth(190)
                    c.setParent(ff)
                    bar.addWidget(c)
            bar.addSpacing(8)

            mc = getattr(self, "mengajar_ctrl", None)
            semua = getattr(mc, "btnSemuaHadir", None) if mc is not None else None
            if semua is not None:
                semua.setParent(ff)
                bar.addWidget(semua)
            bar.addSpacing(8)

            if mulai is not None:
                mulai.setMinimumHeight(40)
                mulai.setParent(ff)
                bar.addWidget(mulai)
            bar.addStretch()
            self._absensi_toolbar_siap = True

        fi = getattr(self, "frameFormInput", None)
        if fi is not None and not getattr(self, "_absensi_form_siap", False):
            old = fi.layout()
            materi = getattr(self, "inputMateri", None)
            catatan = getattr(self, "inputMateri_2", None)
            lbl_m = getattr(self, "labelMateri", None)
            lbl_c = getattr(self, "inputCatatanJurnal", None)
            if lbl_c is not None:
                lbl_c.setText("Catatan / Jurnal")
            if old is not None:
                _tmp = QWidget()
                _tmp.setLayout(old)
                _tmp.deleteLater()

            bar = QHBoxLayout(fi)
            bar.setContentsMargins(16, 12, 16, 12)
            bar.setSpacing(14)

            kol_kiri = QVBoxLayout()
            kol_kiri.setSpacing(4)
            if lbl_m is not None:
                lbl_m.setStyleSheet(gaya_lbl)
                kol_kiri.addWidget(lbl_m)
            if materi is not None:
                materi.setMinimumHeight(40)
                materi.setParent(fi)
                kol_kiri.addWidget(materi)
            bar.addLayout(kol_kiri, 3)

            kol_kanan = QVBoxLayout()
            kol_kanan.setSpacing(4)
            if lbl_c is not None:
                lbl_c.setStyleSheet(gaya_lbl)
                kol_kanan.addWidget(lbl_c)
            if catatan is not None:
                catatan.setMinimumHeight(40)
                catatan.setParent(fi)
                kol_kanan.addWidget(catatan)
            bar.addLayout(kol_kanan, 2)
            self._absensi_form_siap = True

        # Ikon tombol aksi (warna putih pada tombol solid)
        mulai = getattr(self, "btnMulaiSesi", None)
        if mulai is not None:
            mulai.setIcon(app_icon("play", "#FFFFFF", 16))
        simpan = getattr(self, "btnSimpanAbsensi", None)
        if simpan is not None:
            simpan.setIcon(app_icon("save", "#FFFFFF", 16))

    def _lay_laporan_toolbar(self, page_w: int):
        """[RESPONSIVE] Dispone i controlli filtro/export della toolbar Laporan
        in base alla larghezza REALE della pagina (non della finestra).

        Idempotente: estrae TUTTI i widget (anche dai sub-layout) e li
        riposiziona in wide/medium/narrow. I widget NON vengono mai ricreati
        né distrutti: prima di eliminare un vecchio layout li ri-parentiamo a
        frame_3 così il wrapper temporaneo non li trascina via.
        """
        ff = getattr(self, "frame_3", None)
        if ff is None:
            return
        combo_kelas = getattr(self, "comboLapKelas", None)
        combo_bulan = getattr(self, "comboLapBulan", None)
        combo_tahun = getattr(self, "comboLapBulanYear", None)
        lbl_kelas = getattr(self, "label_6", None)
        lbl_bulan = getattr(self, "label_7", None)
        btn_tamp = getattr(self, "btnTampilkan", None)
        btn_excel = getattr(self, "btnExportExcel", None)
        btn_pdf = getattr(self, "btnCetakPDF", None)
        noti = (lbl_kelas, combo_kelas, lbl_bulan, combo_bulan, combo_tahun,
                btn_tamp, btn_excel, btn_pdf)

        old = ff.layout()
        if old is not None:
            # Riparenta i widget noti a frame_3 PRIMA di distruggere il layout
            # (evita che il wrapper temporaneo li elimini insieme ai sub-layout).
            for w in noti:
                if w is not None:
                    w.setParent(ff)
            # Estrai anche qualsiasi altro widget dai sub-layout annidati
            def _estrai(lay):
                for i in range(lay.count() - 1, -1, -1):
                    it = lay.itemAt(i)
                    if it is None:
                        continue
                    w_ = it.widget()
                    if w_ is not None:
                        w_.setParent(ff)
                        continue
                    sub = it.layout()
                    if sub is not None:
                        _estrai(sub)
            _estrai(old)
            _tmp = QWidget()
            _tmp.setLayout(old)
            _tmp.deleteLater()

        wide = page_w >= 1200
        medium = page_w >= 1000

        if wide:
            root = QHBoxLayout(ff)
            root.setContentsMargins(16, 10, 16, 10)
            root.setSpacing(10)
            for w in noti:
                if w is None:
                    continue
                if w in (btn_excel, btn_pdf):
                    continue
                root.addWidget(w)
            root.addStretch()
            if btn_excel is not None:
                root.addWidget(btn_excel)
            if btn_pdf is not None:
                root.addWidget(btn_pdf)
        elif medium:
            root = QVBoxLayout(ff)
            root.setContentsMargins(16, 10, 16, 10)
            root.setSpacing(8)
            riga1 = QHBoxLayout()
            riga1.setSpacing(10)
            for w in noti:
                if w is None:
                    continue
                if w in (btn_excel, btn_pdf):
                    continue
                riga1.addWidget(w)
            riga1.addStretch()
            root.addLayout(riga1)
            riga2 = QHBoxLayout()
            riga2.setSpacing(10)
            if btn_excel is not None:
                riga2.addWidget(btn_excel)
            if btn_pdf is not None:
                riga2.addWidget(btn_pdf)
            riga2.addStretch()
            root.addLayout(riga2)
        else:  # narrow
            root = QVBoxLayout(ff)
            root.setContentsMargins(16, 10, 16, 10)
            root.setSpacing(8)
            riga1 = QHBoxLayout()
            riga1.setSpacing(10)
            for c in (combo_kelas, combo_bulan, combo_tahun):
                if c is not None:
                    riga1.addWidget(c)
            root.addLayout(riga1)
            if btn_tamp is not None:
                root.addWidget(btn_tamp)
            riga2 = QHBoxLayout()
            riga2.setSpacing(10)
            if btn_excel is not None:
                riga2.addWidget(btn_excel)
            if btn_pdf is not None:
                riga2.addWidget(btn_pdf)
            root.addLayout(riga2)

    def _rapikan_laporan(self):
        pg = getattr(self, "pageLaporan", None)
        page_w = getattr(pg, "width", lambda: 0)()
        if pg is not None:
            layout = pg.layout()
            if layout is not None:
                layout.setContentsMargins(0, 0, 0, 0)
                layout.setSpacing(16)

        filter_frame = getattr(self, "frame_3", None)
        if filter_frame is not None:
            filter_frame.setMinimumHeight(66)
            filter_frame.setSizePolicy(
                QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
            if not getattr(self, "_laporan_toolbar_extract_siap", False):
                # Estrai i widget una sola volta dai sub-layout .ui
                for w in (getattr(self, "label_6", None),
                          getattr(self, "comboLapKelas", None),
                          getattr(self, "label_7", None),
                          getattr(self, "comboLapBulan", None),
                          getattr(self, "comboLapBulanYear", None),
                          getattr(self, "btnTampilkan", None),
                          getattr(self, "btnExportExcel", None),
                          getattr(self, "btnCetakPDF", None)):
                    if w is not None:
                        w.setParent(filter_frame)
                old = filter_frame.layout()
                if old is not None:
                    _tmp = QWidget()
                    _tmp.setLayout(old)
                    _tmp.deleteLater()
                # rimuovi spacer rimanenti
                self._laporan_toolbar_extract_siap = True
            self._lay_laporan_toolbar(page_w)

        for nm in ("lblAngkaStat1", "lblAngkaStat2", "lblAngkaStat3"):
            f = getattr(self, nm, None)
            if f is not None:
                f.setMinimumHeight(92)
                f.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

        for nm in ("lblAngkaStat1", "lblAngkaStat2", "lblAngkaStat3"):
            f = getattr(self, nm, None)
            if f is not None:
                f.setMinimumHeight(92)
                f.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

        table_card = getattr(self, "cardTabelLaporan", None)
        if table_card is not None:
            table_layout = table_card.layout()
            if table_layout is not None:
                table_layout.setContentsMargins(12, 12, 12, 12)
            table_card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        p = theme.palette()
        for nm, ik, col in (
            ("btnTampilkan", "chart", "#FFFFFF"),
            ("btnExportExcel", "download", p["SUCCESS"]),
            ("btnCetakPDF", "printer", p["PRIMARY"]),
        ):
            b = getattr(self, nm, None)
            if b is not None:
                b.setMinimumHeight(38)
                b.setCursor(Qt.CursorShape.PointingHandCursor)
                b.setIcon(app_icon(ik, col, 16))

        for nm in ("comboLapKelas", "comboLapBulan"):
            combo = getattr(self, nm, None)
            if combo is not None:
                combo.setMinimumHeight(38)
                combo.setMinimumWidth(150)

        table = getattr(self, "tableRekap", None)
        if table is not None:
            table.setAlternatingRowColors(True)
            table.setWordWrap(False)
            table.setMinimumHeight(260)
            table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
            table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
            table.verticalHeader().setDefaultSectionSize(36)

    def _rapikan_pengaturan(self):
        """Rapikan halaman Pengaturan: layout + ikon mengikuti tema global."""
        pg = getattr(self, "pagePengaturan", None)
        h = pg.layout() if pg is not None else None
        if h is not None:
            h.setSpacing(18)
            h.setContentsMargins(24, 20, 24, 24)

        subtitle = getattr(self, "lblSubjudulPengaturan", None)
        if subtitle is None and pg is not None and h is not None:
            subtitle = QLabel("Kelola profil, keamanan, tampilan, dan data aplikasi Anda.")
            subtitle.setObjectName("lblSubjudulPengaturan")
            subtitle.setWordWrap(True)
            subtitle.setAlignment(Qt.AlignmentFlag.AlignLeft)
            self.lblSubjudulPengaturan = subtitle
            h.insertWidget(1, subtitle)
        elif subtitle is not None:
            subtitle.setText("Kelola profil, keamanan, tampilan, dan data aplikasi Anda.")
            subtitle.setWordWrap(True)
        else:
            subtitle = None

        p = theme.palette()  # palet tema aktif (light/dark)
        for name, text in (
            ("label_14", "Profil Pengajar"),
            ("label_19", "Keamanan & Data"),
            ("label_20", "GuruPro 1.0.0"),
        ):
            label = getattr(self, name, None)
            if label is not None:
                label.setText(text)

        for name in ("cardProfil", "cardSystem"):
            card = getattr(self, name, None)
            if card is not None:
                card.setSizePolicy(
                    QSizePolicy.Policy.Expanding,
                    QSizePolicy.Policy.Preferred,
                )
                card_layout = card.layout()
                if card_layout is not None:
                    card_layout.setContentsMargins(20, 18, 20, 20)
                    card_layout.setSpacing(12)

        ganti_foto = getattr(self, "btnGantiFoto", None)
        simpan = getattr(self, "btnSimpanProfil", None)
        ganti_pass = getattr(self, "btnGantiPass", None)
        backup = getattr(self, "btnBackupData", None)
        reset = getattr(self, "btnResetApp", None)

        for b in (ganti_foto, simpan, ganti_pass, backup, reset):
            if b is not None:
                b.setCursor(Qt.CursorShape.PointingHandCursor)
                b.setMinimumHeight(40)
                b.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        if ganti_foto is not None:
            ganti_foto.setIcon(app_icon("camera", p["PRIMARY"], 16))
        if simpan is not None:
            simpan.setIcon(app_icon("save", "#FFFFFF", 16))
        if ganti_pass is not None:
            ganti_pass.setIcon(app_icon("lock", p["MUTED"], 16))
        if backup is not None:
            backup.setIcon(app_icon("download", p["MUTED"], 16))
        if reset is not None:
            reset.setIcon(app_icon("trash", p["ERROR"], 16))

        # [UI] Raggruppamento visivo della card "Keamanan & Data" in
        # sezioni KEAMANAN / DATA / ZONA BERBAHAYA (solo etichette + spaziatura,
        # handler/business logic invariati). Idempotente per chiamate ripetute.
        if not getattr(self, "_pengaturan_caption_siap", False):
            sys_card = getattr(self, "cardSystem", None)
            cl = sys_card.layout() if sys_card is not None else None
            if cl is not None:
                cap_ganti = QLabel("KEAMANAN")
                cap_ganti.setObjectName("sectionCaption")
                cap_backup = QLabel("DATA")
                cap_backup.setObjectName("sectionCaption")
                cap_reset = QLabel("ZONA BERBAHAYA")
                cap_reset.setObjectName("sectionCaption")
                cap_reset.setStyleSheet(
                    f"color:{p['ERROR']}; font-size:11px; font-weight:800; "
                    "letter-spacing:.5px; background:transparent;")
                idx = cl.indexOf(getattr(self, "btnGantiPass", None))
                if idx >= 0:
                    cl.insertWidget(idx, cap_ganti)
                idx = cl.indexOf(getattr(self, "btnBackupData", None))
                if idx >= 0:
                    cl.insertWidget(idx, cap_backup)
                idx = cl.indexOf(getattr(self, "btnResetApp", None))
                if idx >= 0:
                    cl.insertWidget(idx, cap_reset)
                # spinge la versione in fondo, assorbendo lo spazio residuo
                idx = cl.indexOf(getattr(self, "label_20", None))
                if idx >= 0:
                    cl.insertStretch(idx, 1)
            self._pengaturan_caption_siap = True

        for name, placeholder in (
            ("inputEditNama", "Masukkan nama lengkap"),
            ("inputEditMapel", "Masukkan mata pelajaran"),
        ):
            field = getattr(self, name, None)
            if field is not None:
                field.setMinimumHeight(38)
                field.setPlaceholderText(placeholder)
        nip = getattr(self, "inputEditNIP", None)
        if nip is not None:
            nip.setMinimumHeight(38)

        if subtitle is not None:
            subtitle.setProperty("type", "subtitle")

    def _bangun_page_jadwal(self):
        """Membuat halaman Jadwal ringkas sebagai bagian global shell."""
        sw = getattr(self, "stackedWidget", None)
        if sw is None:
            return

        page = getattr(self, "pageJadwal", None)
        if page is None:
            page = QWidget()
            page.setObjectName("pageJadwal")
            self.pageJadwal = page
            try:
                sw.insertWidget(2, page)
            except Exception:
                sw.addWidget(page)

        # Konten halaman dibangun oleh JadwalController.setup_halaman_jadwal().
        return

        # Header/toolbar placeholder lama dihapus; konten dibangun JadwalController.

    def setup_navigasi(self):
        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)

        nav_mapping = [
            ("btnNavDashboard", 0),
            ("btnNavKelas", 1),
            ("btnNavJadwal", 2),
            ("btnNavMengajar", 3),
            ("btnNavLaporan", 4),
            ("btnPerangkat", 5),
            ("btnNavPengaturan", 6),
        ]

        for btn_name, idx in nav_mapping:
            if hasattr(self, btn_name):
                btn = getattr(self, btn_name)
                self.nav_group.addButton(btn)
                btn.setCheckable(True)
                btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
                btn.clicked.connect(
                    lambda _, page_idx=idx: self.pindah_halaman(page_idx))

        if hasattr(self, "btnNavKeluar"):
            self.btnNavKeluar.setCheckable(False)
            self.btnNavKeluar.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            self.btnNavKeluar.clicked.connect(self.logout)

    def pindah_halaman(self, index: int):
        pages = [
            getattr(self, "pageDashboard", None),
            getattr(self, "pageKelas", None),
            getattr(self, "pageJadwal", None),
            getattr(self, "pageMengajar", None),
            getattr(self, "pageLaporan", None),
            getattr(self, "pagePerangkat", None),
            getattr(self, "pagePengaturan", None),
        ]

        target_page = pages[index] if index < len(pages) else None
        sw = getattr(self, "stackedWidget", None)
        if target_page and sw is not None:
            # Judul topbar dinamis mengikuti halaman aktif
            if hasattr(self, "pageTitle"):
                self.pageTitle.setText(JUDUL_HALAMAN.get(index, ""))
            # Transisi fade halus 180ms (tidak memblokir input)
            try:
                eff = QGraphicsOpacityEffect(sw)
                an = QPropertyAnimation(eff, b"opacity", sw)
                an.setDuration(180)
                an.setStartValue(0.35)
                an.setEndValue(1.0)
                an.setEasingCurve(QEasingCurve.Type.OutCubic)
                sw.setGraphicsEffect(eff)
                an.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)
            except Exception:
                pass
            sw.setCurrentWidget(target_page)

        # Trigger fetch data per index
        if index == 0:
            self.dashboard_ctrl.muat_data_dashboard()
        elif index == 1:
            self.kelas_ctrl.muat_data_database()
        elif index == 2:
            # [INTEGRASI] Halaman Jadwal: muat agenda dari data kelas
            self.jadwal_ctrl.muat_halaman_jadwal()
        elif index == 3:
            # [UX] Buka halaman Mengajar -> kelas & data absensi langsung dimuat
            self.mengajar_ctrl.muat_halaman_otomatis()
        elif index == 4:
            self.laporan_ctrl.muat_list_kelas()
        elif index == 5:
            self.perangkat_ctrl.muat_daftar_perangkat()
        elif index == 6:
            self.pengaturan_ctrl.muat_data_profil()

    def logout(self):
        konfirmasi = QMessageBox.question(
            self,
            "Keluar",
            "Yakin ingin keluar?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if konfirmasi == QMessageBox.StandardButton.Yes:
            if hasattr(database, "auth_service") and hasattr(database.auth_service, "logout"):
                database.auth_service.logout()
            self.login = LoginWindow()
            self.login.show()
            self.close()

    def resizeEvent(self, ev):
        """[RESPONSIVE LAPORAN] Al resize della finestra ricalcola la toolbar
        Laporan in base alla larghezza REALE della pagina (dopo la sidebar).
        Solo layout: nessun refetch/ricreazione dei dati."""
        try:
            lay = getattr(self, "_lay_laporan_toolbar", None)
            if lay is not None:
                pg = getattr(self, "pageLaporan", None)
                if pg is not None:
                    w = pg.width()
                    if w > 0:
                        lay(w)
        except Exception:
            pass
        return super().resizeEvent(ev)


# ==========================================================
# KOORDINASI SPLASH ↔ BACKEND ↔ LOGIN
# ==========================================================
def _coba_tampilkan_login(state, window_holder, status=None, timer=None):
    """Tampilkan login hanya jika animasi splash selesai DAN backend siap."""
    if not state.get("splash_done"):
        return
    if status is not None and not status.get("selesai"):
        return
    if timer is not None:
        try:
            timer.stop()
        except Exception:
            pass
    if status is None or status.get("siap", True):
        print("SYSTEM: Backend lokal siap.")
    else:
        print("WARNING: Backend lokal belum merespons. Aplikasi tetap dibuka.")
    win = window_holder.get("login")
    if win is not None and not win.isVisible():
        win.show()


# ==========================================================
# ENTRY POINT
# ==========================================================
if __name__ == "__main__":
    # 0. [KONSOL] Pastikan emoji/karakter unicode aman dicetak di terminal apa
    #    pun (mencegah UnicodeEncodeError pada codepage Windows non-UTF8).
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    # 1. QApplication dibuat lebih dulu agar ada feedback visual sejak awal
    app = QApplication(sys.argv)

    # [UI/UX] Terapkan tema Modern Academic SaaS (light/dark tersimpan)
    theme.apply(app)

    try:
        icon_path = resource_path(os.path.join("asset", "logo.ico"))
        if os.path.exists(icon_path):
            app.setWindowIcon(QIcon(icon_path))
    except Exception:
        pass

    # 2. Splash animasi "KNOWLEDGE IN MOTION" (~3.2s, klik untuk skip)
    state = {"splash_done": False}
    window_holder = {"login": None}

    splash = splash_mod.tampilkan(
        on_selesai=lambda: (state.__setitem__("splash_done", True),
                            _coba_tampilkan_login(state, window_holder)))

    # 3. Mulai backend lokal bila perlu (non-blocking, berjalan di thread)
    _start_backend_if_needed()

    # 4. Siapkan jendela login di belakang splash screen
    window = LoginWindow()
    window_holder["login"] = window

    # 5. Tunggu backend siap secara non-blocking
    lokal_mode = BASE_URL.startswith(("http://127.0.0.1", "http://localhost"))
    status = {"siap": not lokal_mode, "selesai": not lokal_mode}

    def _tunggu_backend():
        if lokal_mode:
            for _ in range(40):
                if _is_backend_ready(BASE_URL, timeout=1.0):
                    status["siap"] = True
                    break
                time.sleep(0.5)
        status["selesai"] = True

    threading.Thread(target=_tunggu_backend, daemon=True,
                     name="GuruProBackendWait").start()

    poll_timer = QTimer(app)
    poll_timer.timeout.connect(lambda: _coba_tampilkan_login(
        state, window_holder, status=status, timer=poll_timer))
    poll_timer.start(200)

    sys.exit(app.exec())