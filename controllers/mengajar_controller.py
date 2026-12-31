from PySide6.QtWidgets import (QTableWidgetItem, QComboBox, QMessageBox,
                               QHeaderView, QSpinBox, QPushButton)
from PySide6.QtCore import Qt
from services import database_service as database
from controllers.workers import run_async
from ui import theme
from datetime import datetime
from datetime import timezone # Import timezone for datetime.now(timezone.utc)

# PASTIKAN NAMA CLASS INI PERSIS 'MengajarController' (Huruf Besar M)
class MengajarController:
    def __init__(self, main_window):
        self.main = main_window
        self.id_kelas_aktif = None
        self.nama_kelas_aktif = None
        self.mapel_kelas_aktif = None
        self.id_dokumen_aktif = None  # ID Dokumen Firebase (untuk mode Edit)
        self._konteks_eksternal = False  # True = konteks datang dari halaman lain (Jadwal/Kelas)

    def setup_halaman_mengajar(self):
        """Inisialisasi Event Listener"""
        try:
            # 1. Setup Tabel (Kolom & Header)
            self.main.tableAbsensi.setColumnCount(6)
            self.main.tableAbsensi.setHorizontalHeaderLabels(["NO", "NIS", "NAMA SISWA", "L/P", "STATUS", "NILAI"])
            
            # --- PERBAIKAN TAMPILAN TABEL ---
            self.main.tableAbsensi.verticalHeader().setDefaultSectionSize(45) 
            self.main.tableAbsensi.verticalHeader().setVisible(False) 
            
            header = self.main.tableAbsensi.horizontalHeader()
            
            # Atur Lebar Kolom (Dipisah per baris agar tidak error syntax)
            header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
            self.main.tableAbsensi.setColumnWidth(0, 40)
            
            header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
            self.main.tableAbsensi.setColumnWidth(1, 90)
            
            header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
            
            header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
            self.main.tableAbsensi.setColumnWidth(3, 50)
            
            header.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
            self.main.tableAbsensi.setColumnWidth(4, 150) 
            
            header.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
            self.main.tableAbsensi.setColumnWidth(5, 120)

            # 2. Koneksi Tombol & Dropdown (controller dibuat sekali per sesi login,
            #    sehingga tidak perlu pola disconnect manual penyebab RuntimeWarning)
            self.main.btnMulaiSesi.clicked.connect(self.aksi_mulai_absensi)
            self.main.btnSimpanAbsensi.clicked.connect(self.aksi_simpan)

            # 3. Ganti pertemuan -> data langsung dimuat ulang otomatis
            self.main.comboPertemuan.currentIndexChanged.connect(self.cek_data_pertemuan_lama)

            # [UX] Ganti kelas lewat dropdown langsung memuat datanya
            self.main.comboPilihKelas.currentIndexChanged.connect(self._on_combo_kelas_changed)

            # [UX CEPAT] Satu klik menandai seluruh kelas sebagai Hadir
            # [FIX LIFECYCLE] Guard: jangan buat tombol kedua bila setup berjalan
            # dua kali (mis. sesi login ulang di window yang sama).
            lay_filter = getattr(self.main, "frameFilterMengajar", None)
            lay_filter = lay_filter.layout() if lay_filter is not None else None
            if lay_filter is not None and not getattr(self, "btnSemuaHadir", None):
                self.btnSemuaHadir = QPushButton("Semua Hadir")
                self.btnSemuaHadir.setObjectName("chipBtn")
                self.btnSemuaHadir.setCursor(Qt.CursorShape.PointingHandCursor)
                self.btnSemuaHadir.setToolTip(
                    "Tandai seluruh siswa sebagai Hadir")
                self.btnSemuaHadir.clicked.connect(self.aksi_semua_hadir)
                # Inserisci PRIMA di btnMulaiSesi se la toolbar raffinata
                # esiste già, altrimenti append (fallback layout .ui).
                try:
                    idx_mulai = lay_filter.indexOf(
                        getattr(self.main, "btnMulaiSesi", None))
                except AttributeError:
                    idx_mulai = -1
                if idx_mulai > 0:
                    lay_filter.insertWidget(idx_mulai, self.btnSemuaHadir)
                else:
                    lay_filter.addWidget(self.btnSemuaHadir)

            # 4. Isi Dropdown Pertemuan
            self.main.comboPertemuan.clear()
            for i in range(1, 17):
                self.main.comboPertemuan.addItem(f"Pertemuan Ke-{i}")

        except Exception as e:
            print(f"⚠️ Error Setup Mengajar: {e}")

    def _set_status_style(self, widget, status):
        """Menyesuaikan warna status dan fokus visual combo status."""
        if widget is None:
            return
        mapping = {
            "Hadir": "success",
            "Sakit": "warning",
            "Izin": "info",
            "Alpa": "danger",
        }
        key = mapping.get(status, "default")
        widget.setProperty("status", key)
        widget.style().unpolish(widget)
        widget.style().polish(widget)

    def _set_nilai_style(self, widget, status, enabled):
        """Memperjelas state nilai berdasarkan status kehadiran."""
        if widget is None:
            return
        mapping = {
            "Hadir": ("success", True),
            "Sakit": ("warning", False),
            "Izin": ("info", False),
            "Alpa": ("danger", False),
        }
        key, is_enabled = mapping.get(status, ("default", enabled))
        widget.setProperty("status", key)
        widget.setEnabled(is_enabled)
        widget.style().unpolish(widget)
        widget.style().polish(widget)

    def aksi_semua_hadir(self):
        """Interaksi super cepat: tandai seluruh baris sebagai Hadir.

        Contratto (tempelan §5):
        - tidak langsung menyimpan server
        - tutti siswa -> Hadir (visual + counter)
        - nilai siswa NON viene toccato (né 0 né default 75)
        - materi/catatan invariati, nessun network request extra
        """
        tabel = getattr(self.main, "tableAbsensi", None)
        if tabel is None:
            return
        if tabel.rowCount() == 0:
            lbl = getattr(self.main, "lblTotalHadir", None)
            if lbl is not None:
                lbl.setText("Belum ada siswa yang dimuat.")
            return
        for i in range(tabel.rowCount()):
            w = tabel.cellWidget(i, 4)
            if w is not None and hasattr(w, "setCurrentIndex"):
                idx = w.findText("Hadir")
                if idx >= 0:
                    # blockSignals: impedisce update_status_baris che
                    # resettava nilai a 0/75 -> violazione contratto.
                    w.blockSignals(True)
                    w.setCurrentIndex(idx)
                    w.blockSignals(False)
                    self._set_status_style(w, "Hadir")
                spin = tabel.cellWidget(i, 5)
                if spin is not None:
                    # Re-abilita input nilai SENZA cambiare il valore corrente.
                    spin.blockSignals(True)
                    spin.setEnabled(True)
                    spin.blockSignals(False)
                    self._set_nilai_style(spin, "Hadir", True)
        self.hitung_total_hadir()

    def buka_kelas_spesifik(self, id_kelas, nama_kelas, mapel=None, eksternal=False):
        """Dipanggil saat masuk kelas (dari Dashboard / halaman Kelas / dropdown / Jadwal)."""
        self.id_kelas_aktif = id_kelas
        self.nama_kelas_aktif = nama_kelas
        self.mapel_kelas_aktif = mapel or self._cari_mapel_kelas(id_kelas)
        self.id_dokumen_aktif = None  # Reset ID dokumen
        self._konteks_eksternal = bool(eksternal)

        self.main.lblJudulMengajar.setText(f"MENGAJAR: {nama_kelas.upper()}")

        # Konteks mata pelajaran (jika halaman menyediakannya atau ada di cache)
        if hasattr(self.main, "lblSubJudulAbsen") and self.main.lblSubJudulAbsen is not None:
            self.main.lblSubJudulAbsen.setText(self.mapel_kelas_aktif or "")

        # Sinkronkan dropdown tanpa memicu sinyal berulang
        cb = self.main.comboPilihKelas
        cb.blockSignals(True)
        index = cb.findData(id_kelas)
        if index < 0:
            cb.addItem(nama_kelas, id_kelas)
            index = cb.count() - 1
        cb.setCurrentIndex(index)
        cb.blockSignals(False)

        # Reset Tabel & Input
        self.main.tableAbsensi.setRowCount(0)
        self.main.lblTotalHadir.setText("Memuat data siswa...")
        if hasattr(self.main, 'inputMateri'): self.main.inputMateri.clear()
        if hasattr(self.main, 'inputCatatanJurnal'): self.main.inputCatatanJurnal.clear()

        # [UX] Data langsung dimuat otomatis tanpa perlu klik apa pun
        self.muat_data_pertemuan()

    def muat_halaman_otomatis(self):
        """[UX] Dipanggil saat halaman Mengajar dibuka dari sidebar.
        Jika ada konteks kelas yang baru diset dari halaman lain (Jadwal/Kelas),
        hormati konteks tsb dan langsung muat datanya, bukan kelas pertama."""
        if self.id_kelas_aktif and getattr(self, "_konteks_eksternal", False):
            self._konteks_eksternal = False
            self.muat_data_pertemuan()
            return

        daftar = self._ambil_daftar_kelas_cached()
        if not daftar:
            self.main.lblTotalHadir.setText("Memuat daftar kelas...")
            self._thread_mj0 = run_async(
                database.secure_ambil_daftar_kelas,
                self._isi_dropdown_kelas,
                lambda p: self.main.lblTotalHadir.setText(f"Gagal memuat kelas: {p}"),
            )
            return
        self._isi_dropdown_kelas(daftar)

    def _ambil_daftar_kelas_cached(self):
        """Pakai cache bersama agar tidak fetch ulang ke server tiap buka halaman."""
        try:
            cache = getattr(self.main, '_kelas_cache', None)
            if cache:
                return list(cache)
            kelas_ctrl = getattr(self.main, 'kelas_ctrl', None)
            if kelas_ctrl and getattr(kelas_ctrl, 'dataset_kelas', []):
                return list(kelas_ctrl.dataset_kelas)
        except Exception:
            pass
        return []

    def _isi_dropdown_kelas(self, daftar_kelas):
        cb = self.main.comboPilihKelas
        cb.blockSignals(True)
        cb.clear()
        for k in daftar_kelas or []:
            cb.addItem(k.get('nama_kelas', 'Tanpa Nama'), k.get('id'))
        cb.blockSignals(False)

        if cb.count() == 0:
            self.main.lblJudulMengajar.setText("MENGAJAR")
            self.main.lblTotalHadir.setText("Belum ada kelas. Buat dulu di menu Kelas.")
            return

        # Langsung buka kelas pertama (memuat data otomatis juga)
        mapel = self._cari_mapel_kelas(cb.itemData(0))
        self.buka_kelas_spesifik(cb.itemData(0), cb.currentText(), mapel)

    def _cari_mapel_kelas(self, id_kelas):
        """Ambil nama mata pelajaran dari cache kelas bila tersedia."""
        if not id_kelas:
            return None
        try:
            cache = getattr(self.main, "_kelas_cache", None)
            if not cache:
                kelas_ctrl = getattr(self.main, "kelas_ctrl", None)
                cache = getattr(kelas_ctrl, "dataset_kelas", []) if kelas_ctrl else []
            for k in cache or []:
                if k.get("id") == id_kelas:
                    return k.get("mata_pelajaran")
        except Exception:
            pass
        return None

    def _on_combo_kelas_changed(self, index):
        """User memilih kelas lain dari dropdown."""
        id_kelas = self.main.comboPilihKelas.itemData(index)
        if not id_kelas:
            return
        self.id_kelas_aktif = id_kelas
        self.nama_kelas_aktif = self.main.comboPilihKelas.currentText()
        self.id_dokumen_aktif = None
        self.main.lblJudulMengajar.setText(
            f"MENGAJAR: {self.nama_kelas_aktif.upper()}")
        self.muat_data_pertemuan()

    def muat_data_pertemuan(self):
        """[ASYNC] Ambil master siswa + data tersimpan dalam SATU putaran background,
        lalu render. Data langsung muncul tanpa perlu klik 'Mulai Absensi'."""
        if not self.id_kelas_aktif:
            return
        pertemuan = self.main.comboPertemuan.currentText()
        self.main.lblTotalHadir.setText("Memuat data siswa...")
        self._thread_mj1 = run_async(
            self._fetch_data_mengajar,
            self._render_data_mengajar,
            lambda p: self.main.lblTotalHadir.setText(f"Gagal memuat: {p}"),
            self.id_kelas_aktif, pertemuan,
        )

    @staticmethod
    def _fetch_data_mengajar(id_kelas, pertemuan):
        """Dijalankan di background thread."""
        master = database.secure_ambil_siswa_per_kelas(id_kelas)
        saved = database.secure_cek_absensi_pertemuan(id_kelas, pertemuan)
        return master, saved

    def _render_data_mengajar(self, hasil):
        """Render hasil di main thread (via sinyal)."""
        master, saved = hasil
        if saved and saved.get('id'):
            # DATA DITEMUKAN -> mode edit, tampilkan apa yang tersimpan
            self.id_dokumen_aktif = saved['id']
            if hasattr(self.main, 'inputMateri'):
                self.main.inputMateri.setText(saved.get('materi', '') or '')
            if hasattr(self.main, 'inputMateri_2'):
                self.main.inputMateri_2.setText(saved.get('catatan_jurnal', '') or '')
            list_siswa = saved.get('data_siswa', []) or saved.get('detail', []) or []
            self.render_tabel_dengan_data(list_siswa)
            self.main.btnSimpanAbsensi.setText("Update Absensi")
        else:
            # DATA BARU -> langsung tampilkan daftar siswa (default Hadir/75)
            self.id_dokumen_aktif = None
            if hasattr(self.main, 'inputMateri'): self.main.inputMateri.clear()
            if hasattr(self.main, 'inputMateri_2'): self.main.inputMateri_2.clear()
            if master:
                self.render_tabel_dengan_data(master, is_master_data=True)
            else:
                self.main.tableAbsensi.setRowCount(0)
                self.main.lblTotalHadir.setText("Belum ada siswa di kelas ini.")
                return
            self.main.btnSimpanAbsensi.setText("Simpan Absensi")

    def cek_data_pertemuan_lama(self):
        """Kompatibilitas dengan sinyal dropdown pertemuan -> muat ulang data."""
        self.muat_data_pertemuan()

    def aksi_mulai_absensi(self):
        """Tombol 'Mulai Absensi' - Hanya load master jika data belum ada.

        [PERF] Panggilan network dijalankan di background thread (run_async)
        agar UI tetap responsif — sesuai aturan anti-blocking request.
        """
        if not self.id_kelas_aktif:
            QMessageBox.warning(self.main, "Peringatan", "Silakan pilih kelas terlebih dahulu!")
            return

        # Jika sedang menampilkan data lama, konfirmasi reset
        if self.id_dokumen_aktif:
            reply = QMessageBox.question(self.main, "Reset Data?", 
                                         "Data pertemuan ini sudah ada. Reset akan menghapus nilai yang sudah diinput. Lanjutkan?",
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.No:
                return 

        # UID dikirim secara implisit melalui token otentikasi di API client
        self.main.lblTotalHadir.setText("Memuat data siswa...")
        id_kelas = self.id_kelas_aktif
        self._thread_mulai = run_async(
            database.secure_ambil_siswa_per_kelas,
            self._selesai_mulai_absensi,
            self._gagal_mulai_absensi,
            id_kelas,
        )

    def _selesai_mulai_absensi(self, daftar_siswa):
        """Callback sukses 'Mulai Absensi' (main thread)."""
        if not daftar_siswa:
            QMessageBox.information(self.main, "Info", "Belum ada siswa di kelas ini.")
            return
        self.render_tabel_dengan_data(daftar_siswa, is_master_data=True)
        self.id_dokumen_aktif = None  # Reset jadi mode create baru
        self.main.btnSimpanAbsensi.setText("Simpan Absensi")
        self.main.show_toast("Siap untuk mengisi absensi.", "info")

    def _gagal_mulai_absensi(self, pesan):
        """Callback error 'Mulai Absensi' (main thread)."""
        print(f"[-] Gagal memuat siswa untuk mulai absensi: {pesan}")
        QMessageBox.warning(
            self.main, "Gagal Memuat",
            "Gagal memuat daftar siswa.\nPeriksa koneksi lalu coba lagi.")

    def render_tabel_dengan_data(self, list_data, is_master_data=False):
        """Render tabel fleksibel (bisa dari Master atau Riwayat)"""
        p = theme.palette()
        self.main.tableAbsensi.setRowCount(len(list_data))
        
        for baris, siswa in enumerate(list_data):
            nama = siswa.get('nama', 'Tanpa Nama')
            # 1. NO, NIS, NAMA, GENDER
            self.main.tableAbsensi.setItem(baris, 0, QTableWidgetItem(str(baris + 1)))
            self.main.tableAbsensi.setItem(baris, 1, QTableWidgetItem(str(siswa.get('nis', '-'))))
            self.main.tableAbsensi.setItem(baris, 2, QTableWidgetItem("  " + nama))
            
            item_lp = QTableWidgetItem(siswa.get('gender', '-'))
            item_lp.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.main.tableAbsensi.setItem(baris, 3, item_lp)
            
            # 2. STATUS (COMBOBOX)
            combo_status = QComboBox()
            combo_status.addItems(["Hadir", "Sakit", "Izin", "Alpa"])
            combo_status.setAccessibleName(f"Status kehadiran {nama}")
            combo_status.setStyleSheet(
                f"QComboBox {{ padding-left: 10px; border: 1px solid {p['BORDER']}; border-radius: 8px; min-height: 32px; }}")
            combo_status.setProperty("baris", baris)
            combo_status.currentIndexChanged.connect(self.update_status_baris)
            
            # Set status terpilih
            status_sebelumnya = siswa.get('status', 'Hadir')
            index_status = combo_status.findText(status_sebelumnya)
            if index_status >= 0: combo_status.setCurrentIndex(index_status)
            self._set_status_style(combo_status, status_sebelumnya)
            
            self.main.tableAbsensi.setCellWidget(baris, 4, combo_status)

            # 3. NILAI (SPINBOX) — field 3 cifre + spinner, contraste su dark surface
            spin_nilai = QSpinBox()
            spin_nilai.setRange(0, 100)
            spin_nilai.setAlignment(Qt.AlignmentFlag.AlignCenter)
            spin_nilai.setMinimumSize(96, 34)
            spin_nilai.setStyleSheet(
                f"QSpinBox {{ min-height: 34px; min-width: 96px; border: 1px solid {p['BORDER']};"
                f" border-radius: 8px; background-color: {p['SURFACE_INPUT']};"
                f" color: {p['TEXT']}; selection-background-color: {p['PRIMARY']};"
                f" selection-color: #FFFFFF; }}"
                f"QSpinBox:focus {{ border: 1px solid {p['PRIMARY']}; }}"
                f"QSpinBox:disabled {{ background-color: {p['SURFACE_INPUT']}; color: {p['MUTED']}; }}")
            
            # Set nilai terpilih
            nilai_sebelumnya = int(siswa.get('nilai', 0) or 0)
            if is_master_data: 
                spin_nilai.setValue(75) # Default KKM
            else:
                spin_nilai.setValue(nilai_sebelumnya)

            # Style & State
            if status_sebelumnya == "Hadir":
                spin_nilai.setEnabled(True)
            else:
                spin_nilai.setEnabled(False)
            self._set_nilai_style(spin_nilai, status_sebelumnya, spin_nilai.isEnabled())

            self.main.tableAbsensi.setCellWidget(baris, 5, spin_nilai)

        self.hitung_total_hadir()

    def update_status_baris(self):
        sender = self.main.sender()
        if not isinstance(sender, QComboBox): return
        
        baris = sender.property("baris")
        status = sender.currentText()
        spin_nilai = self.main.tableAbsensi.cellWidget(baris, 5)
        self._set_status_style(sender, status)
        
        if spin_nilai:
            # [CONTRATTO P1 §8] Cambiare status NON deve alterare il valore
            # dell'editore: si aggiorna solo lo stato abilitato (una riga
            # "Sakit/Izin/Alpa" non deve accettare il valore; "Hadir" sì).
            # Il valore stesso resta sotto il controllo dell'utente.
            spin_nilai.setEnabled(status == "Hadir")
            self._set_nilai_style(spin_nilai, status, spin_nilai.isEnabled())

        self.hitung_total_hadir()

    def hitung_total_hadir(self):
        """Perbarui ringkasan status kehadiran (Hadir/Sakit/Izin/Alpa) secara real-time."""
        jumlah_baris = self.main.tableAbsensi.rowCount()
        counts = {"Hadir": 0, "Sakit": 0, "Izin": 0, "Alpa": 0}
        for i in range(jumlah_baris):
            widget = self.main.tableAbsensi.cellWidget(i, 4)
            if widget is not None:
                status = widget.currentText()
                counts[status] = counts.get(status, 0) + 1
        p = theme.palette()
        self.main.lblTotalHadir.setText(
            f"<span style='color:{p['SUCCESS']};font-weight:700'>Hadir {counts['Hadir']}</span>"
            f" &nbsp;\u00b7&nbsp; <span style='color:{p['WARNING']};font-weight:600'>"
            f"Sakit {counts['Sakit']}</span>"
            f" &nbsp;\u00b7&nbsp; <span style='color:{p['INFO']};font-weight:600'>"
            f"Izin {counts['Izin']}</span>"
            f" &nbsp;\u00b7&nbsp; <span style='color:{p['ERROR']};font-weight:600'>"
            f"Alpa {counts['Alpa']}</span>"
            f" &nbsp;\u00b7&nbsp; <span style='color:{p['MUTED']};font-weight:600'>"
            f"{jumlah_baris} siswa</span>")

    def aksi_simpan(self):
        """
        [REFACTORED] Simpan data dengan aman, mencegah duplikasi dan race condition.
        - Jika ID dokumen sudah ada, lakukan UPDATE.
        - Jika ID belum ada, cek sekali lagi ke DB sebelum CREATE.
        - Jika data ternyata sudah ada (dibuat oleh sesi lain), konfirmasi ke user untuk menimpa.
        """
        jumlah_baris = self.main.tableAbsensi.rowCount()
        if jumlah_baris == 0:
            QMessageBox.information(self.main, "Info", "Tidak ada data siswa untuk disimpan.")
            return

        materi = self.main.inputMateri.text() if hasattr(self.main, 'inputMateri') else "-"
        catatan = self.main.inputMateri_2.text() if hasattr(self.main, 'inputMateri_2') else "-" # FIX: Use correct object name

        if not materi or materi == "-":
            QMessageBox.warning(self.main, "Peringatan", "Harap isi Materi Pokok terlebih dahulu!")
            return

        detail_absensi = []
        for i in range(jumlah_baris):
            nis = self.main.tableAbsensi.item(i, 1).text()
            nama = self.main.tableAbsensi.item(i, 2).text().strip()
            status = self.main.tableAbsensi.cellWidget(i, 4).currentText()
            nilai = self.main.tableAbsensi.cellWidget(i, 5).value()
            
            detail_absensi.append({
                "nis": nis, "nama": nama, "status": status, "nilai": nilai
            })

        paket_data = {
            "id_kelas": self.id_kelas_aktif,
            "nama_kelas": self.nama_kelas_aktif,
            "pertemuan": self.main.comboPertemuan.currentText(),
            "materi": materi,
            "catatan_jurnal": catatan,
            "tanggal": datetime.now(timezone.utc).isoformat(),
            "data_siswa": detail_absensi
        }

        btn_simpan = getattr(self.main, "btnSimpanAbsensi", None)
        if btn_simpan is not None:
            btn_simpan.setEnabled(False)
            btn_simpan.setText("Menyimpan...")

        try:
            doc_id_to_save = self.id_dokumen_aktif
            is_update = bool(doc_id_to_save)

            # [SECURITY] Jika ini adalah operasi CREATE, lakukan pengecekan terakhir
            # untuk mencegah race condition/duplikasi data.
            if not is_update:
                existing_data = database.secure_cek_absensi_pertemuan(
                    self.id_kelas_aktif, paket_data["pertemuan"]
                )
                if existing_data and existing_data.get('id'):
                    reply = QMessageBox.question(self.main, "Konflik Data",
                                                 "Data untuk pertemuan ini baru saja dibuat oleh sesi lain.\n\n"
                                                 "Apakah Anda ingin menimpa data tersebut dengan perubahan Anda?",
                                                 QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
                    if reply == QMessageBox.StandardButton.Yes:
                        doc_id_to_save = existing_data['id'] # Beralih ke mode UPDATE
                        is_update = True
                    else:
                        QMessageBox.information(self.main, "Dibatalkan", "Penyimpanan dibatalkan. Silakan muat ulang data.")
                        return # Batalkan penyimpanan

            # Lakukan operasi simpan/update
            new_doc_id = database.secure_simpan_absensi_ke_db(paket_data, doc_id_to_save)
            self.id_dokumen_aktif = new_doc_id # Selalu update ID aktif dengan yang terbaru dari DB

            if is_update:
                pesan = f"Data pertemuan '{materi}' berhasil DIPERBARUI!"
            else:
                pesan = f"Data pertemuan '{materi}' berhasil DISIMPAN!"
                self.main.btnSimpanAbsensi.setText("Update Absensi")

            self.main.show_toast(pesan, "success")
            try:
                nama_kelas = getattr(self, "nama_kelas_aktif", "") or ""
                self.main.catat_aktivitas(
                    f"Absensi {nama_kelas} disimpan "
                    f"({self.main.comboPertemuan.currentText()})")
            except Exception:
                pass
            
        except Exception as e:
            print(f"Error simpan: {e}")
            QMessageBox.critical(self.main, "Gagal", f"Gagal menyimpan data ke server: {e}")
        finally:
            # [UX] Selalu kembalikan tombol ke kondisi siap (data tabel tidak dihapus saat gagal).
            if btn_simpan is not None:
                btn_simpan.setEnabled(True)
                btn_simpan.setText(
                    "Update Absensi" if self.id_dokumen_aktif else "Simpan Absensi")
