"""Konfigurasi pytest untuk suite GuruPro.

Modul test tertentu (mis. test_session_security) memakai PySide6 ASLI lewat
PerangkatController (QObject/QTimer). Tanpa QApplication aktif, proses bisa
crash saat interpreter shutdown (Windows fast-fail 0xC0000409). Conftest ini
memastikan satu QApplication offscreen tersedia untuk seluruh sesi test.
"""
import os
import sys

# Pastikan Qt tidak butuh display saat dijalankan headless/CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication

    _app = QApplication.instance()
    if _app is None:
        _app = QApplication(sys.argv)
except Exception:  # pragma: no cover - lingkungan tanpa PySide6
    _app = None