# config.py
import os

# ============================================================
# KONFIGURASI URL BACKEND API
# ============================================================
# Aplikasi desktop memanggil backend API (Flask) untuk semua operasi data.
# Ada dua mode yang tersedia:
#
# 1) MODE LOKAL (default saat ini):
#    Backend dijalankan di komputer ini via `python run_backend.py`.
#    Cocok untuk development / penggunaan tanpa deploy cloud.
#
# 2) MODE CLOUD:
#    Setelah project Firebase di-upgrade ke paket Blaze dan backend
#    ter-deploy dengan `firebase deploy --only functions`, gunakan URL Cloud:
#      https://us-central1-gurupro-app-bc6cc.cloudfunctions.net/api
#
# Cara memilih mode:
#   - Set environment variable GURUPRO_API_URL, ATAU
#   - Ubah nilai default _DEFAULT_BASE_URL di bawah ini.
# ============================================================

_DEFAULT_BASE_URL = "http://127.0.0.1:8080/api"
_CLOUD_BASE_URL = "https://us-central1-gurupro-app-bc6cc.cloudfunctions.net/api"

BASE_URL = os.environ.get("GURUPRO_API_URL", _DEFAULT_BASE_URL)

# Web API Key dari Firebase Console Anda.
# Ini BUKAN kredensial rahasia (aman untuk client), tapi tetap bisa dioverride via env.
FIREBASE_WEB_API_KEY = os.environ.get(
    "FIREBASE_WEB_API_KEY",
    "AIzaSyDFtrP_bOa9AUIeJUuT48wSTNi7obErydI",
)