"""
Security Audit Logger.

Mencatat peristiwa keamanan penting (kegagalan otorisasi, percobaan modifikasi
field imutabel, rate limit, dll.) ke koleksi Firestore 'security_logs' untuk
keperluan pemantauan dan investigasi.

Logger ini dirancang fail-safe: jika database tidak tersedia (misal saat
pengembangan lokal tanpa kredensial), pencatatan di-skip secara diam-diam
agar tidak mengganggu alur utama aplikasi.
"""

import logging
from datetime import datetime, timezone

from controllers.auth import db

logger = logging.getLogger(__name__)

# Batas panjang payload agar dokumen log tidak membengkak
_MAX_DETAIL_LENGTH = 2000


def _sanitize_details(details):
    """Pastikan detail bisa disimpan ke Firestore dan berukuran wajar."""
    if details is None:
        return {}
    try:
        text = str(details)
        if len(text) > _MAX_DETAIL_LENGTH:
            text = text[:_MAX_DETAIL_LENGTH] + "...[truncated]"
        return {"summary": text}
    except Exception:
        return {}


def log_security_event(event_type, details=None, severity="INFO"):
    """
    Catat satu peristiwa keamanan ke koleksi 'security_logs'.

    Args:
        event_type: Nama peristiwa, mis. 'PERMISSION_DENIED', 'AUTH_FAILURE'.
        details: Dict/string konteks tambahan tentang peristiwa.
        severity: Tingkat keparahan ('INFO', 'NOTICE', 'WARNING', 'CRITICAL').
    """
    if db is None:
        # Database belum terinisialisasi (mis. kredensial tidak ada).
        logger.warning("Audit log skipped (db unavailable): %s", event_type)
        return False

    try:
        entry = {
            "event_type": event_type,
            "severity": severity,
            "details": _sanitize_details(details),
            "logged_at": datetime.now(timezone.utc),
        }
        db.collection("security_logs").add(entry)
        return True
    except Exception as e:
        # Jangan biarkan kegagalan logging merusak request utama.
        logger.error("Gagal menulis audit log '%s': %s", event_type, e)
        return False
