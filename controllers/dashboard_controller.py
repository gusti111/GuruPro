from PySide6.QtCore import QTimer
from services import database_service as database
from controllers.workers import run_async
from datetime import datetime

class DashboardController:
    def __init__(self, main_window):
        self.main = main_window
        
        # Timer Jam (Update tiap 1 detik)
        self.timer_jam = QTimer()
        
        # Timer Data (Update tiap 30 detik agar data sinkron dengan HP)
        self.timer_data = QTimer()
        
        self.kelas_aktif_sekarang = None
        self.list_kelas_hari_ini = [] # Menyimpan semua kelas hari ini

        # Mapping Hari Inggris -> Indonesia
        self.hari_indo = {
            "Monday": "Senin", "Tuesday": "Selasa", "Wednesday": "Rabu",
            "Thursday": "Kamis", "Friday": "Jumat", "Saturday": "Sabtu", "Sunday": "Minggu"
        }
        
        # Mapping Bulan
        self.bulan_indo = {
            1: "Januari", 2: "Februari", 3: "Maret", 4: "April", 5: "Mei", 6: "Juni",
            7: "Juli", 8: "Agustus", 9: "September", 10: "Oktober", 11: "November", 12: "Desember"
        }

    def setup_halaman_dashboard(self):
        try:
            # 1. Jalankan Jam Digital
            self.update_waktu()
            self.timer_jam.timeout.connect(self.update_waktu)
            self.timer_jam.start(1000)

            # 2. Auto-refresh tiap 30 detik, HANYA saat halaman dashboard terlihat
            self.muat_data_dashboard() # Load pertama
            self.timer_data.timeout.connect(self._refresh_jika_terlihat)
            self.timer_data.start(30000) 

            # 3. Koneksi Tombol "Mulai Kelas" (controller dibuat sekali per sesi login)
            if hasattr(self.main, "btnMulaiKelas"):
                self.main.btnMulaiKelas.clicked.connect(self.aksi_pindah_ke_mengajar)

        except Exception as e:
            print(f"[PERINGATAN] Error Setup Dashboard: {e}")

    def update_waktu(self):
        """Mengupdate Label Jam dan Tanggal secara Realtime"""
        sekarang = datetime.now()
        
        # Format Jam
        jam_str = sekarang.strftime("%H:%M:%S")
        if hasattr(self.main, 'labelJam'):
            self.main.labelJam.setText(jam_str)
        
        # Format Tanggal
        hari_eng = sekarang.strftime("%A")
        hari_id = self.hari_indo.get(hari_eng, hari_eng)
        tanggal = sekarang.day
        bulan_id = self.bulan_indo[sekarang.month]
        tahun = sekarang.year
        
        tanggal_full = f"{hari_id}, {tanggal} {bulan_id} {tahun}"
        if hasattr(self.main, 'labelTanggal'):
            self.main.labelTanggal.setText(tanggal_full)

    def muat_data_dashboard(self):
        """[ASYNC] Ambil ringkasan dashboard di background thread agar UI mulus."""
        try:
            if not self.main.user: return

            # Placeholder skeleton selagi memuat
            if hasattr(self.main, 'lblIsiJadwal'):
                self.main.lblIsiJadwal.setText("Memuat jadwal...")
            if hasattr(self.main, 'lblIsiInfo'):
                self.main.lblIsiInfo.setText("Memeriksa sistem...")
        except Exception as e:
            print(f"[PERINGATAN] Gagal menyiapkan dashboard: {e}")
            return

        # Panggilan network berjalan di thread terpisah (UI tetap responsif)
        self._thread_dash = run_async(
            database.secure_get_dashboard_summary,
            self._terima_data_dashboard,
            lambda p: print(f"[PERINGATAN] Gagal memuat dashboard: {p}"),
        )

    def _refresh_jika_terlihat(self):
        """Hemat resource: jangan polling server saat halaman lain dibuka."""
        page = getattr(self.main, 'pageDashboard', None)
        stacked = getattr(self.main, 'stackedWidget', None)
        if page is None or stacked is None or stacked.currentWidget() is page:
            self.muat_data_dashboard()

    def _terima_data_dashboard(self, dashboard_data):
        """Render ringkasan dari server ke UI (dipanggil di main thread)."""
        try:
            if not dashboard_data:
                print("[PERINGATAN] Gagal mendapatkan data dashboard dari server.")
                return

            # 2. [EFFICIENT] Proses data jadwal yang sudah jadi dari server.
            schedule_info = dashboard_data.get('schedule', {})
            self.list_kelas_hari_ini = schedule_info.get('classes_today', [])
            jumlah_kelas = schedule_info.get('count', 0)
            hari_ini = schedule_info.get('day_name', 'Hari Ini')

            if jumlah_kelas > 0:
                self.kelas_aktif_sekarang = self.list_kelas_hari_ini[0]
                self.main.lblJudulJadwal.setText(f"Ada {jumlah_kelas} Kelas Hari Ini")
                info = f"{self.kelas_aktif_sekarang['nama_kelas']} | {self.kelas_aktif_sekarang['mata_pelajaran']}"
                if jumlah_kelas > 1:
                    info += f" (+{jumlah_kelas-1} lainnya)"
                self.main.lblIsiJadwal.setText(info)
                self.main.btnMulaiKelas.setEnabled(True)
                self.main.btnMulaiKelas.setText("Mulai Kelas")
            else:
                self.main.lblJudulJadwal.setText("Tidak Ada Jadwal")
                self.main.lblIsiJadwal.setText(f"Hari {hari_ini} kamu bebas tugas.")
                self.main.btnMulaiKelas.setEnabled(False)
                self.main.btnMulaiKelas.setText("Santai Dulu")
                self.kelas_aktif_sekarang = None

            # 3. [EFFICIENT] Proses data statistik yang sudah jadi dari server.
            stats_info = dashboard_data.get('stats', {})
            persen_hadir = stats_info.get('overall_attendance_percent', 0)

            # [FIX CONSISTENCY] Il card "Kelas" usa total_classes (stesso totale
            # della pagina Kelas), non schedule.count (sole classi con jadwal oggi).
            total_kelas = stats_info.get('total_classes')
            if total_kelas is None:
                total_kelas = jumlah_kelas  # fallback backend legacy
            
            # Update UI Kartu Statistik
            if hasattr(self.main, 'lblKelasAktif'):
                self.main.lblKelasAktif.setText(str(total_kelas))
            self.main.lblAngkaHadir.setText(f"{persen_hadir}%")
            self.main.lblAngkaTugas.setText(str(stats_info.get('tasks_count', 0)))
            self.main.lblIsiInfo.setText("Sistem Stabil")

            # [HOOK SHELL v2] Count-up statistik + timeline jadwal
            if hasattr(self.main, "render_stat_countup"):
                self.main.render_stat_countup({
                    "kelas": total_kelas,
                    "siswa": stats_info.get("total_students", 0),
                    "kehadiran": persen_hadir,
                    "tugas": stats_info.get("tasks_count", 0),
                })
            if hasattr(self.main, "render_timeline"):
                self.main.render_timeline(self.list_kelas_hari_ini)

        except Exception as e:
            print(f"[PERINGATAN] Gagal memuat data dashboard: {e}")

    def aksi_pindah_ke_mengajar(self):
        """Pindah ke Halaman Mengajar"""
        if self.kelas_aktif_sekarang:
            # Pindah halaman
            self.main.stackedWidget.setCurrentWidget(self.main.pageMengajar)
            
            # Update Navigasi Sidebar (Visual)
            self.main.btnNavDashboard.setChecked(False)
            self.main.btnNavMengajar.setChecked(True)
            
            # Panggil fungsi di MengajarController
            if hasattr(self.main, 'mengajar_ctrl'):
                self.main.mengajar_ctrl.buka_kelas_spesifik(
                    self.kelas_aktif_sekarang['id'],
                    self.kelas_aktif_sekarang['nama_kelas']
                )
