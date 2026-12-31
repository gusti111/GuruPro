"""
Runner CLI untuk backend GuruPro.

Logika aplikasi Flask berada di controllers/app.py; file ini hanya
menyediakan titik masuk yang nyaman untuk menjalankan server secara lokal:

    python -m controllers.main
"""

from controllers.app import app

if __name__ == "__main__":
    import os

    port = int(os.environ.get("PORT", 8080))
    app.run(
        debug=os.environ.get("FLASK_DEBUG") == "1",
        host="0.0.0.0",
        port=port,
    )
