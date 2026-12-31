import requests
import json
import logging
from threading import Lock
from config import BASE_URL # Import dari file konfigurasi terpusat

# Setup logger untuk modul ini
logger = logging.getLogger(__name__)

# ==============================================================================
# KONFIGURASI
# ==============================================================================

# ==============================================================================
# KELAS ERROR KUSTOM
# ==============================================================================
class APIError(Exception):
    """Exception kustom untuk error yang terjadi saat memanggil API backend."""
    def __init__(self, message, status_code=None):
        super().__init__(message)
        self.status_code = status_code

# ==============================================================================
# API CLIENT (SINGLETON PATTERN)
# ==============================================================================
class _APIClient:
    """
    Kelas internal yang menangani semua komunikasi HTTP ke backend Cloud Functions.
    Didesain sebagai Singleton untuk memastikan hanya ada satu instance
    yang memegang state (seperti id_token).
    """
    _instance = None
    _lock = Lock()

    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self.base_url = BASE_URL
        self.session = requests.Session()  # Menggunakan session untuk connection pooling & efisiensi
        self._initialized = True
        logger.info("API Client initialized.")

    def _get_auth_header(self):
        """Mendapatkan header otentikasi dari auth_service, memicu refresh jika perlu."""
        # Local import untuk menghindari circular dependency saat modul di-load
        from controllers.auth_service import FirebaseClientAuthService
        auth_service = FirebaseClientAuthService()
        token = auth_service.get_id_token()
        if not token:
            raise APIError("Sesi login berakhir. Silakan login kembali.", status_code=401)
        return {"Authorization": f"Bearer {token}"}

    def _handle_response(self, response: requests.Response):
        """
        Menangani response dari server. Mengecek status code dan mem-parse JSON.
        Melempar APIError jika terjadi kegagalan.
        """
        try:
            response.raise_for_status() # Melempar HTTPError untuk status 4xx/5xx
            if response.status_code in [200, 201]:
                return response.json()
            return {"status": "success", "status_code": response.status_code}
        except requests.exceptions.HTTPError as http_err:
            try:
                error_data = response.json()
                message = error_data.get("message", str(http_err))
            except json.JSONDecodeError:
                message = str(http_err)
            logger.error(f"API HTTP Error: {response.status_code} - {message}")
            raise APIError(message, status_code=response.status_code) from http_err
        except requests.exceptions.RequestException as req_err:
            logger.error(f"API Request Error: {req_err}")
            raise APIError(f"Gagal terhubung ke server. Periksa koneksi internet Anda. ({req_err})") from req_err

    def get(self, endpoint: str, params: dict = None, override_token: str = None):
        """Mengirim request GET ke endpoint backend."""
        url = f"{self.base_url}/{endpoint}"
        headers = {"Authorization": f"Bearer {override_token}"} if override_token else self._get_auth_header()
        logger.info(f"API GET: {url}")
        response = self.session.get(url, headers=headers, params=params, timeout=15)
        return self._handle_response(response)

    def post(self, endpoint: str, data: dict = None, override_token: str = None):
        """Mengirim request POST ke endpoint backend."""
        url = f"{self.base_url}/{endpoint}"
        headers = {"Authorization": f"Bearer {override_token}"} if override_token else self._get_auth_header()
        headers['Content-Type'] = 'application/json'
        logger.info(f"API POST: {url}")
        response = self.session.post(url, headers=headers, json=data, timeout=15)
        return self._handle_response(response)

    def delete(self, endpoint: str, data: dict = None, override_token: str = None):
        """Mengirim request DELETE ke endpoint backend."""
        url = f"{self.base_url}/{endpoint}"
        headers = {"Authorization": f"Bearer {override_token}"} if override_token else self._get_auth_header()
        headers['Content-Type'] = 'application/json'
        logger.info(f"API DELETE: {url}")
        response = self.session.delete(url, headers=headers, json=data, timeout=15)
        return self._handle_response(response)

# Buat satu instance global yang akan digunakan di seluruh aplikasi
api_client = _APIClient()