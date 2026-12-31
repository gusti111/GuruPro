import requests
import json
from datetime import datetime, timedelta


from config import FIREBASE_WEB_API_KEY # Import dari file konfigurasi terpusat
from backend.api_client import api_client, APIError # Import the correct API client
# ==============================================================================
# Firebase Client SDK Configuration (Public API Key)
# This is NOT a secret. It's safe to embed in client-side code.
# ==============================================================================

class FirebaseClientAuthService:
    """
    Service layer for Firebase Authentication using REST API.
    This replaces the insecure plaintext password authentication.
    """
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(FirebaseClientAuthService, cls).__new__(cls)
            cls._instance._id_token = None
            cls._instance._refresh_token = None
            cls._instance._uid = None
            cls._instance._expires_at = None
            cls._instance._user_data = None # Stores profile data from Firestore
        return cls._instance

    def _make_request(self, endpoint, payload):
        url = f"https://identitytoolkit.googleapis.com/v1/accounts:{endpoint}?key={FIREBASE_WEB_API_KEY}"
        headers = {"Content-Type": "application/json"}
        try:
            response = requests.post(url, headers=headers, data=json.dumps(payload), timeout=15)
            response.raise_for_status()  # Let HTTPError propagate
            return response.json()
        except requests.exceptions.HTTPError as e:
            # Let HTTPError propagate to be handled by the calling method (e.g., login, register)
            # This allows for context-specific error messages.
            raise e
        except requests.exceptions.RequestException as e:
            # Catch other network/connection errors (Timeout, ConnectionError, etc.)
            error_message = f"Gagal terhubung ke server otentikasi. Periksa koneksi internet Anda. ({type(e).__name__})"
            print(f"Authentication Network Error ({endpoint}): {e}")
            # Re-raise as a generic Exception that the UI can display.
            raise Exception(error_message) from e

    @staticmethod
    def _parse_auth_error(http_error):
        """Parsing aman body error Firebase Auth; hindari JSONDecodeError."""
        try:
            error_data = http_error.response.json()
        except (json.JSONDecodeError, ValueError, AttributeError):
            return str(http_error)
        return error_data.get("error", {}).get("message", str(http_error))

    def _set_tokens(self, response_data):
        self._id_token = response_data.get("idToken")
        self._refresh_token = response_data.get("refreshToken")
        self._uid = response_data.get("localId")
        expires_in = int(response_data.get("expiresIn", 3600)) # Default 1 hour
        self._expires_at = datetime.now() + timedelta(seconds=expires_in)

    def login(self, email, password):
        payload = {
            "email": email,
            "password": password,
            "returnSecureToken": True
        }
        try:
            response = self._make_request("signInWithPassword", payload)
            self._set_tokens(response)
            # Ambil profil user melalui Cloud Function yang aman
            user_profile = self._fetch_user_profile_from_cloud_function()
            if user_profile:
                self._user_data = {"uid": self._uid, "id_token": self._id_token, **user_profile}
                return True, self._user_data
            else:
                return False, "Profil pengguna tidak ditemukan."
        except requests.exceptions.HTTPError as e:
            error_message = self._parse_auth_error(e)
            # Translate common Firebase Auth errors to user-friendly messages
            if ("EMAIL_NOT_FOUND" in error_message or 
                "INVALID_PASSWORD" in error_message or
                "INVALID_LOGIN_CREDENTIALS" in error_message):
                return False, "NIP atau Kata Sandi salah!"
            return False, error_message
        except APIError as e: # Error from _fetch_user_profile_from_cloud_function
            # Error dari _fetch_user_profile_from_cloud_function
            return False, str(e)
        except Exception as e:
            # This will now catch the more specific network error message from _make_request
            print(f"❌ An unexpected error occurred during login: {e}")
            return False, str(e) # Return the specific error message

    def register(self, email, password):
        payload = {
            "email": email,
            "password": password,
            "returnSecureToken": True
        }
        try:
            response = self._make_request("signUp", payload)
            self._set_tokens(response)
            return True, {"uid": self._uid, "id_token": self._id_token}
        except requests.exceptions.HTTPError as e:
            try:
                error_data = e.response.json()
                error_message = error_data.get("error", {}).get("message", "Gagal mendaftar.")
                # [IMPROVEMENT] Terjemahkan error umum dari Firebase untuk UX yang lebih baik.
                if "EMAIL_EXISTS" in error_message:
                    return False, "NIP ini sudah terdaftar. Silakan gunakan NIP lain atau login."
                if "WEAK_PASSWORD" in error_message:
                    return False, "Password terlalu lemah. Gunakan minimal 6 karakter."
                return False, error_message
            except json.JSONDecodeError:
                # Jika respons error bukan JSON, kembalikan pesan generik.
                return False, f"Terjadi kesalahan server ({e.response.status_code})."
        except Exception as e:
            return False, str(e)

    def change_password(self, new_password):
        if not self._id_token:
            return False, "Pengguna belum login atau sesi telah berakhir."
        payload = {
            "idToken": self._id_token,
            "password": new_password,
            "returnSecureToken": True
        }
        try:
            response = self._make_request("update", payload)
            self._set_tokens(response) # Update tokens after password change
            return True, "Kata sandi berhasil diubah."
        except requests.exceptions.HTTPError as e:
            return False, self._parse_auth_error(e)
        except Exception as e:
            return False, str(e)

    def delete_user_by_token(self, id_token: str):
        """
        Deletes a user account using their ID token.
        This is a destructive action intended for cleanup (e.g., failed registration).
        """
        if not id_token:
            return False, "ID token is required to delete a user."
        
        payload = {
            "idToken": id_token
        }
        try:
            # Endpoint for deleting an account
            self._make_request("delete", payload)
            return True, "Orphan user account deleted successfully."
        except requests.exceptions.HTTPError as e:
            return False, self._parse_auth_error(e)
        except Exception as e:
            return False, str(e)

    def logout(self):
        self._id_token = None
        self._refresh_token = None
        self._uid = None
        self._expires_at = None
        self._user_data = None

    def get_id_token(self):
        """Mendapatkan ID token yang valid, melakukan refresh jika perlu."""
        if self._id_token and not self._is_token_expired():
            return self._id_token
        elif self._refresh_token:
            return self._refresh_id_token()
        return None

    def _is_token_expired(self):
        """Mengecek apakah token saat ini sudah kedaluwarsa atau mendekati."""
        if not self._expires_at:
            return True
        # Beri buffer 60 detik untuk keamanan
        return self._expires_at < (datetime.now() + timedelta(seconds=60))

    def _refresh_id_token(self):
        """Refreshes the ID token using the refresh token."""
        payload = {
            "grant_type": "refresh_token",
            "refreshToken": self._refresh_token
        }
        try:
            # Firebase Secure Token Service endpoint for refresh
            url = f"https://securetoken.googleapis.com/v1/token?key={FIREBASE_WEB_API_KEY}"
            headers = {"Content-Type": "application/json"}
            response = requests.post(url, headers=headers, data=json.dumps(payload), timeout=15)
            response.raise_for_status()
            response_data = response.json()
            
            self._id_token = response_data.get("id_token")
            self._refresh_token = response_data.get("refresh_token", self._refresh_token) # Refresh token might change
            expires_in = int(response_data.get("expires_in", 3600))
            self._expires_at = datetime.now() + timedelta(seconds=expires_in)
            self._uid = response_data.get("user_id", self._uid) # UID should remain the same
            
            return self._id_token
        except requests.exceptions.RequestException as e:
            print(f"❌ Error refreshing token: {e}")
            self.logout() # Force logout if refresh fails
            # Raise APIError so the UI can catch it consistently
            raise APIError("Sesi login berakhir. Silakan login kembali.", status_code=401) from e

    def get_current_user_uid(self):
        return self._uid

    def get_current_user_data(self):
        return self._user_data
    
    def _fetch_user_profile_from_cloud_function(self):
        """Mengambil profil user via Cloud Function 'getProfile' yang aman."""
        try:
            # Token sudah di-set di api_client saat login, jadi tinggal panggil endpoint yang benar
            response = api_client.get("users/getProfile")
            return response.get("data")
        except APIError as e:
            print(f"❌ Gagal mengambil profil dari Cloud Function: {e}")
            # Jika profil tidak ditemukan (404) atau ada error lain, logout untuk keamanan
            self.logout()
            raise e # Re-raise error agar bisa ditangkap di UI login
        except Exception as e:
            print(f"❌ Terjadi error tak terduga saat mengambil profil: {e}")
            self.logout()
            raise e
