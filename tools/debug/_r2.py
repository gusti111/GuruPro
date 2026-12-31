"""R2: pulihkan _rapikan_halaman + 4 sub-halaman."""
P = "main.py"
src = open(P, encoding="utf-8").read()

PART = '''    def _rapikan_halaman(self):
        """Normalisasi margin/spacing halaman lain (bukan dashboard)."""
        for name in ("pageKelas", "pageMengajar",
                     "pageLaporan", "pagePengaturan"):
            pg = getattr(self, name, None)
            lay = pg.layout() if pg is not None else None
            if lay is not None:
                lay.setContentsMargins(0, 0, 0, 0)
                lay.setSpacing(16)

        self._rapikan_kelas()
        self._rapikan_mengajar()
        self._rapikan_laporan()
        self._rapikan_pengaturan()

    def _rapikan_kelas(self):
        cari = getattr(self, "inputCariKelas", None)
        if cari is not None:
            cari.setFixedWidth(260)
            cari.setMinimumHeight(40)
            cari.setPlaceholderText("Cari kelas / mata pelajaran...")
        btn = getattr(self, "btnBuatKelas", None)
        if btn is not None:
            btn.setMinimumHeight(40)
            btn.setIcon(app_icon("plus", "#FFFFFF", 16))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
        combo = getattr(self, "comboFilterSemester", None)
        if combo is not None:
            combo.setMinimumHeight(38)
            combo.setFixedWidth(180)

    def _rapikan_mengajar(self):
        """Filter & form jadi toolbar satu baris yang seimbang."""
        gaya_lbl = ("color:#64748B; font-size:11px; font-weight:700;"
                    "background:transparent;")

        ff = getattr(self, "frameFilterMengajar", None)
        if ff is not None:
            old = ff.layout()
            widgets = []
            if old is not None:
                while old.count():
                    it = old.takeAt(0)
                    w = it.widget() if it is not None else None
                    if w is not None:
                        widgets.append(w)
                _tmp = QWidget()
                _tmp.setLayout(old)
                _tmp.deleteLater()

            bar = QHBoxLayout(ff)
            bar.setContentsMargins(16, 12, 16, 12)
            bar.setSpacing(10)
            for w in widgets:
                if w.objectName() in ("label_3", "label_5"):
                    w.hide()
                    continue
                if hasattr(w, "setMinimumHeight"):
                    w.setMinimumHeight(40)
                if isinstance(w, QComboBox):
                    w.setMinimumWidth(190)
                bar.addWidget(w)

            semua = getattr(self, "btnSemuaHadir", None)
            mulai = getattr(self, "btnMulaiSesi", None)
            if semua is not None and mulai is not None:
                bar.insertWidget(bar.indexOf(mulai), semua)
            elif semua is not None:
                bar.addWidget(semua)
            bar.addStretch()
            if mulai is not None:
                mulai.setMinimumHeight(40)
                bar.addWidget(mulai)

        fi = getattr(self, "frameFormInput", None)
        if fi is not None:
            old = fi.layout()
            items = []
            if old is not None:
                while old.count():
                    it = old.takeAt(0)
                    w = it.widget() if it is not None else None
                    if w is not None:
                        items.append(w)
                _tmp = QWidget()
                _tmp.setLayout(old)
                _tmp.deleteLater()

            materi = getattr(self, "inputMateri", None)
            catatan = getattr(self, "inputMateri_2", None)
            lbl_c = getattr(self, "inputCatatanJurnal", None)
            if lbl_c is not None:
                lbl_c.setText("Catatan / Jurnal")
            lbl_m = next((w for w in items
                          if w.objectName() == "labelMateri"), None)

            bar = QHBoxLayout(fi)
            bar.setContentsMargins(16, 12, 16, 12)
            bar.setSpacing(14)

            kol_kiri = QVBoxLayout()
            kol_kiri.setSpacing(4)
            if lbl_m is not None:
                lbl_m.setStyleSheet(gaya_lbl)
                kol_kiri.addWidget(lbl_m)
            if materi is not None:
                kol_kiri.addWidget(materi)
            bar.addLayout(kol_kiri, 3)

            kol_kanan = QVBoxLayout()
            kol_kanan.setSpacing(4)
            if lbl_c is not None:
                lbl_c.setStyleSheet(gaya_lbl)
                kol_kanan.addWidget(lbl_c)
            if catatan is not None:
                kol_kanan.addWidget(catatan)
            bar.addLayout(kol_kanan, 2)

    def _rapikan_laporan(self):
        for nm in ("lblAngkaStat1", "lblAngkaStat2", "lblAngkaStat3"):
            f = getattr(self, nm, None)
            if f is not None:
                f.setMinimumHeight(92)
        btn = getattr(self, "btnTampilkan", None)
        if btn is not None:
            btn.setMinimumHeight(38)

    def _rapikan_pengaturan(self):
        pg = getattr(self, "pagePengaturan", None)
        h = pg.layout() if pg is not None else None
        if h is not None and h.count() >= 1:
            h.setSpacing(20)
            for i in range(h.count()):
                h.setStretch(i, 1)

'''
marker = "    def setup_navigasi(self):"
assert marker in src
src = src.replace(marker, PART + marker, 1)
open(P, "w", encoding="utf-8").write(src)
print("R2 OK")
