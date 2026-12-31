from PySide6.QtWidgets import (QWidget, QLabel, QPushButton, QFrame, QVBoxLayout, 
                             QHBoxLayout, QGridLayout, QScrollArea, QDialog, 
                             QMessageBox, QInputDialog)
from PySide6.QtWidgets import QSizePolicy
from PySide6.QtGui import QPixmap, QImage
from PySide6.QtCore import Qt, QTimer, QObject, Signal
import qrcode # For QR code generation
import io
import uuid
from datetime import datetime, timezone
from services import database_service as database
from ui import theme
from ui.icons import icon as app_icon

# --- CLASS SINYAL (JEMBATAN THREADING - WAJIB ADA) ---
class DeviceSignals(QObject):
    update_data = Signal(list)        # Sinyal update data mentah
    device_connected = Signal(str)    
    request_refresh = Signal()        
    request_nav = Signal(int)         

class PerangkatController:
    def __init__(self, main_window):
        self.main = main_window
        self.layout_utama = None
        self.container_devices = None
        self.grid_devices = None
        self.dialog_qr = None
        self.current_qr_session = None
        self.listener_devices = None
        self.timer_cek = None
        
        self.local_device_data = [] 
        
        self.timer_poll_devices = QTimer()
        
        # Inisialisasi Sinyal
        self.signals = DeviceSignals()
        self.signals.update_data.connect(self.handle_database_update)
        self.signals.device_connected.connect(self.on_device_connected)
        self.signals.request_refresh.connect(self.handle_refresh)
        self.signals.request_nav.connect(self.handle_navigasi)

    def setup_halaman_perangkat(self):
        """Membangun ulang tampilan Perangkat"""
        try:
            self.bersihkan_ui_bawaan()

            if self.main.pagePerangkat.layout():
                QWidget().setLayout(self.main.pagePerangkat.layout())
            
            self.layout_utama = QVBoxLayout(self.main.pagePerangkat)
            # Halaman berada di dalam contentArea yang sudah punya padding,
            # sehingga margin lokal 0 membuat semua halaman rata kiri-kanan.
            self.layout_utama.setContentsMargins(0, 0, 0, 0)
            self.layout_utama.setSpacing(16)

            # HEADER
            header_layout = QHBoxLayout()
            lbl_judul = QLabel("Manajemen Perangkat")
            lbl_judul.setObjectName("pageTitle")
            header_info = QVBoxLayout()
            header_info.setSpacing(3)
            header_info.addWidget(lbl_judul)
            lbl_sub = QLabel("Kelola perangkat yang terhubung dan status koneksinya.")
            lbl_sub.setObjectName("pageSubtitle")
            header_info.addWidget(lbl_sub)

            self.btn_tambah = QPushButton("+ Hubungkan Baru")
            self.btn_tambah.setObjectName("btnPrimary")
            self.btn_tambah.setCursor(Qt.CursorShape.PointingHandCursor)
            self.btn_tambah.setFixedHeight(42)
            self.btn_tambah.clicked.connect(self.buka_dialog_qr)

            header_layout.addLayout(header_info)
            header_layout.addStretch()
            header_layout.addWidget(self.btn_tambah)
            self.layout_utama.addLayout(header_layout)

            self.summary_frame, self.summary_labels = self._buat_ringkasan()
            self.layout_utama.addWidget(self.summary_frame)

            pairing_title = QLabel("Pairing Perangkat")
            pairing_title.setObjectName("sectionTitle")
            self.layout_utama.addWidget(pairing_title)
            self._siapkan_qr_panel()

            # SCROLL AREA
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.Shape.NoFrame)
            # Scrollbar mengikuti tema global (light/dark), tanpa warna hardcode.
            scroll.setStyleSheet(
                "QScrollArea { border: none; background: transparent; }")
            
            self.container_devices = QWidget()
            self.container_devices.setStyleSheet("background-color: transparent;")
            
            self.grid_devices = QGridLayout(self.container_devices)
            self.grid_devices.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
            self.grid_devices.setSpacing(16)
            
            scroll.setWidget(self.container_devices)
            self.layout_utama.addWidget(scroll)

            # [PENTING] Lazy Loading: Jangan load data di sini agar start-up cepat
            # self.muat_daftar_perangkat() 

            self.timer_poll_devices.timeout.connect(self.muat_daftar_perangkat)
            self.timer_poll_devices.start(15000) # Poll data dari server setiap 15 detik
        except Exception as e:
            print(f"⚠️ Error Setup Perangkat: {e}")

    def bersihkan_ui_bawaan(self):
        widgets_to_hide = ["lblJudulPerangkat", "cardQrContainer", "frame_4", "lblQrCode", "btnRefreshQr", "lblStatusKoneksi"]
        for name in widgets_to_hide:
            if hasattr(self.main, name):
                widget = getattr(self.main, name)
                if widget:
                    widget.setVisible(False)

    def _siapkan_qr_panel(self):
        """Pertahankan QR card legacy sebagai panel pairing halaman utama."""
        card = getattr(self.main, "cardQrContainer", None)
        if card is None:
            return

        card.setVisible(True)
        card.setMinimumHeight(220)
        card.setMaximumHeight(260)
        card.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Preferred,
        )
        self.layout_utama.addWidget(card)

        qr_label = getattr(self.main, "lblQrCode", None)
        if qr_label is not None:
            qr_label.setText("QR pairing akan tampil saat sesi dimulai")
            qr_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            qr_label.setMinimumSize(220, 160)
            qr_label.setMaximumSize(320, 180)
            qr_label.setObjectName("qrPlaceholder")
            qr_label.setVisible(True)

        status = getattr(self.main, "lblStatusKoneksi", None)
        if status is not None:
            status.setText("Belum ada sesi pairing aktif")
            status.setVisible(True)

        refresh = getattr(self.main, "btnRefreshQr", None)
        if refresh is not None:
            refresh.setText("Buka QR Pairing")
            refresh.setIcon(app_icon("refresh", theme.palette()["PRIMARY"], 16))
            refresh.setCursor(Qt.CursorShape.PointingHandCursor)
            refresh.setVisible(True)
            refresh.clicked.connect(self.buka_dialog_qr)

    def muat_daftar_perangkat(self):
        """
        [REFACTORED] Mengganti listener on_snapshot dengan panggilan API biasa.
        Polling akan ditangani oleh timer UI.
        """
        if not self.main.user: return

        # Panggil API untuk mendapatkan daftar perangkat
        all_devices = database.secure_pantau_sesi_remote()

        # Filter dan proses data seperti yang dilakukan on_snapshot sebelumnya
        data_list = []
        for d in all_devices:
            # Filter manual: Tampilkan semua KECUALI yang masih 'waiting'
            if d.get('status') != 'waiting':
                data_list.append(d)

        # Cek command (jika ada) - ini adalah pendekatan polling
        for device in data_list:
            cmd_obj = device.get('command')
            # Cek jika cmd_obj adalah dictionary (format perintah baru)
            if isinstance(cmd_obj, dict) and cmd_obj.get('name'):
                # [SECURITY] Proses perintah melalui handler allowlist yang aman
                self._process_remote_command(cmd_obj)
                # Reset command di server setelah dieksekusi
                database.secure_update_status_remote(device['id'], {"command": "none"})
            # Kompatibilitas mundur untuk perintah string sederhana
            elif isinstance(cmd_obj, str) and cmd_obj != "none":
                self._process_remote_command({"name": cmd_obj})
                database.secure_update_status_remote(device['id'], {"command": "none"})

        self.handle_database_update(data_list)

    def handle_database_update(self, data_list):
        self.local_device_data = data_list
        self._perbarui_ringkasan()
        self.render_grid_devices()

    def _buat_ringkasan(self):
        frame = QFrame()
        frame.setObjectName("deviceSummary")
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(24)
        labels = {}
        for key, title in (("connected", "Terhubung"), ("idle", "Tidak Aktif"), ("disconnected", "Terputus")):
            column = QVBoxLayout()
            column.setSpacing(2)
            value = QLabel("0")
            value.setObjectName(f"deviceSummary{key.title()}")
            caption = QLabel(title)
            caption.setObjectName("deviceSummaryCaption")
            column.addWidget(value)
            column.addWidget(caption)
            layout.addLayout(column, 1)
            labels[key] = value
        return frame, labels

    def _perbarui_ringkasan(self):
        counts = {"connected": 0, "idle": 0, "disconnected": 0}
        for device in self.local_device_data:
            status = device.get("status")
            if status in ("disconnected", "disconnected_by_host"):
                counts["disconnected"] += 1
            else:
                status_text, _, _ = self.hitung_status_detail(status, device.get("last_update"))
                counts["connected" if "Online" in status_text else "idle"] += 1
        for key, label in self.summary_labels.items():
            label.setText(str(counts[key]))

    def _process_remote_command(self, command_obj):
        """
        [SECURITY] Memproses objek perintah remote dari database terhadap allowlist di sisi klien.
        Ini mencegah eksekusi perintah yang tidak dikenal atau berbahaya.
        """
        command_name = command_obj.get("name")
        if not command_name: return

        allowed_commands = {
            "buka_dashboard": lambda cmd: self.signals.request_nav.emit(0),
            "buka_kelas":     lambda cmd: self.signals.request_nav.emit(1),
            "save_attendance": self.handle_save_attendance_command,
        }

        handler = allowed_commands.get(command_name)
        if handler:
            print(f"INFO: Menerima perintah remote: '{command_name}'")
            try: handler(command_obj)
            except Exception as e: print(f"ERROR: Gagal eksekusi remote command '{command_name}': {e}")
        else:
            print(f"⚠️ PERINGATAN: Menerima perintah remote yang tidak dikenal atau tidak diizinkan: '{command_name}'. Perintah diabaikan.")

    def render_grid_devices(self):
        # Bersihkan Grid
        for i in reversed(range(self.grid_devices.count())): 
            widget = self.grid_devices.itemAt(i).widget()
            if widget: widget.setParent(None)

        if not self.local_device_data:
            self.tampilkan_empty_state()
            self.btn_tambah.setEnabled(True)
            self.btn_tambah.setText("+ Hubungkan Baru")
            return

        count = 0
        row, col = 0, 0
        max_col = 2 

        for data in self.local_device_data:
            card = self.buat_kartu_device(data)
            self.grid_devices.addWidget(card, row, col)
            col += 1
            if col >= max_col:
                col = 0
                row += 1
            count += 1

        # Kolom diregangkan sama lebar agar kartu sejajar dan memenuhi lebar.
        for c in range(max_col):
            self.grid_devices.setColumnStretch(c, 1)

        if count >= 10:
            self.btn_tambah.setText(f"Limit Penuh ({count}/10)")
            self.btn_tambah.setEnabled(False)
        else:
            self.btn_tambah.setText(f"+ Hubungkan Baru ({count}/10)")
            self.btn_tambah.setEnabled(True)

    def tampilkan_empty_state(self):
        container_empty = QFrame()
        container_empty.setStyleSheet("background: transparent; border: none;")
        layout_empty = QVBoxLayout(container_empty)
        layout_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout_empty.setSpacing(10)

        lbl_icon = QLabel()
        lbl_icon.setPixmap(app_icon("monitor", theme.palette()["MUTED"], 48).pixmap(48, 48))
        lbl_icon.setStyleSheet("border:none; background:transparent;")
        lbl_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)

        lbl_judul = QLabel("Belum Ada Perangkat")
        lbl_judul.setObjectName("sectionTitle")
        lbl_judul.setAlignment(Qt.AlignmentFlag.AlignCenter)

        lbl_sub = QLabel("Scan QR Code untuk menghubungkan HP Anda.")
        lbl_sub.setObjectName("emptyNote")
        lbl_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout_empty.addWidget(lbl_icon)
        layout_empty.addWidget(lbl_judul)
        layout_empty.addWidget(lbl_sub)
        self.grid_devices.addWidget(container_empty, 0, 0, 1, 2) 

    # --- LOGIKA STATUS & WAKTU CERDAS ---
    @staticmethod
    def _to_datetime(value):
        """
        Konversi timestamp dari respons API menjadi datetime aware UTC.
        Mendukung objek datetime maupun string ISO 8601 (format JSON).
        """
        if isinstance(value, datetime):
            dt = value
        elif isinstance(value, str):
            try:
                dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
            except ValueError:
                return None
        else:
            return None
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt

    def hitung_status_detail(self, status_db, last_update_ts):
        """Menentukan status Online/Idle/Disconnected (warna mengikuti tema)."""
        p = theme.palette()
        err = p["ERROR"]
        dis = p["DISABLED"]
        bdr = p["BORDER"]
        onl = p["SUCCESS"]
        war = p["WARNING"]

        # 1. Cek Status Eksplisit (Logout dari HP)
        if status_db == "disconnected":
            return "Terputus (Log Out)", err, f"border-left: 6px solid {err};"

        # 2. Cek Status Eksplisit (Diputus Admin)
        if status_db == "disconnected_by_host":
            return "Terputus (Oleh Admin)", err, f"border-left: 6px solid {err};"

        if not last_update_ts:
            return "Menunggu Data...", dis, f"border-left: 6px solid {bdr};"

        # 3. Cek Waktu (Idle vs Online)
        last_active = self._to_datetime(last_update_ts)
        if not last_active:
            return "Status Unknown", dis, f"border-left: 6px solid {bdr};"
        now = datetime.now(timezone.utc)
        diff = (now - last_active).total_seconds()

        # Toleransi 70 detik (HP kirim heartbeat tiap 30-60s)
        if diff < 70:
            return "Online (Sedang Aktif)", onl, f"border-left: 6px solid {onl};"
        else:
            menit = int(diff / 60)
            return f"Tidak Aktif ({menit} menit lalu)", war, f"border-left: 6px solid {war};"

    def format_jam(self, timestamp):
        dt = self._to_datetime(timestamp)
        if not dt: return "-"
        # Konversi ke zona waktu lokal pengguna secara otomatis
        return dt.astimezone().strftime("%d %b, %H:%M")

    def buat_kartu_device(self, data):
        card = QFrame()
        card.setObjectName("deviceCard")
        card.setFixedHeight(150)
        card.setMinimumWidth(340)
        
        # Ambil Data Status
        status_db = data.get('status') # connected / disconnected
        last_up = data.get('last_update')
        created_at = data.get('created_at')
        
        # Hitung Status Tampilan
        stat_txt, stat_col, border_style = self.hitung_status_detail(status_db, last_up)
        
        waktu_login = self.format_jam(created_at)
        waktu_akses = self.format_jam(last_up)

        nama_tampil = data.get('custom_name') or data.get('connected_device', 'Unknown Device')

        card.setProperty("statusTone", "disconnected" if "Terputus" in stat_txt
                         else "online" if "Online" in stat_txt else "idle")
        
        layout = QHBoxLayout(card)
        layout.setContentsMargins(20, 20, 20, 20)
        
        lbl_icon = QLabel()
        lbl_icon.setPixmap(app_icon("monitor", theme.palette()["PRIMARY"], 32).pixmap(32, 32))
        lbl_icon.setStyleSheet("border: none; background: transparent;")
        layout.addWidget(lbl_icon)

        layout_info = QVBoxLayout()
        layout_info.setSpacing(2)
        
        lbl_nama = QLabel(nama_tampil)
        lbl_nama.setObjectName("deviceName")

        lbl_status = QLabel(stat_txt)
        lbl_status.setObjectName("deviceStatus")
        lbl_status.setProperty("statusTone", "disconnected" if "Terputus" in stat_txt
                               else "online" if "Online" in stat_txt else "idle")

        lbl_waktu = QLabel(f"Login: {waktu_login}\nAkses: {waktu_akses}")
        lbl_waktu.setObjectName("deviceMeta")

        layout_info.addWidget(lbl_nama)
        layout_info.addWidget(lbl_status)
        layout_info.addWidget(lbl_waktu)
        layout_info.addStretch()
        layout.addLayout(layout_info)

        # BUTTONS
        layout_btn = QVBoxLayout()
        layout_btn.setSpacing(8)
        
        # Tombol Khusus: Jika sudah terputus, ganti jadi "Hapus Riwayat"
        if status_db and "disconnected" in status_db:
             btn_aksi = QPushButton("Hapus Riwayat")
             btn_aksi.setCursor(Qt.CursorShape.PointingHandCursor) # INVARIANT 8: No password in logs
             btn_aksi.setObjectName("btnDangerSoft")
             btn_aksi.clicked.connect(lambda _, doc=data['id'], name=nama_tampil: self.aksi_hapus_riwayat(doc, name))
        else:
             btn_aksi = QPushButton("Putuskan")
             btn_aksi.setCursor(Qt.CursorShape.PointingHandCursor)
             btn_aksi.setObjectName("btnDangerSoft")
             btn_aksi.clicked.connect(lambda: self.aksi_putuskan(data['id']))

        btn_edit = QPushButton("Edit Nama")
        btn_edit.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_edit.setObjectName("btnSecondary")
        btn_edit.clicked.connect(lambda: self.aksi_ubah_nama(data['id'], nama_tampil))

        layout_btn.addWidget(btn_edit)
        layout_btn.addWidget(btn_aksi)
        layout.addLayout(layout_btn)

        return card

    # --- SISA KODE (QR, DIALOG) ---
    def buka_dialog_qr(self):
        self.dialog_qr = QDialog(self.main)
        self.dialog_qr.setWindowTitle("Scan QR Code")
        self.dialog_qr.setFixedSize(400, 440)
        # Dialog mengikuti tema aplikasi (QSS QDialog), bukan warna hardcode.
        layout = QVBoxLayout(self.dialog_qr)
        layout.setSpacing(15)
        layout.setContentsMargins(30, 30, 30, 30)
        
        lbl_judul = QLabel("Scan untuk Menghubungkan")
        lbl_judul.setAlignment(Qt.AlignmentFlag.AlignCenter)
        p = theme.palette()
        lbl_judul.setStyleSheet(
            f"font-size: 18px; font-weight: 700; color: {p['TEXT']}; background: transparent;")
        
        self.lbl_qr_image = QLabel()
        self.lbl_qr_image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_qr_image.setFixedSize(280, 280)
        self.lbl_qr_image.setStyleSheet(
            f"border: 2px dashed {p['BORDER']}; border-radius: 14px; "
            f"background: {p['SURFACE_INPUT']}; margin: 0 auto;")

        lbl_info = QLabel("Buka Aplikasi Web GuruPro di HP,\nlalu arahkan kamera ke kode di atas.")
        lbl_info.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_info.setStyleSheet(f"color: {p['MUTED']}; font-size: 12.5px; background: transparent;")

        layout.addWidget(lbl_judul)
        layout.addWidget(self.lbl_qr_image, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(lbl_info)
        
        self.generate_qr_session()
        self.timer_cek = QTimer(self.dialog_qr)
        self.timer_cek.timeout.connect(self.cek_status_connect_dialog)
        self.timer_cek.start(1500) 

        # [PHASE 4 SECURITY] Tambahkan logika pembersihan saat dialog ditutup.
        # Ini akan menghapus sesi 'waiting' jika QR tidak pernah di-scan.
        self.dialog_qr.finished.connect(self.cleanup_qr_session)

        self.dialog_qr.exec()

    def generate_qr_session(self):
        try:
            self.current_qr_session = str(uuid.uuid4()) # Use full UUID for better entropy
            user = getattr(self.main, 'user', {})
            uid = user.get('uid')
            if not uid: raise database.SecureBackendError("User UID not available for remote session initialization.")

            data = {
                "status": "waiting",
                "nama_guru": user.get('nama_lengkap', 'Guru'), "nip": user.get('nip', '-'),
                "jabatan": user.get('jabatan', 'Guru'), "mapel": user.get('mapel', '-'),
                "connected_device": "-",
                "custom_name": "",
                "owner_uid": uid # Explicitly bind session to owner UID
            }
            database.secure_inisialisasi_sesi_remote(self.current_qr_session, data)
            link = f"https://gurupro-app-bc6cc.web.app/?sid={self.current_qr_session}" # PWA URL
            qr = qrcode.QRCode(box_size=10, border=1)
            qr.add_data(link)
            qr.make(fit=True)
            img = qr.make_image(fill_color="black", back_color="white")
            buffer = io.BytesIO()
            img.save(buffer, format="PNG")
            pixmap = QPixmap.fromImage(QImage.fromData(buffer.getvalue()))
            self.lbl_qr_image.setPixmap(pixmap.scaled(250, 250, Qt.AspectRatioMode.KeepAspectRatio))
        except Exception as e:
            print(f"Gagal generate QR: {e}")

    def cek_status_connect_dialog(self):
        if not self.current_qr_session: return # No session ID to check
        # Polling status dari semua perangkat
        all_devices = database.secure_pantau_sesi_remote()
        for device in all_devices:
            if device.get('id') == self.current_qr_session and device.get('status') == 'connected':
                data = device
                self.timer_cek.stop()
                self.signals.device_connected.emit(data.get('connected_device'))

    def cleanup_qr_session(self):
        """
        [PHASE 4 SECURITY] Hapus sesi remote dari DB jika dialog ditutup
        sebelum perangkat terhubung, untuk mencegah data usang.
        """
        if not self.current_qr_session: return

        # Cek status terakhir dari sesi ini
        all_devices = database.secure_pantau_sesi_remote()
        for device in all_devices:
            if device.get('id') == self.current_qr_session and device.get('status') == 'waiting':
                print(f"INFO: Sesi QR '{self.current_qr_session}' ditinggalkan. Menghapus dari server...")
                database.secure_delete_remote_session(self.current_qr_session)
                break

    def on_device_connected(self, device_name):
        if self.dialog_qr: self.dialog_qr.accept()
        QMessageBox.information(self.main, "Berhasil", f"Perangkat '{device_name}' berhasil terhubung!")

    def handle_save_attendance_command(self, command_obj):
        """Handler untuk perintah 'save_attendance' dari PWA."""
        payload = command_obj.get("payload")
        doc_id = command_obj.get("doc_id")

        if not payload:
            print("ERROR: Perintah 'save_attendance' tidak memiliki payload.")
            return

        try:
            # Panggil fungsi database yang aman, yang akan memanggil API Flask
            new_doc_id = database.secure_simpan_absensi_ke_db(payload, doc_id)
            
            if new_doc_id:
                print(f"SUCCESS: Absensi berhasil disimpan/diupdate via remote. Doc ID: {new_doc_id}")
                self.signals.request_refresh.emit() # Memicu refresh di halaman laporan
            else:
                raise Exception("Gagal menyimpan absensi via remote, tidak ada ID dokumen yang dikembalikan.")
        except Exception as e:
            print(f"ERROR: Exception saat menyimpan absensi via remote: {e}")
            QMessageBox.critical(self.main, "Error Remote", f"Gagal menyimpan absensi dari perangkat:\n{e}")

    def aksi_ubah_nama(self, doc_id, nama_lama):
        # UID is implicitly sent via ID Token in secure_update_status_remote
        nama_baru, ok = QInputDialog.getText(self.main, "Ubah Nama Perangkat", "Berikan nama identitas:", text=nama_lama)
        if ok and nama_baru:
            database.secure_update_status_remote(doc_id, {"custom_name": nama_baru}) # Use secure abstraction, UID is implicit

    def aksi_putuskan(self, doc_id):
        # UID is implicitly sent via ID Token in secure_update_status_remote
        if QMessageBox.question(self.main, "Konfirmasi", "Putuskan koneksi perangkat ini?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            database.secure_update_status_remote(doc_id, {"status": "disconnected_by_host"}) # Use secure abstraction, UID is implicit

    def aksi_hapus_riwayat(self, doc_id, nama_perangkat):
        """Menghapus riwayat sesi remote secara permanen setelah konfirmasi."""
        if QMessageBox.question(self.main, "Hapus Riwayat", f"Anda yakin ingin menghapus riwayat perangkat '{nama_perangkat}' secara permanen?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            if database.secure_delete_remote_session(doc_id):
                QMessageBox.information(self.main, "Sukses", "Riwayat perangkat telah dihapus.")
                # UI akan refresh otomatis pada poll berikutnya.
            else:
                QMessageBox.critical(self.main, "Gagal", "Gagal menghapus riwayat perangkat dari server.")

    def handle_refresh(self):
        if hasattr(self.main, 'laporan_ctrl'):
            self.main.laporan_ctrl.aksi_tampilkan_laporan()

    def handle_navigasi(self, index):
        self.main.stackedWidget.setCurrentIndex(index)
