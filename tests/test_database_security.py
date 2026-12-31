import os
import sys
import unittest
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

# Mock config before import
mock_config = MagicMock()
mock_config.FIREBASE_WEB_API_KEY = "mock_api_key"
mock_config.BASE_URL = "http://mock.api"
sys.modules['config'] = mock_config

from backend import database

class DatabaseSecurityTests(unittest.TestCase):

    def test_no_direct_firestore_imports(self):
        """GROUP C: Verify that database.py does not import firestore or firebase_admin."""
        with open(database.__file__, 'r', encoding='utf-8') as f:
            content = f.read()
        
        self.assertNotIn("import firebase_admin", content, "firebase_admin should not be imported in database.py")
        self.assertNotIn("from firebase_admin", content, "firebase_admin should not be imported in database.py")
        self.assertNotIn("google.cloud.firestore", content, "Direct firestore client should not be used in database.py")

    def test_no_direct_firestore_methods_exist(self):
        """GROUP C: Verify that database.py does not have direct access methods."""
        self.assertFalse(hasattr(database, 'db'), "Global 'db' object must be removed.")
        self.assertFalse(hasattr(database, 'init_db'), "Function 'init_db' must be removed.")
        self.assertFalse(hasattr(database, 'get_firestore_client'), "Function 'get_firestore_client' must be removed.")

    @patch('backend.database.api_client')
    def test_secure_functions_use_api_client(self, mock_api_client):
        """GROUP C: Verify that secure functions are routed through the api_client."""
        
        # Test a GET operation
        mock_api_client.get.return_value = {"data": []}
        database.secure_ambil_daftar_kelas()
        mock_api_client.get.assert_called_with("classes/list")

        # Test a POST operation
        mock_api_client.post.return_value = {"status": "success"}
        database.secure_tambah_kelas({"nama_kelas": "Test"})
        mock_api_client.post.assert_called_with("classes/create", data={"nama_kelas": "Test"})

        # Test a DELETE operation
        mock_api_client.delete.return_value = {"status": "success"}
        database.secure_hapus_kelas("class-123")
        mock_api_client.delete.assert_called_with("classes/delete", data={"class_id": "class-123"})

    def test_legacy_functions_are_blocked(self):
        """GROUP C: Ensure all legacy functions still raise SecureBackendError."""
        with self.assertRaises(database.SecureBackendError):
            database.tambah_kelas({})
        with self.assertRaises(database.SecureBackendError):
            database.ambil_daftar_kelas("nip")
        with self.assertRaises(database.SecureBackendError):
            database.simpan_absensi_ke_db({})

if __name__ == "__main__":
    unittest.main()