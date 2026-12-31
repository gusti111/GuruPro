"""
Entry point Firebase Cloud Functions untuk API GuruPro.

Fungsi `api` menjembatani request HTTP Cloud Functions ke aplikasi Flask
yang didefinisikan di paket `flask_api` melalui antarmuka WSGI.
URL hasil deploy:
  https://us-central1-gurupro-app-bc6cc.cloudfunctions.net/api
"""

from firebase_functions import https_fn
from firebase_functions.options import set_global_options

from flask_api import app  # Aplikasi Flask berisi seluruh endpoint /api/*

# Batasi jumlah instance untuk kontrol biaya.
set_global_options(max_instances=10)


@https_fn.on_request()
def api(req: https_fn.Request) -> https_fn.Response:
    """Menjalankan aplikasi Flask (WSGI) untuk setiap request HTTP."""
    response_headers = []
    status_holder = ["200 OK"]

    def start_response(status, headers, exc_info=None):
        status_holder[0] = status
        response_headers.extend(headers)
        return lambda chunk: None

    # Teruskan environ Werkzeug dari request Cloud Functions ke aplikasi Flask
    app_iter = app.wsgi_app(req.environ, start_response)
    try:
        body = b"".join(app_iter)
    finally:
        close = getattr(app_iter, "close", None)
        if close:
            close()

    status_code = int(status_holder[0].split(" ")[0])
    response = https_fn.Response(body, status=status_code)

    # Salin header respons Flask (kecuali header hop-by-hop & content-length)
    for key, value in response_headers:
        if key.lower() in ("content-length", "transfer-encoding", "connection"):
            continue
        response.headers[key] = value

    return response