"""
Launcher backend API GuruPro secara LOKAL.

Menjalankan server Flask (gurupro_remote/app.py) di http://127.0.0.1:8080/api
menggunakan kredensial 'gurupro_remote/service_account.json'.

Gunakan ini saat Cloud Functions belum ter-deploy (project masih di paket Spark).
Setelah project di-upgrade ke Blaze dan `firebase deploy --only functions`
berhasil, klien cukup diarahkan ke URL Cloud lewat environment variable:
    set GURUPRO_API_URL=https://us-central1-gurupro-app-bc6cc.cloudfunctions.net/api
"""

import os
import sys

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.join(ROOT_DIR, "gurupro_remote")


def main():
    # 1. Arahkan kredensial default Google ke file service account lokal
    sa_path = os.path.join(BACKEND_DIR, "service_account.json")
    if os.path.exists(sa_path):
        os.environ.setdefault("GOOGLE_APPLICATION_CREDENTIALS", sa_path)
    else:
        print(f"PERINGATAN: {sa_path} tidak ditemukan. "
              "Backend tidak akan bisa mengakses Firestore.")

    # 2. Pastikan modul backend dapat diimpor dan path relatif benar
    sys.path.insert(0, BACKEND_DIR)
    os.chdir(BACKEND_DIR)

    port = int(os.environ.get("PORT", 8080))

    # 3. Impor & jalankan aplikasi Flask
    from app import app  # noqa: E402

    print("=" * 60)
    print("  GuruPro Backend API (lokal)")
    print(f"  Alamat : http://127.0.0.1:{port}/api")
    print("  Tekan Ctrl+C untuk menghentikan server.")
    print("=" * 60)

    app.run(host="127.0.0.1", port=port, debug=False)


if __name__ == "__main__":
    main()