from PySide6.QtWidgets import QTableWidgetItem, QHeaderView, QMessageBox, QFileDialog, QComboBox, QLabel, QSizePolicy
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from services import database_service as database
from controllers.workers import run_async
from ui import theme
from datetime import datetime
import os
import platform
import subprocess

# --- LIBRARY PDF (REPORTLAB) ---
try:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    LIBRARY_PDF_ADA = True
except ImportError:
    LIBRARY_PDF_ADA = False

class LaporanController:
    def __init__(self, main_window):
        self.main = main_window
        self.map_kelas = {} 
        self._sedang_isi = False  # guard saat mengisi dropdown otomatis
        # Widget UI dinamici (dibuat sekali, idempotente)
        self.lblSubjudulLaporan = None
        self.lblLaporanKonteks = None
        self.lblLaporanEmpty = None

    def _sisip_judul_subjudul(self):
        """[UI] Title 'Laporan Akademik' + subtitle (dibuat sekali)."""
        if hasattr(self.main, "lblJudulLaporan"):
            self.main.lblJudulLaporan.setText("Laporan Akademik")
        page = getattr(self.main, "pageLaporan", None)
        if page is None:
            return
        lay = page.layout()
        if lay is None or self.lblSubjudulLaporan is not None:
            return
        self.lblSubjudulLaporan = QLabel(
            "Rekap kehadiran dan nilai siswa berdasarkan periode.")
        self.lblSubjudulLaporan.setObjectName("lblSubjudulLaporan")
        self.lblSubjudulLaporan.setWordWrap(True)
        self.lblSubjudulLaporan.setProperty("type", "subtitle")
        lay.insertWidget(1, self.lblSubjudulLaporan)

    def _sisip_konteks_laporan(self):
        """[UI] Label konteks (kelas · mapel + bulan tahun) di atas tabel."""
        page = getattr(self.main, "pageLaporan", None)
        if page is None or self.lblLaporanKonteks is not None:
            return
        lay = page.layout()
        if lay is None:
            return
        self.lblLaporanKonteks = QLabel("Pilih kelas dan periode untuk melihat laporan.")
        self.lblLaporanKonteks.setObjectName("lblLaporanKonteks")
        self.lblLaporanKonteks.setWordWrap(True)
        self.lblLaporanKonteks.setStyleSheet(
            f"font-size: 13px; font-weight: 700; color: {theme.palette()['TEXT2']}; background: transparent;")
        lay.insertWidget(3, self.lblLaporanKonteks)

    def _sisip_empty_state(self):
        """[UI] Empty-state label di dalam cardTabelLaporan (di bawah tabel)."""
        card = getattr(self.main, "cardTabelLaporan", None)
        if card is None or self.lblLaporanEmpty is not None:
            return
        lay = card.layout()
        if lay is None:
            return
        self.lblLaporanEmpty = QLabel(
            "Belum Ada Data\n\nBelum ada data absensi untuk periode yang dipilih.")
        self.lblLaporanEmpty.setObjectName("lblLaporanEmpty")
        self.lblLaporanEmpty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lblLaporanEmpty.setWordWrap(True)
        self.lblLaporanEmpty.setStyleSheet(
            f"color: {theme.palette()['MUTED']}; font-size: 14px; font-weight: 600; background: transparent;")
        self.lblLaporanEmpty.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.lblLaporanEmpty.hide()
        lay.addWidget(self.lblLaporanEmpty, 1)

    def _set_report_state(self, ada_data: bool):
        """[UI STATE] Toggle tabel vs empty-state. LOADING -> tabel kosong + empty 'Memuat'."""
        tbl = getattr(self.main, "tableRekap", None)
        if tbl is not None and hasattr(tbl, "setVisible"):
            tbl.setVisible(ada_data)
        if self.lblLaporanEmpty is not None:
            self.lblLaporanEmpty.setVisible(not ada_data)

    def _update_konteks(self):
        """[UI] Perbarui label konteks dari combobox (kelas · mapel · periode)."""
        if self.lblLaporanKonteks is None:
            return
        kelas = ""
        try:
            kelas = self.main.comboLapKelas.currentText().strip()
        except Exception:
            pass
        # mapel dari cache kelas (data nyata, bukan fabrikasi)
        mapel = ""
        try:
            id_kelas = self.map_kelas.get(kelas)
            if id_kelas is not None:
                cache = getattr(self.main, "_kelas_cache", None) or []
                for k in cache:
                    if k.get("id") == id_kelas:
                        mapel = k.get("mata_pelajaran", "") or ""
                        break
        except Exception:
            pass
        bulan = ""
        tahun = ""
        try:
            bulan = self.main.comboLapBulan.currentText().strip()
        except Exception:
            pass
        try:
            tahun = self._year_terpilih()
        except Exception:
            pass
        bagian = "Laporan Akademik"
        if kelas:
            bagian = kelas
            if mapel:
                bagian += f" · {mapel}"
        if bulan and bulan != "Semua Bulan":
            bagian += f"\n{bulan} {tahun}"
        elif tahun:
            bagian += f"\nTahun {tahun}"
        self.lblLaporanKonteks.setText(bagian)

    def _apply_theme_to_report_table(self):
        """[THEME REACTIVITY] Ridipinge i QTableWidgetItem esistenti usando i
        token del tema ATTUALE, senza ricreare righe né rifetch dati.

        Gli item QTableWidgetItem hanno foreground esplicito (QColor) che
        prevale sui QSS; senza questo restyle il toggle LIGHT<->DARK lascia
        colori stale nel corpo tabella.
        """
        tabel = getattr(self.main, "tableRekap", None)
        if tabel is None:
            return
        p = theme.palette()
        try:
            rows = tabel.rowCount()
        except Exception:
            return
        for row in range(rows):
            try:
                item_no = tabel.item(row, 0)
                if item_no is not None:
                    item_no.setForeground(QColor(p["TEXT"]))
                item_nis = tabel.item(row, 1)
                if item_nis is not None:
                    item_nis.setForeground(QColor(p["TEXT"]))
                item_nama = tabel.item(row, 2)
                if item_nama is not None:
                    item_nama.setForeground(QColor(p["TEXT"]))
                for col in (3, 4, 5, 6):
                    item = tabel.item(row, col)
                    if item is not None:
                        item.setForeground(QColor(p["TEXT"]))
                item_persen = tabel.item(row, 7)
                if item_persen is not None:
                    try:
                        persen = float(str(item_persen.text()).replace("%", "").strip() or 0)
                    except (ValueError, AttributeError):
                        persen = 0
                    if persen < 50:
                        item_persen.setForeground(QColor(p["ERROR"]))
                    elif persen < 75:
                        item_persen.setForeground(QColor(p["WARNING"]))
                    else:
                        item_persen.setForeground(QColor(p["SUCCESS"]))
                item_nilai = tabel.item(row, 8)
                if item_nilai is not None:
                    try:
                        rata_nilai = float(str(item_nilai.text()).strip() or 0)
                    except (ValueError, AttributeError):
                        rata_nilai = 0
                    if rata_nilai < 75:
                        item_nilai.setForeground(QColor(p["ERROR"]))
                    else:
                        item_nilai.setForeground(QColor(p["TEXT"]))
            except Exception:
                continue

    def _apply_theme_to_labels(self):
        """[THEME REACTIVITY] Aggiorna i label dinamici della pagina (konteks,
        empty, subtitle) ai token correnti senza ricreare widget."""
        p = theme.palette()
        if self.lblLaporanKonteks is not None:
            self.lblLaporanKonteks.setStyleSheet(
                f"font-size: 13px; font-weight: 700; color: {p['TEXT2']}; background: transparent;")
        if self.lblLaporanEmpty is not None:
            self.lblLaporanEmpty.setStyleSheet(
                f"color: {p['MUTED']}; font-size: 14px; font-weight: 600; background: transparent;")
        if self.lblSubjudulLaporan is not None:
            # segue il tema (nessun colore hardcoded light)
            self.lblSubjudulLaporan.setStyleSheet(
                f"color: {p['MUTED']}; font-size: 12.5px; background: transparent;")

    def rerender_theme(self):
        """Chiamato da MainWindow.ganti_tema().
        Solo UI restyle -- NESSUN refetch/network, NESSUN reset dati."""
        try:
            self._apply_theme_to_labels()
            self._apply_theme_to_report_table()
            self._update_konteks()
        except Exception as e:
            print(f"⚠️ rerender_theme laporan: {e}")

    def setup_halaman_laporan(self):
        try:
            # 1. Setup Tabel (Tambah Kolom RATA NILAI)
            headers = ["NO", "NIS", "NAMA SISWA", "H", "S", "I", "A", "% HADIR", "RATA NILAI"]
            self.main.tableRekap.setColumnCount(len(headers))
            self.main.tableRekap.setHorizontalHeaderLabels(headers)
            
            # Styling tabel diambil dari tema global (ui/theme.py) agar
            # konsisten di mode terang & gelap -- tanpa warna hardcode.
            header = self.main.tableRekap.horizontalHeader()
            header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch) # Nama melar

            table = self.main.tableRekap
            # [RESPONSIVE] Priorità kolom: NO/NIS/H/S/I/A compact,
            # NAMA stretch, % HADIR e NILAI medium. Min-section-size per
            # kolom permette lo scroll orizzontale (meglio del clipping).
            try:
                header.setMinimumSectionSize(30)
            except Exception:
                pass
            table.setColumnWidth(0, 44)  # NO
            table.setColumnWidth(1, 90)  # NIS
            table.setColumnWidth(3, 44)  # H
            table.setColumnWidth(4, 44)  # S
            table.setColumnWidth(5, 44)  # I
            table.setColumnWidth(6, 44)  # A
            table.setColumnWidth(7, 80)  # %
            table.setColumnWidth(8, 96)  # NILAI
            # NAMA stretch: larghezza di partenza per una lettura comoda
            table.setColumnWidth(2, 240)
            # Horizontal scroll solo quando il viewport non basta
            table.setHorizontalScrollBarPolicy(
                Qt.ScrollBarPolicy.ScrollBarAsNeeded)
            table.setAlternatingRowColors(True)
            table.setSortingEnabled(False)

            # 2. Isi Dropdown Bulan (default: bulan BERJALAN, bukan "Semua Bulan")
            self.main.comboLapBulan.clear()
            self.main.comboLapBulan.addItems(["Semua Bulan", "Januari", "Februari", "Maret", "April", "Mei", "Juni", 
                                             "Juli", "Agustus", "September", "Oktober", "November", "Desember"])
            self.main.comboLapBulan.setCurrentIndex(datetime.now().month)  # index = nomor bulan

            # [FIX BULAN+TAHUN] Tambah selector TAHUN di samping bulan agar filter
            # tidak ambigu lintas tahun (backend memakai tahun yang dikirim).
            if not hasattr(self.main, "comboLapBulanYear") or self.main.comboLapBulanYear is None:
                year_combo = QComboBox()
                year_combo.setObjectName("comboLapBulanYear")
                year_combo.setAccessibleName("Tahun")
                tahun_sekarang = datetime.now().year
                for y in range(tahun_sekarang - 2, tahun_sekarang + 3):
                    year_combo.addItem(str(y))
                year_combo.setCurrentText(str(tahun_sekarang))
                self.main.comboLapBulanYear = year_combo
                # Sisipkan setelah comboLapBulan di layout yang sama
                parent = self.main.comboLapBulan.parentWidget()
                lay = parent.layout() if parent else None
                if lay is not None:
                    idx = lay.indexOf(self.main.comboLapBulan)
                    if idx >= 0:
                        lay.insertWidget(idx + 1, year_combo)
                    else:
                        lay.addWidget(year_combo)
            self.comboLapBulanYear = self.main.comboLapBulanYear

            # [UI] Load awal + auto-load (kelas pertama).
            self._sisip_judul_subjudul()
            self._sisip_konteks_laporan()
            self._sisip_empty_state()
            self._update_konteks()

            # 3. KONEKSI TOMBOL & AUTO-LOAD
            self.main.btnTampilkan.clicked.connect(self.aksi_tampilkan_laporan)
            self.main.btnExportExcel.clicked.connect(self.aksi_export_excel)
            self.main.btnCetakPDF.clicked.connect(self.aksi_cetak_pdf)

            # [UX] Ganti kelas -> laporan langsung diperbarui tanpa klik "Tampilkan"
            self.main.comboLapKelas.currentIndexChanged.connect(self._on_kelas_berubah)
            # [FIX] Ganti bulan/tahun juga langsung muat ulang (bukan data stale)
            self.main.comboLapBulan.currentIndexChanged.connect(self._on_filter_period_ubah)
            if hasattr(self.main, "comboLapBulanYear"):
                self.main.comboLapBulanYear.currentIndexChanged.connect(self._on_filter_period_ubah)
            self.main.btnTampilkan.setEnabled(False)  # aktif setelah daftar kelas siap

        except Exception as e:
            print(f"⚠️ Error Setup Laporan: {e}")

    def muat_list_kelas(self):
        """[ASYNC + CACHE] Mengambil daftar kelas, lalu LANGSUNG menampilkan
        laporan kelas pertama (tanpa perlu klik apa pun)."""
        nip = getattr(self.main, 'user', {}).get('nip')
        if not nip: return

        # Gunakan cache bersama dari halaman Kelas bila tersedia (hemat request)
        cached = []
        try:
            kelas_ctrl = getattr(self.main, 'kelas_ctrl', None)
            if kelas_ctrl and getattr(kelas_ctrl, 'dataset_kelas', []):
                cached = list(kelas_ctrl.dataset_kelas)
        except Exception:
            pass

        if cached:
            self._terima_list_kelas(cached)
            return

        self.main.btnTampilkan.setEnabled(False)
        self._thread_lap0 = run_async(
            database.secure_ambil_daftar_kelas,
            self._terima_list_kelas,
            lambda p: (self.main.btnTampilkan.setEnabled(True),
                       print(f"Error muat kelas: {p}")),
        )

    def _terima_list_kelas(self, daftar_kelas):
        """Isi dropdown lalu render laporan pertama otomatis."""
        self._sedang_isi = True
        self.main.comboLapKelas.blockSignals(True)
        self.main.comboLapKelas.clear()
        self.map_kelas = {}

        for k in daftar_kelas or []:
            nama_tampil = k.get('nama_kelas', 'Tanpa Nama')
            id_asli = k.get('id')
            self.main.comboLapKelas.addItem(nama_tampil)
            self.map_kelas[nama_tampil] = id_asli

        self.main.comboLapKelas.blockSignals(False)
        self._sedang_isi = False
        self.main.btnTampilkan.setEnabled(bool(self.map_kelas))

        # [UX] Langsung tampilkan laporan kelas pertama
        if self.map_kelas:
            self.aksi_tampilkan_laporan()

    def _on_kelas_berubah(self, _index):
        """Slot dropdown kelas — abaikan saat sedang mengisi daftar."""
        if not self._sedang_isi and self.map_kelas:
            self.aksi_tampilkan_laporan()

    def _on_filter_period_ubah(self, _index):
        """Slot bulan/tahun berubah — muat ulang laporan agar tidak menampilkan data stale."""
        if not self._sedang_isi and self.map_kelas:
            self.aksi_tampilkan_laporan()

    def _year_terpilih(self) -> str:
        """Tahun yang dipilih user (default: tahun berjalan)."""
        try:
            combo = getattr(self.main, "comboLapBulanYear", None)
            if combo is not None:
                return combo.currentText().strip()
        except Exception:
            pass
        return str(datetime.now().year)

    def aksi_tampilkan_laporan(self, *_args):
        """
        [ASYNC] Menampilkan laporan dengan memanggil fungsi agregasi di sisi server.
        Semua perhitungan berat terjadi di server; UI tidak pernah membeku.
        """
        nama_kelas = self.main.comboLapKelas.currentText()
        if not nama_kelas or nama_kelas not in self.map_kelas:
            return  # belum ada kelas siap (auto-mode: tanpa popup)

        id_kelas = self.map_kelas.get(nama_kelas)
        filter_bulan = self.main.comboLapBulan.currentText()
        
        bulan_angka = None
        map_bulan_angka = {
            "Januari": 1, "Februari": 2, "Maret": 3, "April": 4, "Mei": 5, "Juni": 6,
            "Juli": 7, "Agustus": 8, "September": 9, "Oktober": 10, "November": 11, "Desember": 12
        }
        if filter_bulan != "Semua Bulan":
            bulan_angka = map_bulan_angka.get(filter_bulan)

        tahun_terpilih = self._year_terpilih()

        # Status loading & cegah klik ganda
        self.main.btnTampilkan.setEnabled(False)
        self.main.tableRekap.setRowCount(0)
        self._reset_statistik("Memuat...")
        self._update_konteks()
        if self.lblLaporanEmpty is not None:
            self.lblLaporanEmpty.setText("Memuat laporan...")
        self._set_report_state(False)

        self._thread_lap1 = run_async(
            database.secure_get_attendance_report,
            self._render_laporan,
            self._gagal_muat_laporan,
            id_kelas, bulan_angka, tahun_terpilih,
        )

    def _reset_statistik(self, teks_alpa="-"):
        if hasattr(self.main, 'label_9'): self.main.label_9.setText("0")
        if hasattr(self.main, 'label_11'): self.main.label_11.setText("0%")
        if hasattr(self.main, 'label_13'): self.main.label_13.setText(teks_alpa)

    def _gagal_muat_laporan(self, pesan):
        self.main.btnTampilkan.setEnabled(True)
        self._reset_statistik("-")
        print(f"Error menampilkan laporan: {pesan}")
        if self.lblLaporanEmpty is not None:
            self.lblLaporanEmpty.setText("Gagal memuat laporan.\nPeriksa koneksi lalu coba lagi.")
            self._set_report_state(False)
        QMessageBox.warning(self.main, "Error",
                            f"Gagal mengambil data laporan dari server: {pesan}")

    def _render_laporan(self, report_data):
        try:
            if not report_data or 'report' not in report_data or 'summary' not in report_data:
                # [FIX] Belum ada absensi pada periode ini: tampilkan empty state honest
                # (bukan data semua-siswa-0 yang tampak seperti all-month).
                self.main.tableRekap.setRowCount(0)
                self._reset_statistik("-")
                if self.lblLaporanEmpty is not None:
                    self.lblLaporanEmpty.setText(
                        "Belum Ada Data\n\nBelum ada data absensi untuk periode yang dipilih.")
                    self._set_report_state(False)
                return

            final_report = report_data['report']
            summary = report_data['summary']
            total_pertemuan_valid = summary.get('total_pertemuan', 0)

            # [FIX EMPTY MONTH] Jika bulan terpilih dan total_pertemuan = 0:
            # menampilkan tabel kosong + statistik 0 (honest), bukan semua-siswa-0.
            if total_pertemuan_valid == 0 or not final_report:
                self.main.tableRekap.setRowCount(0)
                self._reset_statistik("-")
                if self.lblLaporanEmpty is not None:
                    self.lblLaporanEmpty.setText(
                        "Belum Ada Data\n\nBelum ada data absensi untuk periode yang dipilih.")
                    self._set_report_state(False)
                return

            colors = theme.palette()
            self.main.tableRekap.setRowCount(len(final_report))
            # [UI STATE] Ada data -> tampilkan tabel, sembunyikan empty-state.
            self._set_report_state(True)

            for row, data in enumerate(final_report):
                # Data sudah dihitung di server, tinggal ditampilkan.
                persen = data.get('persen_hadir', 0)
                rata_nilai = data.get('rata_nilai', 0)

                # [THEME REACTIVITY] Nota: i setForeground inline qui sotto
                # vengono sovrascritti a fine render da
                # _apply_theme_to_report_table() (fonte unica per il tema);
                # il QColor del tema attuale prevale sempre.
                item_no = QTableWidgetItem(str(row+1))
                item_no.setForeground(QColor(colors["TEXT"]))
                self.main.tableRekap.setItem(row, 0, item_no)
                
                item_nis = QTableWidgetItem(str(data.get('nis', '')))
                item_nis.setForeground(QColor(colors["TEXT"]))
                self.main.tableRekap.setItem(row, 1, item_nis)
                
                item_nama = QTableWidgetItem(data.get('nama', ''))
                item_nama.setForeground(QColor(colors["TEXT"]))
                self.main.tableRekap.setItem(row, 2, item_nama)
                
                for col, key in enumerate(['H', 'S', 'I', 'A']):
                    item = QTableWidgetItem(str(data.get(key, 0)))
                    item.setForeground(QColor(colors["TEXT"]))
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    self.main.tableRekap.setItem(row, 3+col, item)

                item_persen = QTableWidgetItem(f"{persen:.1f}%")
                item_persen.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if persen < 50: item_persen.setForeground(QColor(colors["ERROR"]))
                elif persen < 75: item_persen.setForeground(QColor(colors["WARNING"]))
                else: item_persen.setForeground(QColor(colors["SUCCESS"]))
                self.main.tableRekap.setItem(row, 7, item_persen)

                item_nilai = QTableWidgetItem(f"{rata_nilai:.1f}")
                item_nilai.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if rata_nilai < 75: 
                    item_nilai.setForeground(QColor(colors["ERROR"]))
                    item_nilai.setToolTip("Di bawah KKM")
                else:
                    item_nilai.setForeground(QColor(colors["TEXT"]))
                    
                self.main.tableRekap.setItem(row, 8, item_nilai)

            # [THEME REACTIVITY] Fonte unica per i colori del corpo tabella:
            # applica i token del tema attuale a tutti gli item (stesso
            # percorso usato dal toggle LIGHT<->DARK).
            self._apply_theme_to_report_table()

            # 3. [EFFICIENT] Update statistik dari data ringkasan yang sudah jadi.
            try:
                avg_kelas = summary.get('rata_kehadiran_kelas', 0)
                alpa_tertinggi = summary.get('alpa_tertinggi', {})
                nama_alpa_tertinggi = alpa_tertinggi.get('nama', '-')
                jumlah_alpa = alpa_tertinggi.get('jumlah', 0)

                if hasattr(self.main, 'label_9'):
                    self.main.label_9.setText(str(total_pertemuan_valid))
                
                if hasattr(self.main, 'label_11'):
                    self.main.label_11.setText(f"{avg_kelas:.1f}%")

                if hasattr(self.main, 'label_13'):
                    teks_alpa = f"{nama_alpa_tertinggi} ({jumlah_alpa})" if jumlah_alpa > 0 else "-"
                    self.main.label_13.setText(teks_alpa)

            except Exception as e:
                print(f"Error update label: {e}")

        except Exception as e:
            print(f"Error merender laporan: {e}")
            self._reset_statistik("-")
        finally:
            # Selalu aktifkan kembali tombol setelah selesai (sukses/gagal)
            self.main.btnTampilkan.setEnabled(True)

    def aksi_export_excel(self):
        if self.main.tableRekap.rowCount() == 0:
            QMessageBox.warning(self.main, "Kosong", "Tampilkan data terlebih dahulu.")
            return

        nama_kelas = self.main.comboLapKelas.currentText()
        filter_bulan = self.main.comboLapBulan.currentText()
        tahun_terpilih = self._year_terpilih()
        suffix = ""
        if filter_bulan != "Semua Bulan":
            suffix = f"_{filter_bulan}_{tahun_terpilih}"
        nama_file = f"Laporan_Absensi_{nama_kelas}{suffix}.xlsx"
        path, _ = QFileDialog.getSaveFileName(self.main, "Simpan Excel", nama_file, "Excel Files (*.xlsx)")
        if not path: return

        try:
            # Impor pandas secara lazy agar startup aplikasi tidak lambat
            import pandas as pd

            headers = [self.main.tableRekap.horizontalHeaderItem(col).text() for col in range(self.main.tableRekap.columnCount())]
            rows = []
            for row in range(self.main.tableRekap.rowCount()):
                row_data = []
                for col in range(self.main.tableRekap.columnCount()):
                    item = self.main.tableRekap.item(row, col)
                    row_data.append(item.text() if item else "")
                rows.append(row_data)

            df = pd.DataFrame(rows, columns=headers)
            df.to_excel(path, index=False)
            QMessageBox.information(self.main, "Sukses", f"Data berhasil diekspor ke: {path}")
            
            if platform.system() == 'Windows':
                os.startfile(path)
            elif platform.system() == 'Darwin':
                subprocess.run(['open', path])
            else:
                subprocess.run(['xdg-open', path])
        except Exception as e:
            QMessageBox.critical(self.main, "Error", f"Gagal simpan Excel: {e}")

    def aksi_cetak_pdf(self):
        if not LIBRARY_PDF_ADA:
            QMessageBox.critical(self.main, "Error", "Library 'reportlab' belum diinstall.")
            return

        if self.main.tableRekap.rowCount() == 0:
            QMessageBox.warning(self.main, "Data Kosong", "Tampilkan data terlebih dahulu.")
            return

        nama_kelas = self.main.comboLapKelas.currentText()
        filter_bulan_pdf = self.main.comboLapBulan.currentText()
        tahun_pdf = self._year_terpilih()
        suffix_pdf = ""
        if filter_bulan_pdf != "Semua Bulan":
            suffix_pdf = f"_{filter_bulan_pdf}_{tahun_pdf}"
        path, _ = QFileDialog.getSaveFileName(self.main, "Simpan PDF", f"Laporan_{nama_kelas}{suffix_pdf}.pdf", "PDF Files (*.pdf)")
        if not path: return

        try:
            doc = SimpleDocTemplate(
                path, 
                pagesize=A4,
                leftMargin=30, rightMargin=30,
                topMargin=30, bottomMargin=30
            )
            elements = []
            styles = getSampleStyleSheet()

            # Styling Teks PDF agar Hitam Pekat & Jelas Terbaca
            style_title = ParagraphStyle(
                'TitleStyle',
                parent=styles['Title'],
                fontName='Helvetica-Bold',
                fontSize=16,
                leading=20,
                textColor=colors.HexColor("#0F172A")
            )

            style_subjudul = ParagraphStyle(
                'SubStyle',
                parent=styles['Normal'],
                fontName='Helvetica-Bold',
                fontSize=10,
                leading=14,
                textColor=colors.HexColor("#334155")
            )

            style_normal = ParagraphStyle(
                'NormalStyle',
                parent=styles['Normal'],
                fontSize=8,
                leading=10,
                textColor=colors.HexColor("#0F172A")
            )

            style_header = ParagraphStyle(
                'HeaderStyle',
                parent=styles['Normal'],
                fontSize=8,
                leading=10,
                fontName='Helvetica-Bold',
                textColor=colors.whitesmoke
            )

            judul = Paragraph("<b>Laporan Kehadiran & Nilai Siswa</b>", style_title)
            elements.append(judul)
            
            subjudul_teks = f"Kelas: {nama_kelas}&nbsp;&nbsp;&nbsp;|&nbsp;&nbsp;&nbsp;Bulan: {self.main.comboLapBulan.currentText()}"
            subjudul = Paragraph(subjudul_teks, style_subjudul)
            elements.append(subjudul)
            elements.append(Spacer(1, 15))

            raw_headers = ["NO", "NIS", "NAMA SISWA", "H", "S", "I", "A", "%", "NILAI"]
            data_tabel = [[Paragraph(h, style_header) for h in raw_headers]]
            
            for row in range(self.main.tableRekap.rowCount()):
                baris = []
                for col in range(self.main.tableRekap.columnCount()):
                    item = self.main.tableRekap.item(row, col)
                    text = item.text() if item else ""
                    baris.append(Paragraph(text, style_normal))
                data_tabel.append(baris)

            col_widths = [25, 55, 175, 30, 30, 30, 30, 45, 55]

            tabel_pdf = Table(data_tabel, colWidths=col_widths)
            style_tabel = TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#2563EB")),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                ('TOPPADDING', (0, 0), (-1, -1), 4),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
            ])
            tabel_pdf.setStyle(style_tabel)
            elements.append(tabel_pdf)
            
            doc.build(elements)
            
            QMessageBox.information(self.main, "Sukses", f"PDF berhasil dibuat!\nLokasi: {path}")
            
            if platform.system() == 'Windows':
                os.startfile(path)
            elif platform.system() == 'Darwin':
                subprocess.run(['open', path])
            else:
                subprocess.run(['xdg-open', path])

        except Exception as e:
            QMessageBox.critical(self.main, "Gagal", f"Gagal membuat PDF: {e}")