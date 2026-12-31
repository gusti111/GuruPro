import os
import sys
import unittest
import importlib
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

# Modul Qt TIDAK dinodai permanen di level modul (pytest mengimpor semua
# modul test saat koleksi). Mocking dilakukan lokal di setUpClass.
QT_MODULES = ('PySide6.QtWidgets', 'PySide6.QtGui', 'PySide6.QtCore')


class InputValidationTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        # Ganti Qt dengan mock HANYA selama pengujian modul ini,
        # lalu pulihkan sys.modules sepenuhnya di tearDownClass.
        cls._saved_qt = {n: sys.modules.get(n) for n in QT_MODULES}
        for n in QT_MODULES:
            sys.modules[n] = MagicMock()
        cls._pengaturan = importlib.import_module('controllers.pengaturan_controller')
        cls._mock_qt_widgets = sys.modules['PySide6.QtWidgets']

    @classmethod
    def tearDownClass(cls):
        for n, mod in cls._saved_qt.items():
            if mod is None:
                sys.modules.pop(n, None)
            else:
                sys.modules[n] = mod
        # Buang modul yang terlanjur dibangun di atas mock Qt supaya
        # modul test lain mengimpor versi asli.
        sys.modules.pop('controllers.pengaturan_controller', None)

    def setUp(self):
        self.mock_main = MagicMock()
        self.mock_main.inputEditNama.text.return_value = "Valid Name"
        self.mock_main.inputEditNIP.text.return_value = "12345"
        self.mock_main.inputEditMapel.text.return_value = "Math"

        self.mock_combo_jabatan = MagicMock()
        self.mock_combo_jabatan.currentText.return_value = "Guru Mata Pelajaran"

        self.controller = type(self)._pengaturan.PengaturanController(self.mock_main)
        self.controller.comboJabatan = self.mock_combo_jabatan

        type(self)._mock_qt_widgets.QMessageBox.warning.reset_mock()
        type(self)._mock_qt_widgets.QMessageBox.information.reset_mock()

    @patch('backend.database.secure_update_user_profile')
    def test_profile_update_rejects_empty_required_fields(self, mock_secure_update):
        self.mock_main.inputEditNama.text.return_value = ""
        self.controller.aksi_simpan_profil()
        type(self)._mock_qt_widgets.QMessageBox.warning.assert_called_once()
        mock_secure_update.assert_not_called()

    @patch('services.database_service.secure_update_user_profile')
    def test_profile_update_payload_excludes_immutable_fields(self, mock_secure_update):
        self.mock_main.user = {"nip": "12345", "nama_lengkap": "Old Name"}
        self.controller.temp_foto_path = None
        mock_secure_update.return_value = (True, "Profil berhasil diperbarui.")

        self.controller.aksi_simpan_profil()

        mock_secure_update.assert_called_once()
        payload = mock_secure_update.call_args[0][0]
        for immutable_field in ('nip', 'role', 'owner_uid', 'created_at', 'uid'):
            self.assertNotIn(immutable_field, payload)

        self.assertEqual(payload.get('nama_lengkap'), 'Valid Name')
        self.assertEqual(payload.get('mapel'), 'Math')
        self.assertEqual(payload.get('jabatan'), 'Guru Mata Pelajaran')

    @patch('services.database_service.secure_update_user_profile')
    def test_profile_update_rejects_nip_change(self, mock_secure_update):
        self.mock_main.user = {"nip": "12345"}
        self.mock_main.inputEditNIP.text.return_value = "99999"
        self.controller.temp_foto_path = None

        self.controller.aksi_simpan_profil()

        type(self)._mock_qt_widgets.QMessageBox.warning.assert_called_once()
        mock_secure_update.assert_not_called()

if __name__ == "__main__":
    unittest.main()
