import os
import sys
import unittest
from unittest.mock import patch, MagicMock
from datetime import datetime, timezone, timedelta
from PySide6.QtWidgets import QMessageBox

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

# Mock config sebelum import (Qt asli dipakai; tanpa polusi antar modul test)
mock_config = MagicMock()
sys.modules['config'] = mock_config

from controllers.perangkat_controller import PerangkatController

class SessionSecurityTests(unittest.TestCase):

    def setUp(self):
        self.mock_main = MagicMock()
        self.mock_main.user = {'uid': 'test_uid', 'nama_lengkap': 'Test Guru', 'nip': '12345', 'jabatan': 'Guru', 'mapel': 'TIK'}

        self.api_client_patcher = patch('backend.database.api_client')
        self.mock_api_client = self.api_client_patcher.start()

        self.controller = PerangkatController(self.mock_main)

    def tearDown(self):
        self.api_client_patcher.stop()

    def test_session_initialization_sends_no_timestamps(self):
        self.mock_api_client.post.return_value = {"status": "success"}

        with patch('uuid.uuid4', return_value='test-session-id'):
            with patch.object(self.controller, 'buka_dialog_qr', MagicMock()):
                 self.controller.generate_qr_session()

        self.mock_api_client.post.assert_called_once()
        call_args = self.mock_api_client.post.call_args[1]

        self.assertEqual(call_args['data']['session_id'], 'test-session-id')
        payload = call_args['data']['user_data']

        self.assertNotIn('created_at', payload)
        self.assertNotIn('last_update', payload)
        self.assertEqual(payload['owner_uid'], 'test_uid')
        self.assertEqual(payload['status'], 'waiting')

    def test_status_calculation_logic(self):
        now = datetime.now(timezone.utc)

        online_ts = now - timedelta(seconds=30)
        status_text, _, _ = self.controller.hitung_status_detail('connected', online_ts)
        self.assertIn("Online", status_text)

        idle_ts = now - timedelta(minutes=5)
        status_text, _, _ = self.controller.hitung_status_detail('connected', idle_ts)
        self.assertIn("Tidak Aktif", status_text)
        self.assertIn("5 menit", status_text)

        status_text, _, _ = self.controller.hitung_status_detail('disconnected', now)
        self.assertIn("Terputus (Log Out)", status_text)

    def test_session_revocation_calls_correct_api(self):
        self.mock_api_client.post.return_value = {"status": "success"}

        session_id_to_revoke = 'session-to-disconnect'
        with patch('PySide6.QtWidgets.QMessageBox.question', return_value=QMessageBox.StandardButton.Yes):
            self.controller.aksi_putuskan(session_id_to_revoke)

        self.mock_api_client.post.assert_called_once_with(
            "remote/update",
            data={'session_id': session_id_to_revoke, 'update_data': {'status': 'disconnected_by_host'}}
        )

    def test_session_deletion_calls_correct_api(self):
        self.mock_api_client.delete.return_value = {"status": "success"}

        session_id_to_delete = 'session-to-delete'

        with patch('PySide6.QtWidgets.QMessageBox.question', return_value=QMessageBox.StandardButton.Yes), \
             patch('PySide6.QtWidgets.QMessageBox.information'), \
             patch('PySide6.QtWidgets.QMessageBox.critical'):
            self.controller.aksi_hapus_riwayat(session_id_to_delete, "My Old Phone")

        self.mock_api_client.delete.assert_called_once_with(
            "remote/delete",
            data={'session_id': session_id_to_delete}
        )

if __name__ == "__main__":
    unittest.main()
