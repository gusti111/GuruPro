from PySide6.QtWidgets import (QLabel, QPushButton, QFrame, QVBoxLayout, 
                             QHBoxLayout, QLineEdit, QComboBox,
                             QDialog, QMessageBox, QFileDialog,
                             QProgressBar, QWidget)
from PySide6.QtCore import Qt
from services import database_service as database
from controllers.workers import run_async
from ui.icons import icon as app_icon, pixmap as app_icon_pixmap
from ui import theme
from datetime import datetime
import os

def proses_file_excel(id_kelas, file_path):
    """[ASYNC] Baca & validasi Excel lalu kirim massal ke server.

    Dijalankan di background thread (workers.run_async);
    mengembalikan tuple (success, message) atau melempar Exception.
    """
    import pandas as pd

    if os.path.getsize(file_path) > 5 * 1024 * 1024:  # 5 MB
        raise ValueError("Ukuran file Excel tidak boleh melebihi 5 MB.")

    df = pd.read_excel(file_path, dtype={'nis': str})
    df.columns = df.columns.str.lower()

    if 'nis' not in df.columns or 'nama' not in df.columns:
        raise ValueError("File Excel harus memiliki kolom 'nis' dan 'nama'.")

    df = df.dropna(subset=['nis', 'nama'])
    list_siswa = df.to_dict(orient='records')

    if not list_siswa:
        raise ValueError(
            "Tidak ada data siswa yang valid ditemukan di dalam file.")

    if len(list_siswa) > 200:
        raise ValueError(
            "Jumlah siswa dalam satu file tidak boleh melebihi 200.")

    return database.secure_simpan_daftar_siswa_massal(id_kelas, list_siswa)

