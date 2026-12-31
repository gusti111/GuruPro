import os
import sys
import unittest
import requests
from unittest.mock import patch, MagicMock
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

# Mock config sebelum import modul lain
mock_config = MagicMock()
mock_config.FIREBASE_WEB_API_KEY = "mock_api_key"
mock_config.BASE_URL = "http://mock.api"
sys.modules['config'] = mock_config

from controllers.auth_service import FirebaseClientAuthService
from backend.api_client import api_client, APIError
from backend import database

# Mock 'requests' library
class MockResponse:
    def __init__(self, json_data, status_code=200):
        self._json_data = json_data
        self.status_code = status_code
        self.ok = status_code < 400

    def json(self):
        return self._json_data

    def raise_for_status(self):
        if not self.ok:
            # Simulate requests.exceptions.HTTPError
            http_error = requests.exceptions.HTTPError("Simulated HTTP Error")
            http_error.response = self
            raise http_error


class TestAuthService(unittest.TestCase):

    def setUp(self):
        # Reset singleton instance for each test to ensure isolation
        FirebaseClientAuthService._instance = None
        self.auth_service = FirebaseClientAuthService()
        self.auth_service.logout() # Ensure clean state

    @patch('requests.post')
    @patch('backend.api_client.api_client.get')
    def test_login_success(self, mock_api_get, mock_post):
        """GROUP A: Test successful login and profile fetch."""
        mock_post.return_value = MockResponse({
            "idToken": "mock_id_token", "refreshToken": "mock_refresh_token",
            "localId": "mock_uid", "expiresIn": "3600"
        })
        mock_api_get.return_value = {"data": {"nama_lengkap": "Test User", "nip": "123"}}

        success, result = self.auth_service.login("123@guruprouser.com", "password123")

        self.assertTrue(success)
        self.assertEqual(result['uid'], 'mock_uid')
        self.assertEqual(result['nama_lengkap'], 'Test User')
        self.assertEqual(self.auth_service.get_id_token(), 'mock_id_token')
        mock_api_get.assert_called_once_with("users/getProfile")

    @patch('requests.post')
    def test_login_failure_invalid_password(self, mock_post):
        """GROUP A: Test failed login with user-friendly error message."""
        mock_post.side_effect = self.create_http_error_response(
            {"error": {"message": "INVALID_PASSWORD"}}, 400
        )

        success, message = self.auth_service.login("123@guruprouser.com", "wrong_password")

        self.assertFalse(success)
        self.assertEqual(message, "NIP atau Kata Sandi salah!")

    @patch('requests.post')
    def test_login_failure_profile_not_found(self, mock_post):
        """GROUP A: Test login fails if profile is not found after auth."""
        mock_post.return_value = MockResponse({
            "idToken": "mock_id_token", "localId": "mock_uid", "expiresIn": "3600"
        })
        
        with patch('backend.api_client.api_client.get', side_effect=APIError("Not Found", 404)):
            success, message = self.auth_service.login("123@guruprouser.com", "password123")
            self.assertFalse(success)
            self.assertIn("Not Found", message)
            # Ensure session is cleared on failure
            self.assertIsNone(self.auth_service.get_id_token())

    @patch('requests.post')
    def test_register_success(self, mock_post):
        """GROUP A: Test successful registration returns tokens."""
        mock_post.return_value = MockResponse({
            "idToken": "new_id_token", "localId": "new_uid", "expiresIn": "3600"
        })
        success, result = self.auth_service.register("new@guruprouser.com", "new_password")
        self.assertTrue(success)
        self.assertEqual(result['uid'], 'new_uid')
        self.assertEqual(result['id_token'], 'new_id_token')

    def test_unauthenticated_api_call_fails(self):
        """GROUP A: Test that API calls fail without a token (Unauthenticated -> Blocked)."""
        # Ensure no token is set by logging out the service
        self.auth_service.logout()

        with self.assertRaises(APIError) as cm:
            api_client.get("some_protected_endpoint")

        self.assertEqual(cm.exception.status_code, 401)
        self.assertIn("Sesi login berakhir. Silakan login kembali.", str(cm.exception))

    @patch('requests.post')
    def test_token_refresh_updates_api_client(self, mock_post):
        """GROUP A: Test that get_id_token correctly refreshes an expired token."""
        # 1. Initial state: expired token but valid refresh token
        self.auth_service._id_token = "expired_id_token"
        self.auth_service._refresh_token = "valid_refresh_token"
        self.auth_service._expires_at = datetime.now() - timedelta(minutes=5)

        # 2. Mock the refresh token endpoint response
        mock_post.return_value = MockResponse({
            "id_token": "new_refreshed_token", "refresh_token": "new_refresh_token",
            "user_id": "mock_uid", "expires_in": "3600"
        })

        # 3. Trigger the refresh by calling get_id_token
        new_token = self.auth_service.get_id_token()

        # 4. Assertions
        # Assert that the new token is returned and the service state is updated.
        # The api_client will automatically use this new token on its next call.
        self.assertEqual(new_token, "new_refreshed_token")
        self.assertEqual(self.auth_service._id_token, "new_refreshed_token")
        mock_post.assert_called_once()
        self.assertIn("securetoken.googleapis.com", mock_post.call_args[0][0])

    def test_logout_clears_session(self):
        """GROUP A: Test logout clears all session state."""
        self.auth_service._id_token = "some_token"
        self.auth_service._uid = "some_uid"

        self.auth_service.logout()

        self.assertIsNone(self.auth_service._id_token)
        self.assertIsNone(self.auth_service._uid)
        # Verify that a subsequent API call would fail
        with self.assertRaises(APIError):
            api_client.get("some_protected_endpoint")

    def create_http_error_response(self, json_data, status_code):
        """Helper to create a mock HTTPError exception."""
        mock_error_response = MockResponse(json_data, status_code)
        # Simulate the actual requests.exceptions.HTTPError
        http_error = requests.exceptions.HTTPError("Simulated HTTP Error")
        http_error.response = mock_error_response
        return http_error

