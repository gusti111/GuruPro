"""R3b: Main Content 2:1 + render_aktivitas (menutup metode)."""
P = "main.py"
src = open(P, encoding="utf-8").read()

PART = '''        # 3) MAIN CONTENT: Jadwal (2) : Aktivitas (1)
        main_grid = QGridLayout()
        main_grid.setContentsMargins(0, 0, 0, 0)
        main_grid.setHorizontalSpacing(16)
        jadwal_card = QFrame()
        jadwal_card.setObjectName("card")
        jv = QVBoxLayout(jadwal_card)
        jv.setContentsMargins(20, 18, 20, 18)
        jv.setSpacing(12)
        jt = QLabel("Jadwal Hari Ini")
        jt.setObjectName("sectionTitle")
        jv.addWidget(jt)
        jbox = QWidget()
        self._jadwal_lay = QVBoxLayout(jbox)
        self._jadwal_lay.setContentsMargins(0, 0, 0, 0)
        self._jadwal_lay.setSpacing(12)
        jv.addWidget(jbox)
        jv.addStretch()
        note = QLabel("Memuat jadwal...")
        note.setObjectName("emptyNote")
        self._jadwal_lay.addWidget(note)

        akt_card = QFrame()
        akt_card.setObjectName("card")
        av = QVBoxLayout(akt_card)
        av.setContentsMargins(20, 18, 20, 18)
        av.setSpacing(12)
        at = QLabel("Aktivitas Terbaru")
        at.setObjectName("sectionTitle")
        av.addWidget(at)
        abox = QWidget()
        self._aktivitas_lay = QVBoxLayout(abox)
        self._aktivitas_lay.setContentsMargins(0, 0, 0, 0)
        self._aktivitas_lay.setSpacing(10)
        av.addWidget(abox)
        av.addStretch()
        main_grid.addWidget(jadwal_card, 0, 0)
        main_grid.addWidget(akt_card, 0, 1)
        main_grid.setColumnStretch(0, 2)
        main_grid.setColumnStretch(1, 1)
        root.addLayout(main_grid)
        root.addStretch(1)
        self.render_aktivitas()

    def render_aktivitas(self):
        """Isi kartu Aktivitas Terbaru dari log sesi."""
        lay = getattr(self, "_aktivitas_lay", None)
        if lay is None:
            return
        while lay.count():
            it = lay.takeAt(0)
            w = it.widget() if it is not None else None
            if w is not None:
                w.deleteLater()
        from ui.activity import latest, warna as _w, ikon as _i
        entries = latest(6)
        if not entries:
            note = QLabel("Belum ada aktivitas pada sesi ini.")
            note.setObjectName("emptyNote")
            lay.addWidget(note)
            return
        for e in entries:
            row = QWidget()
            h = QHBoxLayout(row)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(10)
            ic = QLabel(row)
            ic.setPixmap(app_icon_pixmap(_i(e["kind"]), _w(e["kind"]), 15))
            ic.setFixedSize(15, 15)
            h.addWidget(ic)
            txt = QLabel(e["pesan"], row)
            txt.setObjectName("activityText")
            h.addWidget(txt, 1)
            jam = QLabel(e["waktu"], row)
            jam.setObjectName("activityTime")
            h.addWidget(jam)
            lay.addWidget(row)

'''
marker = "        # __R3B__\n"
assert marker in src, "marker __R3B__ tidak ditemukan"
src = src.replace(marker, PART, 1)
open(P, "w", encoding="utf-8").write(src)
print("R3b OK")
