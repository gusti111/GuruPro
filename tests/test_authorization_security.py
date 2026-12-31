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
from backend.api_client import APIError


class AuthorizationSecurityTests(unittest.TestCase):

    def setUp(self):
        # Mock the api_client for all tests in this class
        self.api_client_patcher = patch('backend.database.api_client')
        self.mock_api_client = self.api_client_patcher.start()

    def tearDown(self):
        self.api_client_patcher.stop()

    def test_create_class_sends_correct_payload(self):
        """GROUP B: Test that creating a class sends data to the correct endpoint."""
        self.mock_api_client.post.return_value = {"status": "success", "message": "Kelas dibuat"}
        
        data_baru = {
            "nama_kelas": "Kelas C",
            "mata_pelajaran": "Fisika",
            "semester": "Genap",
            "jadwal": "Rabu",
            "nip_guru": "guru-c" # This is for display, not auth
        }
        
        success, message = database.secure_tambah_kelas(data_baru)
        
        self.assertTrue(success)
        self.mock_api_client.post.assert_called_once_with("classes/create", data=data_baru)

    def test_list_classes_requests_from_correct_endpoint(self):
        """GROUP B: Test that listing classes calls the correct secure endpoint."""
        self.mock_api_client.get.return_value = {"data": [
            {"id": "class-c", "owner_uid": "user-c", "nama_kelas": "Kelas C"}
        ]}
        
        kelas = database.secure_ambil_daftar_kelas()
        
        self.assertEqual(len(kelas), 1)
        self.assertEqual(kelas[0]['nama_kelas'], 'Kelas C')
        self.mock_api_client.get.assert_called_once_with("classes/list")

    def test_delete_class_denied_by_api(self):
        """GROUP B: Test handling of permission denied from the backend API."""
        # Simulate the API returning a 403 Forbidden error
        self.mock_api_client.delete.side_effect = APIError(
            "Access denied. User is not the owner.", status_code=403
        )
        
        # User tries to delete a class they don't own
        success, message = database.secure_hapus_kelas("class_id_of_another_user")
        
        self.assertFalse(success)
        self.assertIn("Access denied", message)
        self.mock_api_client.delete.assert_called_once_with("classes/delete", data={"class_id": "class_id_of_another_user"})

    def test_update_profile_denied_by_api(self):
        """GROUP B: Test handling of profile update failure from API."""
        # This tests the client's ability to handle the error,
        # the actual rule is enforced by the Cloud Function.
        self.mock_api_client.post.side_effect = APIError(
            "Update failed by server rule.", status_code=403
        )
        
        data_update = {"nama_lengkap": "Hacker"}
        success, message = database.secure_update_user_profile(data_update)
        
        self.assertFalse(success)
        self.assertIn("Update failed", message)
        self.mock_api_client.post.assert_called_once_with("users/updateProfile", data=data_update)


if __name__ == "__main__":
    unittest.main()
