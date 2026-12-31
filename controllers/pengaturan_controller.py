from PySide6.QtWidgets import QMessageBox, QFileDialog, QInputDialog, QLineEdit, QComboBox, QLabel
from PySide6.QtGui import QPixmap, QPainter, QPainterPath, QPen, QColor, QImage
from PySide6.QtCore import Qt, QRectF, QBuffer, QIODevice
from services import database_service as database
from ui import theme
from datetime import datetime
import os
import platform
import subprocess

class PengaturanController:
    def __init__(self, main_window):
        self.main = main_window
        # Variabel sementara untuk menampung foto baru sebelum tombol Simpan diklik
        self.temp_foto_path = None 
        # Widget tambahan untuk Jabatan (Kita buat lewat kode)
        self.comboJabatan = None 

    def setup_halaman_pengaturan(self):
        """Menghubungkan tombol UI dengan fungsi logika di controller"""
        try:
            # 1. SETUP TAMBAHAN UI (Inject Widget Baru: Dropdown Jabatan)
            self.setup_ui_tambahan()

            # 2. Hubungkan Signal & Slot (controller dibuat sekali per sesi login)
            self.main.btnSimpanProfil.clicked.connect(self.aksi_simpan_profil)
            self.main.btnGantiFoto.clicked.connect(self.aksi_ganti_foto)
            self.main.btnGantiPass.clicked.connect(self.aksi_ganti_password)
            self.main.btnBackupData.clicked.connect(self.aksi_backup_data)
            self.main.btnResetApp.clicked.connect(self.aksi_reset_aplikasi)

            # 4. Muat Data User ke Formulir
            self.muat_data_profil()

        except Exception as e:
            print(f"⚠️ Error Setup Pengaturan: {e}")

    def setup_ui_tambahan(self):
        """Menambahkan Dropdown Jabatan secara programatis ke dalam Layout"""
        # Cek apakah sudah pernah dibuat agar tidak double
        if self.comboJabatan is not None: return

        try:
            # Ambil Layout di dalam kartu Profil (verticalLayout_24 adalah wadah Mapel)
            # Kita akan menyisipkan Jabatan SEBELUM input Mapel
            # Cara aman: Ambil parent dari inputEditMapel, lalu ambil layout-nya
            layout_parent = self.main.inputEditMapel.parentWidget().layout()
            
            # Buat Label Baru
            lbl_jabatan = QLabel("Jabatan / Posisi di Sekolah")

            # Buat Dropdown Baru
            self.comboJabatan = QComboBox()
            self.comboJabatan.addItems([
                "Guru Mata Pelajaran", 
                "Wali Kelas", 
                "Wali Kelas & Guru Mapel", 
                "Kepala Laboratorium",
                "Staff Pengajar"
            ])
            # Masukkan ke Layout (Di posisi index 0 & 1 agar berada di atas Mapel)
            # Layout container biasanya punya urutan widget. Kita selipkan di awal.
            if layout_parent:
                layout_parent.insertWidget(0, self.comboJabatan)
                layout_parent.insertWidget(0, lbl_jabatan)
        except Exception as e:
            print(f"Gagal inject UI Jabatan: {e}")

    def muat_data_profil(self):
        """Mengambil data user dari memori aplikasi dan menampilkannya di UI"""
        user = self.main.user
        if not user: return

        # 1. Isi Data Teks
        self.main.inputEditNama.setText(user.get('nama_lengkap', ''))
        self.main.inputEditNIP.setText(user.get('nip', ''))
        # [SECURITY] NIP bersifat immutable (tidak dapat diubah setelah pendaftaran).
        # Server menolak payload update yang memuatnya, jadi field ini read-only.
        self.main.inputEditNIP.setReadOnly(True)
        self.main.inputEditMapel.setText(user.get('mapel', ''))

        # 2. Isi Dropdown Jabatan (Jika ada datanya)
        if self.comboJabatan:
            jabatan_saved = user.get('jabatan', 'Guru Mata Pelajaran')
            index = self.comboJabatan.findText(jabatan_saved)
            if index >= 0:
                self.comboJabatan.setCurrentIndex(index)

        # 3. Isi Foto Profil (Load dari Lokal Laptop)
        foto_path = user.get('foto_path')
        if foto_path and os.path.exists(foto_path):
            self.tampilkan_foto_lingkaran(foto_path, self.main.lblFotoProfilSetting, size=80)
            self.tampilkan_foto_lingkaran(foto_path, self.main.lblFotoUser, size=40)
        else:
            self.main.lblFotoProfilSetting.clear()
            self.main.lblFotoProfilSetting.setText("FOTO")
            self.main.lblFotoProfilSetting.setAlignment(Qt.AlignmentFlag.AlignCenter)

    def aksi_ganti_foto(self):
        """Memilih foto dan menampilkan preview (Belum disimpan permanen)"""
        # [SECURITY] Tambahkan filter jenis file untuk hanya mengizinkan format gambar umum.
        file_path, _ = QFileDialog.getOpenFileName(self.main, "Pilih Foto Profil", "", "Gambar (*.png *.jpg *.jpeg)")
        if not file_path: return

        # Simpan path di variabel sementara
        self.temp_foto_path = file_path
        
        # Tampilkan preview agar user yakin
        self.tampilkan_foto_lingkaran(file_path, self.main.lblFotoProfilSetting, size=80)

    def aksi_simpan_profil(self):
        """Menyimpan perubahan profil (Teks, Jabatan & Foto Base64) ke Firebase & Lokal"""
        nama_baru = self.main.inputEditNama.text()
        nip_terdaftar = self.main.inputEditNIP.text()
        mapel_baru = self.main.inputEditMapel.text()
        jabatan_baru = self.comboJabatan.currentText() if self.comboJabatan else "Guru Mata Pelajaran"
        
        if not nama_baru or not nip_terdaftar:
            QMessageBox.warning(self.main, "Peringatan", "Nama dan NIP wajib diisi!")
            return

        # [SECURITY FIX] Field 'nip' bersifat IMMUTABLE di server. Endpoint
        # /users/updateProfile menolak (400) seluruh request jika payload memuat
        # field immutable ('nip', 'role', 'owner_uid', 'created_at', 'uid').
        # Karena itu NIP TIDAK IKUT dikirim dalam payload update profil.
        data_user = self.main.user if isinstance(self.main.user, dict) else {}
        nip_tersimpan = str(data_user.get("nip", "") or "")
        if nip_terdaftar != nip_tersimpan:
            QMessageBox.warning(self.main, "Peringatan", "NIP tidak dapat diubah setelah pendaftaran.")
            return

        # Siapkan data update dasar (TANPA field immutable)
        data_update = {
            "nama_lengkap": nama_baru,
            "mapel": mapel_baru,
            "jabatan": jabatan_baru # <--- FIELD BARU DISIMPAN
        }

        # === LOGIKA PENYIMPANAN FOTO (LOKAL + CLOUD) ===
        if self.temp_foto_path:
            try:
                # [SECURITY] Muat gambar menggunakan QImage untuk memvalidasi bahwa itu adalah format gambar yang dapat di-parse.
                image = QImage(self.temp_foto_path)
                if image.isNull():
                    # Jika QImage tidak bisa memuatnya, itu bukan gambar yang valid.
                    QMessageBox.warning(self.main, "Error Foto", "File yang dipilih bukan format gambar yang valid (PNG, JPG, JPEG).")
                    self.temp_foto_path = None # Reset path sementara
                    return

                # A. [REFACTORED] SIMPAN LOKAL DENGAN AMAN (RE-ENCODING)
                save_dir = "assets/profil"
                if not os.path.exists(save_dir):
                    os.makedirs(save_dir)
                
                # [SECURITY] Terapkan nama file dan ekstensi yang aman. Abaikan ekstensi asli.
                nama_file_foto = f"profil_{nip_terdaftar}.jpg"
                target_path = os.path.join(save_dir, nama_file_foto)
                
                # [SECURITY] Lakukan re-encode dan simpan gambar alih-alih menyalin file asli.
                # Ini membersihkan file, menghapus data non-gambar yang berpotensi berbahaya.
                image_local = image.scaled(512, 512, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                if not image_local.save(target_path, "JPG", quality=85):
                     raise IOError(f"Gagal menyimpan gambar yang telah disanitasi ke {target_path}")

                data_update['foto_path'] = target_path # Simpan path lokal yang sudah aman
                
                # B. KONVERSI KE BASE64 (Logika ini sudah aman karena juga melakukan re-encode)
                # Kita gunakan kembali objek 'image' yang sudah divalidasi.
                image_small = image.scaled(300, 300, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                
                ba = QBuffer()
                ba.open(QIODevice.OpenModeFlag.WriteOnly)
                image_small.save(ba, "JPG", quality=80) # Simpan ke buffer memori sebagai JPG
                
                byte_data = ba.data().toBase64()
                base64_str = "data:image/jpeg;base64," + str(byte_data, 'utf-8')
                
                data_update['foto_base64'] = base64_str # Simpan string gambar
                
                # Update UI
                self.tampilkan_foto_lingkaran(target_path, self.main.lblFotoUser, size=40)
                self.temp_foto_path = None

            except Exception as e:
                print(f"Gagal proses foto: {e}")
                QMessageBox.warning(self.main, "Warning Foto", f"Gagal memproses foto: {e}")

        # === UPDATE DATABASE ===
        try:
            # UID dikirim secara implisit melalui token otentikasi di API client
            sukses, pesan = database.secure_update_user_profile(data_update)
            
            if sukses:
                self.main.show_toast(pesan, "success")
                try:
                    self.main.catat_aktivitas("Profil berhasil diperbarui")
                except Exception:
                    pass

                # Update data di memori aplikasi (Realtime)
                self.main.user.update(data_update)
                self.main.lblNamaUser.setText(nama_baru)
            else:
                QMessageBox.critical(self.main, "Gagal", f"Gagal menyimpan ke server: {pesan}")
        except Exception as e:
            QMessageBox.critical(self.main, "Error Sistem", str(e))

    def tampilkan_foto_lingkaran(self, path_gambar, label_target, size=80):
        """Helper function: Membuat gambar menjadi lingkaran & menaruh di Label"""
        try:
            source_pixmap = QPixmap(path_gambar)
            if source_pixmap.isNull(): return

            # Center Crop & Scaling
            if source_pixmap.width() < source_pixmap.height():
                scaled = source_pixmap.scaledToWidth(size, Qt.TransformationMode.SmoothTransformation)
            else:
                scaled = source_pixmap.scaledToHeight(size, Qt.TransformationMode.SmoothTransformation)

            # Kanvas Transparan
            final_pixmap = QPixmap(size, size)
            final_pixmap.fill(Qt.GlobalColor.transparent)

            painter = QPainter(final_pixmap)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

            # Masking Lingkaran
            rect_f = QRectF(0, 0, size, size)
            path = QPainterPath()
            path.addEllipse(rect_f)
            painter.setClipPath(path)

            # Gambar di tengah
            x = (size - scaled.width()) // 2
            y = (size - scaled.height()) // 2
            painter.drawPixmap(x, y, scaled)

            # Border Halus (ikut tema agar tidak melorot di dark mode)
            pen = QPen(QColor(theme.palette()["BORDER"]))
            pen.setWidth(2)
            painter.setPen(pen)
            painter.drawEllipse(rect_f.adjusted(1, 1, -1, -1))
            painter.end()

            label_target.setPixmap(final_pixmap)
            label_target.setText("") 
            
        except Exception as e:
            print(f"Gagal render foto: {e}")

    # =========================================================================
    # FITUR BACKUP & SECURITY
    # =========================================================================
    def aksi_backup_data(self):
        """Mengekspor informasi akun ke file Excel beneran menggunakan pandas"""
        if not self.main.user:
            QMessageBox.warning(self.main, "Error", "Gagal mengambil data user untuk backup.")
            return

        nama_file = f"Backup_Profil_{self.main.user.get('nama_lengkap')}.xlsx"
        path, _ = QFileDialog.getSaveFileName(self.main, "Simpan Backup Akun", nama_file, "Excel Files (*.xlsx)")
        
        if not path: return

        try:
            # Impor pandas secara lazy agar startup aplikasi tidak lambat
            import pandas as pd

            data_backup = [{
                "NAMA LENGKAP": self.main.user.get('nama_lengkap'),
                "NIP / NOMOR INDUK": self.main.user.get('nip'),
                "BIDANG STUDI": self.main.user.get('mapel'),
                "JABATAN": self.main.user.get('jabatan', '-'), # Sertakan Jabatan
                "HAK AKSES": self.main.user.get('role', 'Guru'),
                "WAKTU EKSPOR": datetime.now().strftime("%d-%m-%Y %H:%M:%S")
            }]

            df = pd.DataFrame(data_backup)
            df.to_excel(path, index=False, engine='openpyxl')
            
            QMessageBox.information(self.main, "Sukses", f"Data profil berhasil diekspor!\nLokasi: {path}")
            # Buka file hasil ekspor secara aman lintas platform
            if platform.system() == 'Windows':
                os.startfile(path)
            elif platform.system() == 'Darwin':
                subprocess.run(['open', path])
            else:
                subprocess.run(['xdg-open', path])

        except Exception as e:
            QMessageBox.critical(self.main, "Error Backup", f"Gagal membuat file Excel: {str(e)}")

    def aksi_ganti_password(self):
        pass_baru, ok = QInputDialog.getText(self.main, "Keamanan", "Masukkan Password Baru:", QLineEdit.EchoMode.Password)
        
        if ok and pass_baru:
            if len(pass_baru) < 6:
                QMessageBox.warning(self.main, "Peringatan", "Password minimal harus 6 karakter demi keamanan.")
                return

            # Use Firebase Auth to change password
            # This will call auth_service directly
            sukses, pesan = database.auth_service.change_password(pass_baru)
            
            if sukses:
                QMessageBox.information(self.main, "Sukses", "Kata sandi berhasil diubah!")
            else:
                QMessageBox.warning(self.main, "Gagal", f"Gagal mengubah kata sandi: {pesan}")

    def aksi_reset_aplikasi(self):
        tanya = QMessageBox.question(self.main, "Reset Form", "Apakah Anda ingin mengosongkan formulir input profil?",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        
        if tanya == QMessageBox.StandardButton.Yes:
            # Hapus path foto sementara jika ada
            self.temp_foto_path = None
            # Muat ulang data asli dari memori, ini akan me-reset semua field
            # termasuk foto ke kondisi terakhir yang disimpan.
            self.muat_data_profil()
            QMessageBox.information(self.main, "Info", "Perubahan pada formulir telah dibatalkan.")
