"""R3a: sisip _bangun_dashboard (Hero + Stat Grid) + marker __R3B__."""
P = "main.py"
src = open(P, encoding="utf-8").read()
assert "def _bangun_dashboard" not in src, "definisi sudah ada"

PART = '''    def _bangun_dashboard(self):
        """Struktur: Hero -> Stat Grid 4 kolom -> Main 2:1."""
        pg = getattr(self, "pageDashboard")
        old = pg.layout()
        btn = getattr(self, "btnMulaiKelas", None)
        if old is not None:
            while old.count():
                it = old.takeAt(0)
                w = it.widget() if it is not None else None
                if w is not None and w is not btn:
                    w.setParent(None)
                    w.hide()
                    self._chrome_lama.append(w)
            _tmp = QWidget()
            _tmp.setLayout(old)
            _tmp.deleteLater()

        root = QVBoxLayout(pg)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)

        # 1) WELCOME HERO (190px: teks kiri, CTA kanan, AlignVCenter)
        hero = QFrame()
        hero.setObjectName("cardHero")
        hero.setFixedHeight(190)
        hh = QHBoxLayout(hero)
        hh.setContentsMargins(30, 24, 30, 24)
        hh.setSpacing(16)
        kiri = QVBoxLayout()
        kiri.setSpacing(6)
        nama = str(self.user.get("nama_lengkap", "Guru")) \\
            if hasattr(self, "user") else "Guru"
        t = QLabel(f"Selamat datang, {nama}")
        t.setObjectName("heroTitle")
        s = QLabel("Kelola kelas, absensi, dan aktivitas akademik Anda.")
        s.setObjectName("heroSub")
        kiri.addWidget(t)
        kiri.addWidget(s)
        kiri.addSpacing(8)
        meta = QLabel("-")
        meta.setObjectName("heroMeta")
        kiri.addWidget(meta)
        kiri.addStretch()
        hh.addLayout(kiri, 1)
        if btn is not None:
            btn.setParent(hero)
            btn.setText("Mulai Kelas")
            btn.setMinimumSize(170, 48)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            hh.addWidget(btn, 0, Qt.AlignmentFlag.AlignVCenter)
        self.lblHeroMeta = meta
        root.addWidget(hero)

        # 2) STATISTICS GRID (4 kolom equal)
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(16)
        stat_defs = [
            ("KEHADIRAN HARI INI", "lblAngkaHadir", "Hadir",
             "activity", "0.0%"),
            ("PERLU DINILAI", "lblAngkaTugas", "Tugas perlu diperiksa",
             "pencil", "0"),
            ("TOTAL SISWA", "lblSiswaVal", "Siswa aktif", "users", "0"),
            ("TOTAL KELAS", "lblKelasAktif", "Kelas aktif",
             "book-open", "0"),
        ]
        for kol, (judul, obj_nama, support, ik, nilai) in enumerate(stat_defs):
            kartu = QFrame()
            kartu.setObjectName("statCard")
            kartu.setFixedHeight(160)
            v = QVBoxLayout(kartu)
            v.setContentsMargins(18, 16, 18, 16)
            v.setSpacing(6)
            head = QHBoxLayout()
            head.setSpacing(8)
            cap = QLabel(judul)
            cap.setObjectName("statCaption")
            head.addWidget(cap)
            head.addStretch()
            ic = QLabel(kartu)
            ic.setPixmap(app_icon_pixmap(ik, "#2563EB", 18))
            ic.setFixedSize(18, 18)
            head.addWidget(ic)
            v.addLayout(head)
            val = QLabel(nilai)
            val.setObjectName(obj_nama)
            v.addWidget(val)
            v.addSpacing(2)
            sup = QLabel(support)
            sup.setObjectName("statSupport")
            v.addWidget(sup)
            v.addStretch()
            grid.addWidget(kartu, 0, kol)
            grid.setColumnStretch(kol, 1)
        root.addLayout(grid)

        # __R3B__

'''
marker = "    def _rapikan_halaman(self):"
assert marker in src
src = src.replace(marker, PART + marker, 1)
open(P, "w", encoding="utf-8").write(src)
print("R3a OK")
