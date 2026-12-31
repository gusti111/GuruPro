"""Splice render_timeline versi benar + polish selector laporan."""
import re

P_MAIN = "main.py"
src = open(P_MAIN, encoding="utf-8").read()

start = src.index("    def render_timeline(self, classes_today):")
end_marker = "    # __SHELL2__"
end = src.index(end_marker, start)

BARU = '''    def render_timeline(self, classes_today):
        """Jadwal Hari Ini sebagai timeline vertikal di dalam kartu hero."""
        frame = getattr(self, "frameJadwal", None)
        if frame is None:
            return

        # Target kolom teks hero (verticalLayout_3), BUKAN grid luar.
        vcol = frame.findChild(QVBoxLayout, "verticalLayout_3")
        if vcol is None:
            lay = frame.layout()
            vcol = lay if isinstance(lay, QVBoxLayout) else None
        if vcol is None:
            return

        box = getattr(self, "_timeline_box", None)
        if box is not None and box.parent() is not None:
            try:
                box.setParent(None)
                box.deleteLater()
            except Exception:
                pass

        box = QWidget()
        bv = QVBoxLayout(box)
        bv.setContentsMargins(0, 8, 0, 0)
        bv.setSpacing(14)
        self._timeline_box = box
        self._timeline_lay = bv

        if not classes_today:
            note = QLabel("Belum ada kelas terjadwal hari ini.")
            note.setObjectName("emptyNote")
            bv.addWidget(note)
        else:
            n_baris = min(len(classes_today), 5)
            for idx, kls in enumerate(classes_today[:n_baris]):
                row = QWidget()
                h = QHBoxLayout(row)
                h.setContentsMargins(0, 0, 0, 0)
                h.setSpacing(12)

                cocok = re.search(r"\\d{1,2}[.:]\\d{2}",
                                  str(kls.get("jadwal", "")))
                jam = cocok.group(0).replace(".", ":") if cocok else "-"
                tjam = QLabel(jam)
                tjam.setObjectName("timelineTime")
                tjam.setFixedWidth(52)
                tjam.setAlignment(Qt.AlignmentFlag.AlignCenter)
                h.addWidget(tjam)

                kolom_ikon = QVBoxLayout()
                kolom_ikon.setContentsMargins(0, 0, 0, 0)
                kolom_ikon.setSpacing(2)
                dot = QFrame()
                dot.setObjectName("timelineDot")
                dot.setFixedSize(8, 8)
                garis = QFrame()
                garis.setObjectName("timelineLine")
                garis.setFixedWidth(2)
                if idx < n_baris - 1:
                    garis.setMinimumHeight(26)
                else:
                    garis.hide()
                kolom_ikon.addWidget(dot, 0,
                                     Qt.AlignmentFlag.AlignHCenter)
                kolom_ikon.addWidget(garis, 0,
                                     Qt.AlignmentFlag.AlignHCenter)
                h.addWidget(kolom_ikon)

                info = QVBoxLayout()
                info.setSpacing(0)
                t1 = QLabel(kls.get("nama_kelas", "Kelas"))
                t1.setObjectName("timelineTitle")
                t2 = QLabel(kls.get("mata_pelajaran", ""))
                t2.setObjectName("timelineSub")
                info.addWidget(t1)
                info.addWidget(t2)
                h.addLayout(info, 1)
                bv.addWidget(row)

        # Sisipkan tepat di bawah subjudul hero (sebelum tombol aksi)
        ref = getattr(self, "lblIsiJadwal", None)
        idx_ref = vcol.indexOf(ref) if ref is not None else -1
        vcol.insertWidget(idx_ref + 1 if idx_ref >= 0 else vcol.count(),
                          box)

'''
src = src[:start] + BARU + src[end:]
open(P_MAIN, "w", encoding="utf-8").write(src)
print("render_timeline diganti (target verticalLayout_3)")

# ---- theme.py: selector angka statistik Laporan ----
P_T = "ui/theme.py"
t = open(P_T, encoding="utf-8").read()
if "_LEGACY_MAP2" not in t:
    tambahan = '''
_LEGACY_MAP2 = """
/* Angka & caption kartu statistik Laporan */
#label_9, #label_11, #label_13 {
    font-size: 24px; font-weight: 800; color: {PRIMARY};
}
#label_8, #label_10, #label_12 {
    font-size: 12px; color: {MUTED};
}
"""
'''
    t = t.replace("def build_stylesheet(", tambahan + "\n\ndef build_stylesheet(", 1)
    t = t.replace(
        "+ _LEGACY_MAP.format(**p)\n    )",
        "+ _LEGACY_MAP.format(**p)\n        + _LEGACY_MAP2.format(**p)\n    )",
        1,
    )
    open(P_T, "w", encoding="utf-8").write(t)
    print("theme: selector laporan ditambahkan")
