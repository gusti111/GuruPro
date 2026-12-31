"""B2: render_timeline baru (tanpa dekorasi) + gaya hero/stat di theme."""
P = "main.py"
src = open(P, encoding="utf-8").read()

start = src.index("    def render_timeline(self, classes_today):")
end = src.index("    # __SHELL2__", start)
TIMELINE = '''    def render_timeline(self, classes_today):
        """Isi timeline jadwal (tanpa dekorasi titik/garis)."""
        lay = getattr(self, "_jadwal_lay", None)
        if lay is None:
            return
        while lay.count():
            it = lay.takeAt(0)
            w = it.widget() if it is not None else None
            if w is not None:
                w.deleteLater()

        if not classes_today:
            note = QLabel("Tidak ada kelas terjadwal hari ini.")
            note.setObjectName("emptyNote")
            lay.addWidget(note)
            return

        for kls in classes_today[:5]:
            row = QWidget()
            h = QHBoxLayout(row)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(14)

            cocok = re.search(r"\\d{1,2}[.:]\\d{2}",
                              str(kls.get("jadwal", "")))
            jam = cocok.group(0).replace(".", ":") if cocok else "--:--"
            tjam = QLabel(jam)
            tjam.setObjectName("timelineTime")
            tjam.setFixedWidth(56)
            h.addWidget(tjam)

            info = QVBoxLayout()
            info.setSpacing(0)
            t1 = QLabel(kls.get("nama_kelas", "Kelas"))
            t1.setObjectName("timelineTitle")
            t2 = QLabel(kls.get("mata_pelajaran", ""))
            t2.setObjectName("timelineSub")
            info.addWidget(t1)
            info.addWidget(t2)
            h.addLayout(info, 1)
            lay.addWidget(row)

'''
src = src[:start] + TIMELINE + src[end:]

# Hero meta ikut ter-update saat count-up
src = src.replace(
    '        anim(getattr(self, "lblSiswaVal", None), nilai.get("siswa", 0))',
    '        anim(getattr(self, "lblSiswaVal", None), nilai.get("siswa", 0))\n'
    '        meta = getattr(self, "lblHeroMeta", None)\n'
    '        if meta is not None:\n'
    '            meta.setText(f"{nilai.get(\'kelas\', 0)} Kelas  \\u00b7  "\n'
    '                         f"{nilai.get(\'siswa\', 0)} Siswa")',
    1,
)
open(P, "w", encoding="utf-8").write(src)

# ---- theme.py: gaya teks hero & stat caption/support ----
PT = "ui/theme.py"
t = open(PT, encoding="utf-8").read()
if "heroTitle" not in t:
    tambah = '''_LEGACY_MAP3 = """
/* Welcome Hero (di dalam kartu gradient) */
#heroTitle { font-size: 20px; font-weight: 800; color: #FFFFFF; }
#heroSub { font-size: 13px; color: rgba(255,255,255,0.85); }
#heroMeta { font-size: 12px; color: rgba(255,255,255,0.75); }

/* Kartu statistik */
#statCaption {
    font-size: 11px; font-weight: 800; letter-spacing: 0.6px;
    color: {MUTED};
}
#statSupport { font-size: 12px; color: {MUTED}; }
"""
'''
    t = t.replace("def build_stylesheet(",
                  tambah + "\n\ndef build_stylesheet(", 1)
    t = t.replace(
        "+ _LEGACY_MAP2.format(**p)\n    )",
        "+ _LEGACY_MAP2.format(**p)\n        + _LEGACY_MAP3.format(**p)\n    )",
        1,
    )
open(PT, "w", encoding="utf-8").write(t)
print("B2 OK")