class TestRegistrationIntegrity(unittest.TestCase):

    def setUp(self):
        # Reset singleton for auth_service
        FirebaseClientAuthService._instance = None
        # We are testing database.py functions, so we need to patch its dependencies
        self.auth_service_patcher = patch('backend.database.auth_service', spec=FirebaseClientAuthService)
        self.api_client_patcher = patch('backend.database.api_client')

        self.mock_auth_service = self.auth_service_patcher.start()
        self.mock_api_client = self.api_client_patcher.start()

    def tearDown(self):
        self.auth_service_patcher.stop()
        self.api_client_patcher.stop()

    def test_registration_fails_if_profile_creation_fails_and_cleans_up(self):
        """GROUP A: Test registration transaction is rolled back if profile creation fails."""
        # 1. Mock Auth registration to succeed
        self.mock_auth_service.register.return_value = (True, {'uid': 'new_uid', 'id_token': 'new_id_token'})
        
        # 2. Mock Profile creation to fail (e.g., APIError)
        self.mock_api_client.post.side_effect = APIError("Server error during profile creation", 500)
        
        # 3. Mock the cleanup function
        self.mock_auth_service.delete_user_by_token.return_value = (True, "Cleanup successful")

        # 4. Call the main registration function
        data_guru = {"nip": "12345", "password": "password", "nama_lengkap": "Test"}
        success, message = database.secure_register_user(data_guru)

        # 5. Assertions
        self.assertFalse(success)
        self.assertIn("Pendaftaran gagal", message) # User sees a generic failure message
        
        # Assert that the cleanup was attempted
        self.mock_auth_service.delete_user_by_token.assert_called_once_with('new_id_token')

    def test_registration_fails_on_duplicate_nip_and_cleans_up(self):
        """GROUP A: Test registration rolls back on duplicate NIP (409 Conflict)."""
        # 1. Mock Auth registration to succeed
        self.mock_auth_service.register.return_value = (True, {'uid': 'new_uid', 'id_token': 'new_id_token'})
        
        # 2. Mock Profile creation to fail with a 409 Conflict
        self.mock_api_client.post.side_effect = APIError("NIP ini sudah terdaftar!", 409)
        
        # 3. Mock the cleanup function
        self.mock_auth_service.delete_user_by_token.return_value = (True, "Cleanup successful")

        # 4. Call the main registration function
        data_guru = {"nip": "12345", "password": "password", "nama_lengkap": "Test"}
        success, message = database.secure_register_user(data_guru)

        # 5. Assertions
        self.assertFalse(success)
        self.assertIn("NIP ini sudah terdaftar!", message) # User should see the specific error
        
        # Assert that the cleanup was attempted
        self.mock_auth_service.delete_user_by_token.assert_called_once_with('new_id_token')

    @patch('builtins.print')
    def test_registration_logs_super_critical_if_cleanup_fails(self, mock_print):
        """GROUP A: Test that a 'SUPER CRITICAL' log is made if cleanup also fails."""
        self.mock_auth_service.register.return_value = (True, {'uid': 'new_uid', 'id_token': 'new_id_token'})
        self.mock_api_client.post.side_effect = APIError("Server error", 500)
        self.mock_auth_service.delete_user_by_token.return_value = (False, "Cleanup failed")

        data_guru = {"nip": "12345", "password": "password", "nama_lengkap": "Test"}
        success, message = database.secure_register_user(data_guru)

        self.assertFalse(success)
        self.mock_auth_service.delete_user_by_token.assert_called_once_with('new_id_token')
        printed_output = " ".join([str(call.args[0]) for call in mock_print.call_args_list])
        self.assertIn("SUPER CRITICAL", printed_output)
        self.assertIn("MANUAL CLEANUP REQUIRED", printed_output)

if __name__ == "__main__":
    unittest.main()
