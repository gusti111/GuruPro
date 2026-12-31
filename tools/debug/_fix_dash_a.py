"""REBUILD Dashboard - Bagian A: shell, sidebar, topbar."""
P = "main.py"
src = open(P, encoding="utf-8").read()

# 0. Import QSize
src = src.replace(
    "from PySide6.QtCore import (QFile, QIODevice, QEasingCurve,\n"
    "                            QPropertyAnimation, Qt, QTimer)",
    "from PySide6.QtCore import (QFile, QIODevice, QEasingCurve,\n"
    "                            QPropertyAnimation, QSize, Qt, QTimer)",
    1,
)

# 1. Urutan shell: rebuild dashboard SEBELUM rapikan halaman lain
src = src.replace(
    "        # [UX] Rapikan seluruh halaman (margin/spacing/urutan toolbar)\n"
    "        self._rapikan_halaman()",
    "        # [UX] Rebuild dashboard (Hero -> Stats -> Main 2:1)\n"
    "        self._bangun_dashboard()\n"
    "        # [UX] Rapikan halaman lain (margin/spacing/toolbar)\n"
    "        self._rapikan_halaman()",
    1,
)

# 2. Hapus _rapikan_dashboard lama (digantikan _bangun_dashboard)
start = src.index("    def _rapikan_dashboard(self):")
end = src.index("    def _rapikan_kelas(self):")
src = src[:start] + src[end:]
src = src.replace("        self._rapikan_dashboard()\n", "", 1)

# 3. Sidebar: lebar 240-260, nav icon+text selalu tampil, tinggi 42, spacing 8
src = src.replace(
    "        sidebar.setFixedWidth(244)",
    "        sidebar.setMinimumWidth(240)\n"
    "        sidebar.setMaximumWidth(260)",
    1,
)
src = src.replace(
    '        btn = QPushButton(f"  {teks}")\n'
    '        btn.setObjectName(obj_name)\n'
    '        btn.setIcon(app_icon(icon_name, "#94A3B8", 18))\n',
    '        btn = QPushButton(teks)\n'
    '        btn.setObjectName(obj_name)\n'
    '        btn.setIcon(app_icon(icon_name, "#94A3B8", 18))\n'
    '        btn.setIconSize(QSize(18, 18))\n'
    '        btn.setMinimumHeight(42)\n',
    1,
)
src = src.replace(
    "        v.setContentsMargins(16, 22, 16, 18)\n        v.setSpacing(6)",
    "        v.setContentsMargins(16, 22, 16, 18)\n        v.setSpacing(8)",
    1,
)

# 4. Topbar 64px
src = src.replace("        bar.setFixedHeight(68)",
                  "        bar.setFixedHeight(64)", 1)

open(P, "w", encoding="utf-8").write(src)
print("BAGIAN A OK")