class KelasController:
    def __init__(self, main_window):
        self.main = main_window
        self.dataset_kelas = [] 
        self._pesan_error = None 

    def setup_halaman_kelas(self):
        """Menghubungkan elemen UI statis dari Qt Designer"""
        try:
            # Hubungkan tombol "+ Buat Kelas Baru" di header
            # (controller dibuat sekali per sesi login, tak perlu disconnect manual)
            self.main.btnBuatKelas.clicked.connect(self.aksi_buat_kelas)
            
            # 3. Filter & Pencarian
            self.main.inputCariKelas.textChanged.connect(self.refresh_tampilan)
            self.main.comboFilterSemester.currentIndexChanged.connect(self.refresh_tampilan)

            if self.main.comboFilterSemester.count() == 0:
                self.main.comboFilterSemester.addItems(["Semua Semester", "Ganjil", "Genap"])

            # [PENTING] Baris ini DIHAPUS agar tidak freeze saat start up.
            # Data hanya akan dimuat saat tombol sidebar "Data Kelas" diklik.
            # self.muat_data_database() 
            
        except Exception as e:
            print(f"⚠️ Error Setup Kelas: {e}")

    def muat_data_database(self):
        """[ASYNC] Ambil data kelas di background thread agar UI tidak membeku."""
        if not self.main.user: return

        # Tampilkan placeholder loading di area konten
        container = self.main.scrollContentKelas
        layout = container.layout()
        if layout:
            while layout.count():
                item = layout.takeAt(0)
                if item.widget(): item.widget().deleteLater()
            lbl = QLabel("Memuat daftar kelas...")
            lbl.setStyleSheet(
                f"color: {theme.palette()['MUTED']}; font-size: 14px; border: none;")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(lbl)

        self._thread_kelas = run_async(
            database.secure_ambil_daftar_kelas,
            self._terima_data_kelas,
            self._gagal_muat_kelas,
        )

    def _terima_data_kelas(self, data):
        """Callback sukses (di main thread via sinyal)."""
        self.dataset_kelas = data or []
        self._pesan_error = None
        # Bagikan cache ke halaman lain (Mengajar/Laporan) agar tidak fetch ulang
        try:
            self.main._kelas_cache = list(self.dataset_kelas)
        except Exception:
            pass
        self.refresh_tampilan()

    def _gagal_muat_kelas(self, pesan):
        print(f"[-] Gagal memuat daftar kelas: {pesan}")
        self.dataset_kelas = []
        self._pesan_error = pesan
        self.refresh_tampilan()
    
    def refresh_tampilan(self):
        """Render Kartu Kelas secara dinamis ke dalam scrollContentKelas"""
        container = self.main.scrollContentKelas
        layout = container.layout()
        if not layout:
            layout = QVBoxLayout(container)
            container.setLayout(layout)
            layout.setContentsMargins(4, 4, 4, 4)
            layout.setSpacing(16)
        
        # Hapus kartu lama agar tidak tumpang tindih
        while layout.count():
            item = layout.takeAt(0)
            if item.widget(): item.widget().deleteLater()

        # [ERROR STATE] Gagal memuat -> pesan jelas + tombol Coba Lagi
        if self._pesan_error:
            self._tampilkan_empty_kelas(
                layout,
                "Gagal memuat kelas",
                "Periksa koneksi lalu coba lagi.",
                error=True,
            )
            return

        keyword = self.main.inputCariKelas.text().lower()
        filter_sem = self.main.comboFilterSemester.currentText()

        # Filter data
        data_tampil = [d for d in self.dataset_kelas if 
                       (filter_sem == "Semua Semester" or d.get('semester') == filter_sem) and
                       (keyword in d.get('nama_kelas', '').lower() or keyword in d.get('mata_pelajaran', '').lower())]

        # [REAL DATA] Agregat aktual dari dataset (bukan angka dummy).
        total_siswa = sum(int(d.get('jumlah_siswa', 0) or 0)
                          for d in self.dataset_kelas)
        if self.dataset_kelas:
            teks_total = f"Menampilkan {len(data_tampil)} dari {len(self.dataset_kelas)} kelas"
            if total_siswa:
                teks_total += f" \u00b7 {total_siswa} siswa"
        else:
            teks_total = "Tidak ada kelas"
        try:
            self.main.lblTotalKelas.setText(teks_total)
        except Exception:
            pass

        if not self.dataset_kelas:
            # [EMPTY STATE] Belum ada kelas sama sekali
            self._tampilkan_empty_kelas(
                layout,
                "Belum ada kelas",
                "Buat kelas pertama untuk mulai mengelola pembelajaran Anda.",
                cta=True,
            )
        elif not data_tampil:
            # [EMPTY STATE] Kelas ada, tapi tidak cocok dengan pencarian/filter
            self._tampilkan_empty_kelas(
                layout,
                "Tidak ada kelas yang cocok",
                "Coba ubah kata kunci atau filter semester.",
                reset_filter=True,
            )
        else:
            for data in reversed(data_tampil):
                card = self.buat_kartu_ui(data)
                layout.addWidget(card)
            layout.addStretch()

    def _tampilkan_empty_kelas(self, layout, judul, deskripsi, cta=False, error=False,
                               reset_filter=False):
        """Empty/error state kompak & proporsional (tidak memenuhi layar)."""
        wrap = QWidget()
        wrap.setStyleSheet("background: transparent;")
        h = QHBoxLayout(wrap)
        h.setContentsMargins(0, 0, 0, 0)
        h.addStretch()

        empty = QFrame()
        empty.setObjectName("kelasEmptyBox")
        empty.setMaximumWidth(480)
        empty.setMinimumHeight(168)
        p = theme.palette()
        empty.setStyleSheet(
            f"QFrame#kelasEmptyBox {{ background-color: {p['SURFACE']};"
            f" border: 1px dashed {p['BORDER']}; border-radius: 14px; }}")
        empty_layout = QVBoxLayout(empty)
        empty_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_layout.setSpacing(8)

        icon = QLabel()
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setPixmap(app_icon_pixmap("book-open", p["MUTED"], 24))
        icon.setFixedSize(44, 44)
        icon.setStyleSheet(
            f"background: transparent; border: 1px solid {p['BORDER']}; border-radius: 12px;")

        title = QLabel(judul)
        title.setObjectName("kelasEmpty")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        desc = QLabel(deskripsi)
        desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        desc.setWordWrap(True)
        desc.setStyleSheet(f"color: {p['MUTED']}; font-size: 12.5px; background: transparent;")

        empty_layout.addWidget(icon)
        empty_layout.addWidget(title)
        empty_layout.addWidget(desc)

        if cta:
            btn = QPushButton("+ Buat Kelas Baru")
            btn.setObjectName("btnPrimary")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(self.aksi_buat_kelas)
            empty_layout.addWidget(btn)
        elif error:
            btn = QPushButton("Coba Lagi")
            btn.setObjectName("btnSecondary")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(self.muat_data_database)
            empty_layout.addWidget(btn)
        elif reset_filter:
            btn = QPushButton("Reset Filter")
            btn.setObjectName("btnSecondary")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(self.reset_filter_kelas)
            empty_layout.addWidget(btn)

        h.addWidget(empty)
        h.addStretch()
        layout.addWidget(wrap)
        layout.addStretch()

    def reset_filter_kelas(self):
        """Kembalikan pencarian & filter semester ke kondisi awal, lalu render ulang."""
        try:
            self.main.inputCariKelas.clear()
        except Exception:
            pass
        try:
            self.main.comboFilterSemester.setCurrentIndex(0)  # "Semua Semester"
        except Exception:
            pass
        self.refresh_tampilan()

    def buat_kartu_ui(self, data):
        """Membangun kartu kelas yang lebih informatif dan konsisten."""
        card = QFrame()
        card.setMinimumHeight(178)
        card.setObjectName("kelasCard")

        main_layout = QHBoxLayout(card)
        main_layout.setContentsMargins(14, 14, 14, 14)
        main_layout.setSpacing(16)

        accent = QFrame()
        accent.setObjectName("kelasAccent")
        accent.setFixedWidth(6)
        accent.setFixedHeight(132)
        main_layout.addWidget(accent)

        info_v = QVBoxLayout()
        info_v.setSpacing(6)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        lbl_mapel = QLabel(data.get('mata_pelajaran', 'Mapel'))
        lbl_mapel.setObjectName("kelasMapel")
        lbl_status = QLabel("Aktif")
        lbl_status.setObjectName("kelasStatusChip")
        lbl_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.addWidget(lbl_mapel)
        header.addStretch()
        header.addWidget(lbl_status)
        info_v.addLayout(header)

        judul_kelas = data.get('nama_kelas', 'Kelas')
        sem_kelas = data.get('semester') or ''
        lbl_kelas = QLabel(f"{judul_kelas} \u00b7 {sem_kelas}" if sem_kelas else judul_kelas)
        lbl_kelas.setObjectName("kelasMeta")
        info_v.addWidget(lbl_kelas)

        meta_row = QHBoxLayout()
        meta_row.setSpacing(18)
        info_w = QWidget(); info_w_layout = QHBoxLayout(info_w); info_w_layout.setContentsMargins(0,0,0,0); info_w_layout.setSpacing(8)
        icon_users = QLabel()
        icon_users.setPixmap(app_icon_pixmap("users", "#64748B", 12))
        icon_users.setStyleSheet("background: transparent;")
        jumlah_siswa = QLabel(f"{data.get('jumlah_siswa', 0)} Siswa")
        jumlah_siswa.setObjectName("kelasMetricValue")
        info_w_layout.addWidget(icon_users)
        info_w_layout.addWidget(jumlah_siswa)
        info_w.setLayout(info_w_layout)

        info_d = QWidget(); info_d_layout = QHBoxLayout(info_d); info_d_layout.setContentsMargins(0,0,0,0); info_d_layout.setSpacing(8)
        icon_cal = QLabel()
        icon_cal.setPixmap(app_icon_pixmap("calendar", "#64748B", 12))
        icon_cal.setStyleSheet("background: transparent;")
        jadwal = QLabel(data.get('jadwal') or "Jadwal belum tersedia")
        jadwal.setObjectName("kelasMetricValue")
        info_d_layout.addWidget(icon_cal)
        info_d_layout.addWidget(jadwal)
        info_d.setLayout(info_d_layout)

        meta_row.addWidget(info_w)
        meta_row.addWidget(info_d)
        info_v.addLayout(meta_row)

        progress_wrap = QWidget(); progress_layout = QVBoxLayout(progress_wrap); progress_layout.setContentsMargins(0, 0, 0, 0); progress_layout.setSpacing(6)
        progress_label = QLabel("Pertemuan")
        progress_label.setObjectName("kelasMetricLabel")
        progress_bar = QProgressBar()
        progress_bar.setObjectName("kelasProgress")
        progress_bar.setRange(0, 16)
        progress_bar.setValue(0)
        progress_bar.setTextVisible(False)
        progress_meta = QLabel("Memuat...")
        progress_meta.setObjectName("kelasMetricValue")
        progress_layout.addWidget(progress_label)
        progress_layout.addWidget(progress_bar)
        progress_layout.addWidget(progress_meta)
        info_v.addWidget(progress_wrap)

        summary_row = QHBoxLayout()
        summary_row.setSpacing(0)
        attendance_label = QLabel("Kehadiran \u2014")
        attendance_label.setObjectName("kelasMetricValue")
        attendance_label.setStyleSheet(
            f"color: {theme.palette()['SUCCESS']}; font-size: 12px; font-weight: 700; background: transparent;")
        summary_row.addWidget(attendance_label)
        summary_row.addStretch()
        info_v.addLayout(summary_row)

        # [REAL DATA] Muat ringkasan pertemuan & kehadiran secara async (bila tersedia).
        self._muat_ringkasan_kelas(data, progress_bar, progress_meta, attendance_label)

        main_layout.addLayout(info_v)

        action_col = QVBoxLayout(); action_col.setSpacing(8)
        action_col.setContentsMargins(0, 0, 0, 0)
        btn_masuk = QPushButton("Masuk Kelas")
        btn_masuk.setObjectName("btnPrimary")
        btn_masuk.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_masuk.setMinimumWidth(150)
        btn_masuk.setFixedHeight(40)
        btn_masuk.clicked.connect(lambda: self.aksi_masuk_kelas(data))

        action_row = QHBoxLayout(); action_row.setSpacing(8)
        btn_edit = QPushButton("Atur Jadwal")
        btn_edit.setObjectName("btnSecondary")
        btn_edit.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_edit.setToolTip("Tambah/atur jadwal (berlaku untuk sesi ini)")
        btn_edit.clicked.connect(lambda _, id_k=data['id'], nm_k=data['nama_kelas']: self.aksi_edit_kelas(id_k, nm_k))
        btn_import = QPushButton("Import")
        btn_import.setObjectName("btnSecondary")
        btn_import.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_import.clicked.connect(lambda _, id_k=data['id'], nm_k=data['nama_kelas']: self.aksi_import_siswa_langsung(id_k, nm_k))
        menu_btn = QPushButton("•••")
        menu_btn.setObjectName("iconBtn")
        menu_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        menu_btn.setToolTip("Menu kelas")
        menu_btn.clicked.connect(lambda _=False, d=data: self.aksi_menu_kelas(d))
        action_row.addWidget(btn_edit)
        action_row.addWidget(btn_import)
        action_row.addStretch()
        action_row.addWidget(menu_btn)

        action_col.addStretch()
        action_col.addWidget(btn_masuk)
        action_col.addLayout(action_row)
        main_layout.addLayout(action_col)

        return card

    def _muat_ringkasan_kelas(self, data, progress_bar, progress_meta, attendance_label):
        """[ASYNC] Ambil ringkasan pertemuan & kehadiran kelas, update widget kartu."""
        cid = data.get('id')
        if not cid:
            return
        try:
            run_async(
                database.secure_get_attendance_report,
                lambda r: self._isi_ringkasan_kelas(
                    r, progress_bar, progress_meta, attendance_label),
                lambda _p: None,
                cid, None,
            )
        except Exception:
            pass

    @staticmethod
    def _isi_ringkasan_kelas(report, progress_bar, progress_meta, attendance_label):
        """Render ringkasan (main thread). Aman bila objek sudah dihapus (kartu di-refresh)."""
        try:
            if not report or not report.get('summary'):
                progress_bar.setValue(0)
                progress_meta.setText("Belum ada absensi")
                attendance_label.setText("Kehadiran \u2014")
                return
            summary = report.get('summary', {})
            total_pert = int(summary.get('total_pertemuan', 0) or 0)
            rata = summary.get('rata_kehadiran_kelas')
            progress_bar.setValue(min(total_pert, 16))
            progress_meta.setText(f"{total_pert} / 16" if total_pert else "Belum ada absensi")
            if rata is not None:
                attendance_label.setText(f"Kehadiran {float(rata):.0f}%")
            else:
                attendance_label.setText("Kehadiran \u2014")
        except Exception as e:
            print(f"Error merender ringkasan kelas: {e}")

    def aksi_buat_kelas(self):
        """[UX] Satu dialog form modern untuk membuat kelas.
        Semester otomatis terisi sesuai bulan berjalan (Ganjil: Jul-Des)."""
        if not self.main.user: return

        bulan_kini = datetime.now().month
        semester_default = "Ganjil" if bulan_kini >= 7 else "Genap"

        dialog = QDialog(self.main)
        dialog.setWindowTitle("Buat Kelas Baru")
        dialog.setMinimumWidth(420)

        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(6)

        def _field(label_text, widget):
            lbl = QLabel(label_text)
            lbl.setStyleSheet(
                f"color:{theme.palette()['MUTED']}; font-size:12px; font-weight:700; background:transparent;")
            layout.addWidget(lbl)
            layout.addWidget(widget)

        input_nama = QLineEdit(); input_nama.setPlaceholderText("Contoh: XI-A")
        input_mapel = QLineEdit(); input_mapel.setPlaceholderText("Contoh: Matematika")
        combo_semester = QComboBox(); combo_semester.addItems(["Ganjil", "Genap"])
        idx_sem = combo_semester.findText(semester_default)
        if idx_sem >= 0: combo_semester.setCurrentIndex(idx_sem)
        input_jadwal = QLineEdit(); input_jadwal.setPlaceholderText("Contoh: Senin & Rabu, 07.30")

        _field("NAMA KELAS *", input_nama)
        layout.addSpacing(6)
        _field("MATA PELAJARAN *", input_mapel)
        layout.addSpacing(6)
        _field("SEMESTER (otomatis sesuai bulan ini)", combo_semester)
        layout.addSpacing(6)
        _field("JADWAL", input_jadwal)
        layout.addSpacing(14)

        btn_batal = QPushButton("Batal")
        btn_batal.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_batal.setObjectName("btnSecondary")
        btn_batal.setStyleSheet("")
        btn_simpan = QPushButton("Simpan Kelas")
        btn_simpan.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_simpan.setObjectName("btnPrimary")
        btn_simpan.setStyleSheet("")

        row_btn = QHBoxLayout()
        row_btn.addStretch()
        row_btn.addWidget(btn_batal)
        row_btn.addWidget(btn_simpan)
        layout.addLayout(row_btn)

        # Simpan referensi dialog agar callback async tidak di-GC saat exec berjalan.
        self._dialog_buat_kelas = dialog

        def _simpan_kelas():
            nama = input_nama.text().strip()
            mapel = input_mapel.text().strip()
            if not nama or not mapel:
                QMessageBox.warning(dialog, "Data Kurang",
                                    "Nama kelas dan mata pelajaran wajib diisi!")
                return
            # [UX + PERF] Non-blocking: disable tombol, jalankan simpan di thread.
            btn_simpan.setEnabled(False)
            btn_simpan.setText("Menyimpan...")
            btn_batal.setEnabled(False)

            nama_kelas = nama
            data_baru = {
                "nip_guru": self.main.user.get('nip'),
                "nama_kelas": nama,
                "mata_pelajaran": mapel,
                "semester": combo_semester.currentText(),
                "jadwal": input_jadwal.text().strip() or "-",
            }

            def _ok(hasil):
                self._selesai_buat_kelas(
                    dialog, btn_simpan, btn_batal, hasil, nama_kelas)

            # UID dikirim implisit via token otentikasi di secure_tambah_kelas
            self._thread_buat_kelas = run_async(
                database.secure_tambah_kelas,
                _ok,
                lambda pesan: self._gagal_buat_kelas(dialog, btn_simpan, btn_batal, pesan),
                data_baru,
            )

        btn_simpan.clicked.connect(_simpan_kelas)
        btn_batal.clicked.connect(dialog.reject)
        input_nama.setFocus()

        dialog.exec()
        # Lepas referensi setelah dialog tertutup.
        try:
            self._dialog_buat_kelas = None
        except Exception:
            pass

    def _selesai_buat_kelas(self, dialog, btn_simpan, btn_batal, hasil, nama_kelas):
        """Callback sukses pembuatan kelas (main thread via sinyal)."""
        try:
            sukses, pesan = hasil
            if not sukses:
                btn_simpan.setEnabled(True)
                btn_simpan.setText("Simpan Kelas")
                btn_batal.setEnabled(True)
                QMessageBox.warning(dialog, "Gagal", pesan)
                return
            dialog.accept()
            self.main.show_toast(pesan, "success")
            try:
                self.main.catat_aktivitas(f"Kelas '{nama_kelas}' dibuat")
            except Exception:
                pass
            self.muat_data_database()
        except Exception as e:
            print(f"Error callback buat kelas: {e}")

    def _gagal_buat_kelas(self, dialog, btn_simpan, btn_batal, pesan):
        """Callback error pembuatan kelas (main thread)."""
        try:
            btn_simpan.setEnabled(True)
            btn_simpan.setText("Simpan Kelas")
            btn_batal.setEnabled(True)
            QMessageBox.critical(
                dialog, "Gagal",
                "Gagal menyimpan kelas.\nPeriksa koneksi lalu coba lagi.")
        except Exception as e:
            print(f"Error callback gagal buat kelas: {e}")

    def aksi_import_siswa_langsung(self, id_kelas, nama_kelas):
        """[REFACTORED] Memulai proses impor Excel di background thread untuk mencegah UI freeze."""
        file_path, _ = QFileDialog.getOpenFileName(self.main, f"Impor Siswa ke {nama_kelas}", "", "Excel (*.xlsx *.xls)")
        if not file_path: return

        # Status loading non-blocking (tanpa popup)
        self.main.setCursor(Qt.CursorShape.WaitCursor)
        self.main.show_toast("Impor siswa sedang diproses...", "info")

        # [ASYNC] Background thread aman via workers.run_async
        self._thread_import = run_async(
            proses_file_excel,
            self._impor_selesai,
            self._impor_gagal,
            id_kelas, file_path,
        )

    def on_import_finished(self, success, message):
        """Slot yang menangani hasil dari background thread impor."""
        self.main.setCursor(Qt.CursorShape.ArrowCursor)

        if success:
            self.main.show_toast(message, "success")
            try:
                self.main.catat_aktivitas("Impor siswa via Excel selesai")
            except Exception:
                pass
            # Refresh tampilan untuk melihat jumlah siswa yang baru
            self.muat_data_database()
        else:
            QMessageBox.critical(self.main, "Gagal Impor", message)

    def _impor_selesai(self, hasil):
        success, message = hasil
        self.main.setCursor(Qt.CursorShape.ArrowCursor)
        self.on_import_finished(success, message)

    def _impor_gagal(self, pesan):
        self.main.setCursor(Qt.CursorShape.ArrowCursor)
        self.on_import_finished(False, pesan)

    def aksi_hapus_kelas(self, doc_id, nama_kelas): # UID is implicitly sent via ID Token in secure_hapus_kelas
        if QMessageBox.question(self.main, "Hapus", f"Hapus kelas '{nama_kelas}'? Ini akan menghapus semua data siswa dan absensi terkait.") == QMessageBox.StandardButton.Yes:
            sukses, pesan = database.secure_hapus_kelas(doc_id) # Use secure abstraction, UID is implicit
            if sukses:
                self.main.show_toast(pesan, "success")
                try:
                    self.main.catat_aktivitas(
                        f"Kelas '{nama_kelas}' dihapus", "warning")
                except Exception:
                    pass
                self.muat_data_database()
            else:
                QMessageBox.critical(self.main, "Gagal", pesan)

    def aksi_edit_kelas(self, id_kelas, nama_kelas):
        """Edit jadwal kelas (runtime, sesi ini) via modul Jadwal."""
        data = next((d for d in self.dataset_kelas if d.get('id') == id_kelas),
                    {'id': id_kelas, 'nama_kelas': nama_kelas})
        if hasattr(self.main, 'jadwal_ctrl'):
            self.main.jadwal_ctrl.tambah_jadwal_untuk(data)
        elif hasattr(self.main, 'show_toast'):
            self.main.show_toast("Modul jadwal belum siap.", "info")

    def aksi_menu_kelas(self, data_kelas):
        """Menu aksi kelas dengan aksi nyata yang terhubung ke modul lain."""
        from PySide6.QtWidgets import QMenu
        menu = QMenu(self.main)
        menu.addAction("Masuk Kelas")
        menu.addAction("Impor Siswa (Excel)")
        menu.addAction("Lihat Jadwal")
        menu.addSeparator()
        menu.addAction("Hapus")
        pilihan = menu.exec_(self.main.cursor().pos())
        if pilihan is None:
            return
        teks = pilihan.text()
        if teks == "Masuk Kelas":
            self.aksi_masuk_kelas(data_kelas)
        elif teks == "Impor Siswa (Excel)":
            self.aksi_import_siswa_langsung(
                data_kelas.get('id'), data_kelas.get('nama_kelas'))
        elif teks == "Lihat Jadwal":
            jc = getattr(self.main, 'jadwal_ctrl', None)
            if jc is not None:
                jc.fokus_kelas(data_kelas.get('id'), data_kelas.get('nama_kelas'))
        elif teks == "Hapus":
            self.aksi_hapus_kelas(data_kelas.get('id'), data_kelas.get('nama_kelas'))

    def aksi_masuk_kelas(self, data_kelas):
        mc = getattr(self.main, 'mengajar_ctrl', None)
        if mc is not None:
            mc.buka_kelas_spesifik(
                data_kelas.get('id'), data_kelas.get('nama_kelas'),
                data_kelas.get('mata_pelajaran'), eksternal=True)
        self.main.pindah_halaman(3)
        if hasattr(self.main, 'btnNavKelas'):
            self.main.btnNavKelas.setChecked(False)
        if hasattr(self.main, 'btnNavMengajar'):
            self.main.btnNavMengajar.setChecked(True)