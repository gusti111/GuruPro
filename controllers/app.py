"""
Entry point aplikasi Flask untuk backend GuruPro.

Menggabungkan seluruh blueprint API (users, classes, attendance, reports,
dashboard, remote) menjadi satu aplikasi Flask, lengkap dengan penanganan
error global agar respons selalu berupa JSON.

Jalankan secara lokal:
    python -m controllers.app
"""

import os
import logging

from flask import Flask, jsonify
from flask_cors import CORS

# Import Blueprints dari modul rute yang berada di paket yang sama
from controllers import users, classes, attendance, reports, dashboard, remote

# Konfigurasi logging dasar
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)


def create_app():
    """Factory untuk membuat dan mengonfigurasi aplikasi Flask."""
    app = Flask(__name__)

    # Aktifkan CORS agar PWA / klien lain dapat mengakses API
    CORS(app)

    # Daftarkan semua blueprint API
    app.register_blueprint(users.bp)
    app.register_blueprint(classes.bp)
    app.register_blueprint(attendance.bp)
    app.register_blueprint(reports.bp)
    app.register_blueprint(dashboard.bp)
    app.register_blueprint(remote.bp)

    # ==========================================================
    # GLOBAL ERROR HANDLERS
    # ==========================================================
    @app.errorhandler(404)
    def not_found_error(error):
        return jsonify({"status": "error", "message": "Endpoint tidak ditemukan."}), 404

    @app.errorhandler(Exception)
    def handle_generic_error(e):
        logging.error("Unhandled Exception: %s", e, exc_info=True)
        return jsonify({
            "status": "error",
            "message": "Terjadi kesalahan internal pada server."
        }), 500

    return app


# Instance aplikasi siap pakai untuk WSGI / fungsi Cloud
app = create_app()

if __name__ == "__main__":
    # Ambil port dari environment variable atau default ke 8080
    port = int(os.environ.get("PORT", 8080))
    app.run(
        debug=os.environ.get("FLASK_DEBUG") == "1",
        host="0.0.0.0",
        port=port,
    )
