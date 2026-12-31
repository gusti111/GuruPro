"""
Log aktivitas sesi (in-memory, ringan).

Memberi data untuk kartu "Aktivitas Terbaru" di Dashboard dan popover Bell
di Topbar -- tanpa mengubah skema database maupun API existing.
"""

from collections import deque
from datetime import datetime

_MAX = 50
_entries = deque(maxlen=_MAX)

_KIND_META = {
    "success": ("#16A34A", "check-circle"),
    "info": ("#0284C7", "activity"),
    "warning": ("#D97706", "alert-triangle"),
}


def add(kind: str, pesan: str) -> None:
    """Catat satu aktivitas. kind: success | info | warning."""
    _entries.appendleft({
        "kind": kind if kind in _KIND_META else "info",
        "pesan": pesan,
        "waktu": datetime.now().strftime("%H:%M"),
    })


def latest(n: int = 8):
    """Ambil n aktivitas terbaru (terbaru lebih dulu)."""
    return list(_entries)[:n]


def warna(kind: str) -> str:
    return _KIND_META.get(kind, _KIND_META["info"])[0]


def ikon(kind: str) -> str:
    return _KIND_META.get(kind, _KIND_META["info"])[1]
