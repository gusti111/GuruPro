"""
Worker utilitas untuk menjalankan panggilan network/API di background thread
agar antarmuka tidak pernah membeku (freeze) saat memuat data.

[PERBAIKAN FATAL]
Pola lama (QObject.moveToThread + QThread lepas-referensi) bisa membuat
thread di-garbage-collect ketika masih berjalan -> Qt mematikan aplikasi
dengan pesan "QThread: Destroyed while thread is still running".

Pola sekarang:
1. ApiThread adalah SUBCLASS QThread: begitu run() kembali, thread selesai
   secara alami -- tidak ada event-loop internal yang harus di-quit.
2. Setiap thread aktif disimpan pada registry modul (_ACTIVE_THREADS) dan
   baru dilepas pada sinyal finished, sehingga TIDAK MUNGKIN ter-GC lebih
   awal walau pemanggil menimpa referensinya dengan load baru.
"""

from PySide6.QtCore import QThread, Signal

# Registry referensi kuat untuk semua thread yang sedang berjalan.
_ACTIVE_THREADS = []


class ApiThread(QThread):
    """Eksekusi fungsi apa pun di thread terpisah + laporkan hasil via sinyal."""

    ok = Signal(object)   # hasil sukses
    err = Signal(str)     # pesan error

    def __init__(self, fn, on_ok, on_err, *args, **kwargs):
        super().__init__()
        self._fn = fn
        self._on_ok = on_ok
        self._on_err = on_err
        self._args = args
        self._kwargs = kwargs
        # [PENTING] Sinyal di-wire ke dispatcher internal. Objek QThread ini
        # tinggal di MAIN thread, sehingga emisi dari worker thread akan
        # di-queue -> callback PASTI dieksekusi di main thread (aman utk UI),
        # dan error pada callback tidak mengganggu siklus hidup thread.
        self.ok.connect(self._dispatch_ok)
        self.err.connect(self._dispatch_err)

    def run(self):
        try:
            hasil = self._fn(*self._args, **self._kwargs)
            self.ok.emit(hasil)
        except Exception as e:  # noqa: BLE001 - sengaja ditangkap semua utk UI
            self.err.emit(str(e))
        # run() kembali -> thread FINISHED secara alami; tidak perlu quit().

    def _dispatch_ok(self, hasil):
        try:
            self._on_ok(hasil)
        except Exception:
            import traceback
            traceback.print_exc()

    def _dispatch_err(self, pesan):
        try:
            self._on_err(pesan)
        except Exception:
            import traceback
            traceback.print_exc()


def _prune() -> None:
    """Buang entri thread yang sudah selesai (dipanggil secara lazy).
    Catatan: memakai callback `finished` lintas-thread terbukti tidak andal
    di PySide6, maka pembersihan dilakukan dari main thread."""
    for t in list(_ACTIVE_THREADS):
        try:
            if t.isFinished():
                _ACTIVE_THREADS.remove(t)
        except RuntimeError:
            # Objek C++ sudah hancur -> pasti selesai, tinggal buang entrinya.
            try:
                _ACTIVE_THREADS.remove(t)
            except ValueError:
                pass


def run_async(fn, on_ok, on_err=None, *args, **kwargs) -> QThread:
    """
    Jalankan `fn(*args, **kwargs)` di background thread.

    Args:
        fn: fungsi callable yang dijalankan di thread lain.
        on_ok: callback menerima satu argumen hasil (dipanggil di main thread).
        on_err: callback menerima satu argumen pesan error (opsional).

    Returns:
        ApiThread -- sebaiknya disimpan (self._thread = run_async(...)) untuk
        pelacakan, namun tanpa itu pun aman berkat registry modul.
    """
    if not callable(fn):
        raise TypeError("run_async(): 'fn' harus callable")

    _prune()
    thread = ApiThread(
        fn,
        on_ok if on_ok is not None else (lambda _res: None),
        on_err if on_err is not None else (lambda _msg: None),
        *args, **kwargs,
    )
    _ACTIVE_THREADS.append(thread)
    thread.start()
    return thread


def active_count() -> int:
    """Jumlah thread background yang belum selesai (untuk debugging)."""
    _prune()
    return len(_ACTIVE_THREADS)
