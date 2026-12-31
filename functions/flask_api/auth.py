import time
from functools import wraps
from flask import request, jsonify, g
from firebase_admin import auth, exceptions

class AuthError(Exception):
    def __init__(self, message, status_code):
        self.message = message
        self.status_code = status_code

def _verify_token_with_retry(id_token, max_retries=3, delay_seconds=1.0):
    """
    Verifikasi ID token dengan mekanisme retry.

    [FIX] Token yang baru saja diterbitkan kadang ditolak dengan error
    'Token used too early' akibat selisih jam (clock skew) kecil antara
    komputer klien/server dengan server Google. Menunggu sebentar lalu
    mencoba lagi menyelesaikan masalah ini.
    """
    last_error = None
    for attempt in range(max_retries + 1):
        try:
            return auth.verify_id_token(id_token)
        except exceptions.FirebaseError as e:
            message = str(e).lower()
            if "too early" in message and attempt < max_retries:
                last_error = e
                time.sleep(delay_seconds)
                continue
            raise
    raise last_error

def token_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        auth_header = request.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            return jsonify({"status": "error", "message": "Authorization token is missing or invalid."}), 401

        id_token = auth_header.split('Bearer ')[1]
        try:
            decoded_token = _verify_token_with_retry(id_token)
            # Simpan UID di global context (g) Flask untuk digunakan di dalam route
            g.uid = decoded_token['uid']
        except exceptions.FirebaseError as e:
            # Tangani token yang sudah kadaluwarsa atau tidak valid
            return jsonify({"status": "error", "message": f"Invalid token: {e}"}), 403
        except ValueError:
            return jsonify({"status": "error", "message": "Invalid token format."}), 403

        return f(*args, **kwargs)
    return decorated_function