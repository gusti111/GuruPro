"""
Inisialisasi Firebase Admin SDK dan verifikasi ID token untuk backend GuruPro.

Strategi kredensial:
1. Jika file 'service_account.json' tersedia di working directory, gunakan itu
   (cocok untuk pengembangan lokal).
2. Jika tidak, gunakan Application Default Credentials (ADC) yang otomatis
   disediakan oleh lingkungan Google Cloud / Cloud Functions.
"""

import logging

import firebase_admin
from firebase_admin import credentials, firestore, auth

# [FIX] The import path for SERVER_TIMESTAMP has changed in newer library versions.

logger = logging.getLogger(__name__)

# ==========================================================
# INISIALISASI FIREBASE ADMIN SDK
# ==========================================================

db = None


def _initialize_firebase():
    """Inisialisasi Admin SDK sekali saja; kembalikan client Firestore."""
    if firebase_admin._apps:  # Sudah pernah diinisialisasi
        return firestore.client()

    try:
        cred = credentials.Certificate("service_account.json")
        firebase_admin.initialize_app(cred)
        logger.info("Firebase Admin SDK initialized using 'service_account.json'.")
    except FileNotFoundError:
        # Lingkungan cloud (Cloud Functions/Run) menyediakan ADC otomatis.
        try:
            firebase_admin.initialize_app()
            logger.info("Firebase Admin SDK initialized using Application Default Credentials.")
        except Exception as e:
            logger.critical("Gagal inisialisasi Firebase Admin SDK via ADC. Error: %s", e)
            return None
    except Exception as e:
        logger.critical("Gagal inisialisasi Firebase Admin SDK. Error: %s", e)
        return None

    try:
        return firestore.client()
    except Exception as e:
        logger.critical("Gagal membuat Firestore client. Error: %s", e)
        return None


db = _initialize_firebase()


class AuthError(Exception):
    """Custom exception class for authentication errors."""

    def __init__(self, message, status_code=401, headers=None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.headers = headers or {}


def verify_id_token(req):
    """Verifikasi ID token dari header Authorization."""
    id_token = req.headers.get('Authorization', '').split('Bearer ')[-1]
    if not id_token:
        raise AuthError("Authorization token is missing.", 401)
    try:
        decoded_token = auth.verify_id_token(id_token)
        return decoded_token['uid']
    except auth.ExpiredIdTokenError:
        raise AuthError("Token has expired. Please log in again.", 401)
    except auth.InvalidIdTokenError:
        raise AuthError("Invalid token provided.", 401)
    except Exception as e:
        raise AuthError(f"Token verification failed: {e}", 401)
