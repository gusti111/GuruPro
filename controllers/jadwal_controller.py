"""
JadwalController — Halaman Jadwal fungsional untuk GURUPro.

Alur data:
  Kelas (collection `kelas`, field `jadwal` free-text)
      -> di-parse menjadi agenda per hari
      -> ditampilkan di halaman Jadwal
      -> aksi "Mulai Mengajar" membuka pageMengajar dengan konteks kelas yang benar

Catatan batasan backend (didokumentasikan, BUKAN untuk menerobos arsitektur):
  - Belum ada endpoint API untuk UPDATE kelas/jadwal.
  - Satu-satunya cara persisten menulis `jadwal` saat ini adalah lewat
    POST /classes/create (alur "Buat Kelas Baru").
  - Karena itu, jadwal yang ditambahkan melalui dialog "Tambah Jadwal" berlaku
    untuk SESI INI (disimpan di memori aplikasi) dan digabung dengan data server
    saat dirender; dialog menyediakan jalan pintas ke "Buat Kelas Baru" untuk
    penyimpanan permanen.
"""

import re
from datetime import datetime, timedelta

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from services import database_service as database
from controllers.workers import run_async

# Urutan hari kerja Indonesia -> weekday index (0 = Senin ... 6 = Minggu)
HARI_INDO = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
HARI_INDO_KE_INDEX = {h: i for i, h in enumerate(HARI_INDO)}

BULAN_INDO_JADWAL = [
    "Januari", "Februari", "Maret", "April", "Mei", "Juni",
    "Juli", "Agustus", "September", "Oktober", "November", "Desember",
]

_RE_JAM = re.compile(r"^\d{1,2}[:.]\d{2}$")


def _menit_dari_jam(jam: str) -> int:
    jam = jam.replace(".", ":")
    jam, mnt = jam.split(":")
    return int(jam) * 60 + int(mnt)


def validasi_waktu_jadwal(mulai: str, selesai: str) -> tuple:
    """Validasi pasangan jam jadwal.

    Mengembalikan (ok: bool, pesan: str). Pesan kosong bila valid.
    Memastikan format benar DAN jam selesai setelah jam mulai.
    """
    mul = (mulai or "").strip()
    sel = (selesai or "").strip()
    if not _RE_JAM.match(mul) or not _RE_JAM.match(sel):
        return False, "Format jam belum valid (contoh: 07.00)."
    if _menit_dari_jam(sel) <= _menit_dari_jam(mul):
        return False, "Jam selesai harus setelah jam mulai."
    return True, ""


def tanggal_label_hari(hari_fokus: int) -> str:
    """Tanggal kalender nyata untuk hari dalam pekan berjalan.

    Contoh: Senin, 3 September 2026.

    NOTA: questa funzione è mantenuta per compatibilità (test esistenti);
    il rendering effettivo usa _tanggal_fokus + semana_dates() per evitare
    date mescolate tra due settimane diverse.
    """
    now = datetime.now()
    offset = (hari_fokus - now.weekday()) % 7
    tanggal = now + timedelta(days=offset)
    return (f"{HARI_INDO[hari_fokus]}, {tanggal.day} "
            f"{BULAN_INDO_JADWAL[tanggal.month - 1]} {tanggal.year}")


def semana_dates(tanggal_fokus):
    """Le date dei 7 giorni (Lunedì..Domenica) della settimana che contiene
    `tanggal_fokus`. Ritorna una lista di date consecutive esatte.

    Esempio: fokus = Giovedì 10/09/2026 -> [Lun 7, Mar 8, ..., Dom 13/09/2026].
    Gestisce i confini di mese e di anno in modo naturale (date consecutive).
    """
    mon = tanggal_fokus - timedelta(days=tanggal_fokus.weekday())
    return [mon + timedelta(days=i) for i in range(7)]


def format_tanggal_label(tanggal) -> str:
    """Formato data completa: 'Senin, 7 September 2026'."""
    return (f"{HARI_INDO[tanggal.weekday()]}, {tanggal.day} "
            f"{BULAN_INDO_JADWAL[tanggal.month - 1]} {tanggal.year}")


def parse_jadwal_free_text(jadwal: str) -> list:
    """Parse teks jadwal bebas (mis. 'Senin & Rabu, 07.00-08.30, Ruang 201').

    Mengembalikan daftar dict agenda: {hari, jam_awal, jam_akhir, ruang}.
    Kembalikan [] bila tidak ada hari/jam yang dapat dikenali.
    """
    jadwal = (jadwal or "").strip()
    if not jadwal or jadwal in ("-", "--"):
        return []

    hari_terdeteksi = [h for h in HARI_INDO if re.search(rf"\b{h}\b", jadwal, re.IGNORECASE)]
    if not hari_terdeteksi:
        return []

    jam_cocok = re.findall(r"(\d{1,2})[:.](\d{2})", jadwal)
    if not jam_cocok:
        return []

    jam_awal = f"{jam_cocok[0][0]}:{jam_cocok[0][1]}"
    jam_akhir = f"{jam_cocok[1][0]}:{jam_cocok[1][1]}" if len(jam_cocok) > 1 else None

    ruang = ""
    m = re.search(r"\bruang\b\s+([\w.\- ]+)", jadwal, re.IGNORECASE)
    if m:
        ruang = m.group(1).strip().rstrip(",")

    return [
        {
            "hari": h,
            "jam_awal": jam_awal,
            "jam_akhir": jam_akhir or "",
            "ruang": ruang,
        }
        for h in hari_terdeteksi
    ]


class JadwalController:
    def __init__(self, main_window):
        self.main = main_window
        self.dataset_kelas = []
        self._filter_kelas_id = None
        self._hari_fokus = datetime.now().weekday()  # 0=Senin ...
        self._mode_minggu = False
        self._jadwal_ekstra = {}  # class_id -> list agenda runtime (sesi ini)

        self._konten_layout = None
        self._combo_filter = None
        self._btn_prev = None
        self._btn_today = None
        self._btn_next = None
        self._btn_toggle_hari = None
        self._btn_toggle_minggu = None
        self._btn_toggle_bulan = None
        self._summary_labels = {} 
        self._mode_bulan = False
        self._tanggal_terpilih = datetime.now().date()
        # [FIX DATE LOGIC] Ancore della data reale per i view Hari/Minggu:
        # _tanggal_fokus = giorno selezionato; la settimana mostrata è quella
        # che lo contiene (Lunedì..Domenica consecutive, niente mix tra 2 settimane).
        self._tanggal_fokus = datetime.now().date()

# ============================================================
    # SETUP HALAMAN
    # ============================================================
    def setup_halaman_jadwal(self):
        """Bangun struktur halaman Jadwal (tanpa jaringan). Dipanggil sekali saat login."""
        pg = getattr(self.main, "pageJadwal", None)
        if pg is None:
            return

        lay_lama = pg.layout()
        if lay_lama is not None:
            QWidget().setLayout(lay_lama)

        root = QVBoxLayout(pg)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        subtitle = QLabel("Agenda mengajar berdasarkan kelas yang sudah Anda buat.")
        subtitle.setObjectName("sectionCaption")
        title = QLabel("Jadwal")
        title.setObjectName("pageTitle")
        header.addWidget(title)
        header.addWidget(subtitle)
        header.addStretch()
        root.addLayout(header)

        # --- Toolbar ---
        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(0, 0, 0, 0)
        toolbar.setSpacing(10)

        self._btn_prev = self._nav_button("\u2190", "Hari sebelumnya")
        self._btn_today = self._nav_button("Hari ini", "Kembali ke hari ini")
        self._btn_next = self._nav_button("\u2192", "Hari berikutnya")
        self._btn_prev.setAccessibleName("Hari sebelumnya")
        self._btn_today.setAccessibleName("Hari ini")
        self._btn_next.setAccessibleName("Hari berikutnya")
        toolbar.addWidget(self._btn_prev)
        toolbar.addWidget(self._btn_today)
        toolbar.addWidget(self._btn_next)
        toolbar.addSpacing(6)

        self._combo_filter = QComboBox()
        self._combo_filter.setMinimumWidth(200)
        self._combo_filter.setToolTip("Filter berdasarkan kelas")
        self._combo_filter.setAccessibleName("Filter kelas")
        toolbar.addWidget(self._combo_filter)

        toolbar.addStretch()

        self._btn_toggle_hari = QPushButton("Hari Ini")
        self._btn_toggle_minggu = QPushButton("Minggu Ini")
        self._btn_toggle_bulan = QPushButton("Bulan Ini")
        for b in (self._btn_toggle_hari, self._btn_toggle_minggu, self._btn_toggle_bulan):
            b.setObjectName("chipBtn")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            toolbar.addWidget(b)

        btn_tambah = QPushButton("+ Tambah Jadwal")
        btn_tambah.setObjectName("btnPrimary")
        btn_tambah.setCursor(Qt.CursorShape.PointingHandCursor)
        toolbar.addWidget(btn_tambah)
        root.addLayout(toolbar)

        # --- Summary row ---
        summary_row = QHBoxLayout()
        summary_row.setSpacing(16)
        summary_items = (
            ("Kelas Terjadwal", "0 / 0"),
            ("Agenda Hari Ini", "0"),
            ("Total Agenda", "0"),
            ("Mapel Aktif", "0"),
        )
        for cap, val in summary_items:
            card = QFrame()
            card.setObjectName("card")
            card.setMinimumHeight(76)
            v = QVBoxLayout(card)
            v.setContentsMargins(16, 12, 16, 12)
            v.setSpacing(2)
            lbl_cap = QLabel(cap)
            lbl_cap.setObjectName("sectionCaption")
            lbl_val = QLabel(val)
            lbl_val.setObjectName("scheduleSummaryValue")
            v.addWidget(lbl_cap)
            v.addWidget(lbl_val)
            self._summary_labels[cap] = lbl_val
            summary_row.addWidget(card)
        root.addLayout(summary_row)

        # --- Konten scroll ---
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        container = QWidget()
        self._konten_layout = QVBoxLayout(container)
        self._konten_layout.setContentsMargins(0, 0, 0, 0)
        self._konten_layout.setSpacing(12)
        scroll.setWidget(container)
        root.addWidget(scroll, 1)

        # Wiring
        self._btn_prev.clicked.connect(self._hari_sebelumnya)
        self._btn_today.clicked.connect(self._hari_ini)
        self._btn_next.clicked.connect(self._hari_berikutnya)
        self._btn_toggle_hari.clicked.connect(lambda: self._set_mode("hari"))
        self._btn_toggle_minggu.clicked.connect(lambda: self._set_mode("minggu"))
        self._btn_toggle_bulan.clicked.connect(lambda: self._set_mode("bulan"))
        btn_tambah.clicked.connect(self.tambah_jadwal_untuk)
        self._combo_filter.currentIndexChanged.connect(self._on_filter_ubah)

        self._set_mode("minggu" if self._mode_minggu else "hari")
        self._render()

    def _nav_button(self, teks: str, tip: str) -> QPushButton:
        b = QPushButton(teks)
        b.setObjectName("btnSecondary" if teks == "Hari ini" else "iconBtn")
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setToolTip(tip)
        return b

    # ============================================================
    # PEMUATAN DATA (async / cache bersama)
    # ============================================================
    def muat_halaman_jadwal(self):
        """Ambil daftar kelas (cache bila ada) lalu render agenda."""
        if not self.main.user:
            return
        try:
            cache = getattr(self.main, "_kelas_cache", None)
            if cache:
                self._terima_data_kelas(cache)
                return
            kelas_ctrl = getattr(self.main, "kelas_ctrl", None)
            if kelas_ctrl and getattr(kelas_ctrl, "dataset_kelas", []):
                self._terima_data_kelas(kelas_ctrl.dataset_kelas)
                return
        except Exception:
            pass

        self._tampilkan_status("Memuat jadwal...")
        self._thread_j = run_async(
            database.secure_ambil_daftar_kelas,
            self._terima_data_kelas,
            self._gagal_muat_kelas,
        )

    # ============================================================
    # RENDER AGENDA
    # ============================================================
    def _agenda_lengkap(self):
        """Gabungkan agenda dari server + jadwal runtime sesi ini."""
        hasil = []
        for k in self.dataset_kelas:
            kid = k.get("id")
            if self._filter_kelas_id and kid != self._filter_kelas_id:
                continue
            for a in parse_jadwal_free_text(k.get("jadwal")):
                agenda = self._agenda_dari_parse(a, k)
                agenda["sumber"] = "server"
                hasil.append(agenda)
            for a in self._jadwal_ekstra.get(kid, []):
                agenda = dict(a)
                agenda["sumber"] = "runtime"
                agenda["id_kelas"] = kid
                agenda["nama_kelas"] = k.get("nama_kelas", agenda.get("nama_kelas", "Kelas"))
                agenda["mata_pelajaran"] = k.get(
                    "mata_pelajaran", agenda.get("mata_pelajaran", "Mapel"))
                hasil.append(agenda)

        def _kunci(a):
            hari = HARI_INDO_KE_INDEX.get(a.get("hari"), 9)
            jam = a.get("jam_awal", "99:99")
            return hari, jam

        hasil.sort(key=_kunci)
        return hasil

    @staticmethod
    def _agenda_dari_parse(a, k):
        return {
            "hari": a["hari"],
            "jam_awal": a["jam_awal"],
            "jam_akhir": a.get("jam_akhir", ""),
            "ruang": a.get("ruang", ""),
            "id_kelas": k.get("id"),
            "nama_kelas": k.get("nama_kelas", "Kelas"),
            "mata_pelajaran": k.get("mata_pelajaran", "Mapel"),
            "semester": k.get("semester", ""),
        }

    def _render(self):
        if self._konten_layout is None:
            return

        agenda = self._agenda_lengkap()
        self._perbarui_summary(agenda)
        self._perbarui_combo_filter()
        self._kosongkan_konten()

        if not self.dataset_kelas:
            self._tampilkan_status(
                "Belum ada kelas. Buat kelas di menu Kelas untuk mulai menjadwalkan.",
                cta=True,
            )
            return

        if not agenda:
            self._kosongkan_konten()
            self._tampilkan_status(
                "Belum ada agenda untuk periode ini.\n\n"
                "Tambahkan jadwal saat membuat kelas, atau gunakan tombol "
                "\u201c+ Tambah Jadwal\u201d di atas untuk mengatur agenda sesi ini.",
                cta=True,
            )
            return

        if self._mode_bulan:
            self._render_bulan(agenda)
        elif self._mode_minggu:
            self._render_minggu(agenda)
        else:
            self._render_hari(agenda)

    def _render_bulan(self, agenda):
        """Calendar-centric Bulan view: grid 7-kolom + agenda tanggal terpilih.

        Reiutilizza i dati agenda già disponibili (nessuna API per cella).
        """
        import calendar as _cal
        from datetime import date as _date

        # Header mese — semantica onesta: il calendario mostra l'orario
        # settimanale ricorrente ("Jadwal berulang"), non date storiche di sessione.
        judul = QLabel(self._tanggal_terpilih.strftime("%B %Y"))
        judul.setObjectName("sectionTitle")
        self._konten_layout.addWidget(judul)
        note = QLabel("Jadwal berulang (orari settimanali ricorrenti)")
        note.setObjectName("scheduleEmptyStateBody")
        note.setWordWrap(True)
        self._konten_layout.addWidget(note)

        # Build event map per giorno del mese
        event_map = {}
        for a in agenda:
            hari_idx = HARI_INDO_KE_INDEX.get(a.get("hari"))
            # Manca il legame 'data' esplicito: mappiamo per giorno della
            # settimana nel mese corrente (presentazione, non persistenza).
            # Questo conserva il comportamento attuale di agenda per Hari/Minggu.
            # (Vedi limite documentato nel report.)
            if hari_idx is None:
                continue
            # primo giorno del mese allineato a Lunedì=0
            first_weekday = _date(self._tanggal_terpilih.year,
                                  self._tanggal_terpilih.month, 1).weekday()
            for day in range(1, _cal.monthrange(self._tanggal_terpilih.year,
                                                self._tanggal_terpilih.month)[1] + 1):
                if (first_weekday + day - 1) % 7 == hari_idx:
                    event_map.setdefault(day, []).append(a)

        # Grid 7 kolom (Senin..Minggu)
        header_labels = ["Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min"]
        grid = QGridLayout()
        grid.setSpacing(6)
        for c, lbl in enumerate(header_labels):
            h = QLabel(lbl)
            h.setObjectName("sectionCaption")
            h.setAlignment(Qt.AlignmentFlag.AlignCenter)
            grid.addWidget(h, 0, c)

        days_in_month = _cal.monthrange(self._tanggal_terpilih.year,
                                        self._tanggal_terpilih.month)[1]
        first_weekday = _date(self._tanggal_terpilih.year,
                              self._tanggal_terpilih.month, 1).weekday()
        r, c = 1, first_weekday
        today = datetime.now().date()
        for day in range(1, days_in_month + 1):
            cell_date = _date(self._tanggal_terpilih.year,
                              self._tanggal_terpilih.month, day)
            cell = QPushButton(str(day))
            cell.setObjectName("dayCell")
            cell.setAccessibleName(
                f"{day} {self._tanggal_terpilih.strftime('%B %Y')}")
            cell.setCursor(Qt.CursorShape.PointingHandCursor)
            cell.setFixedHeight(56)
            terpilih = (cell_date == self._tanggal_terpilih)
            if terpilih:
                cell.setObjectName("dayCellSelected")
            if cell_date == today:
                cell.setToolTip("Hari ini")
            if event_map.get(day):
                cell.setText(f"{day}\n{len(event_map[day])} agenda")
            else:
                cell.setText(str(day))
            cell.clicked.connect(lambda _=False, d=cell_date: self._pilih_tanggal(d))
            grid.addWidget(cell, r, c)
            c += 1
            if c == 7:
                c = 0; r += 1

        self._konten_layout.addLayout(grid)

        # Agenda tanggal terpilih
        self._render_agenda_terpilih(event_map)

    def _render_agenda_terpilih(self, event_map):
        """Mostra agenda della data selezionata sotto il calendario."""
        day = self._tanggal_terpilih.day
        events = event_map.get(day, [])
        lbl_titolo = QLabel(
            f"Agenda {self._tanggal_terpilih.strftime('%d %B %Y')} "
            "\u00b7 Jadwal berulang")
        lbl_titolo.setObjectName("sectionTitle")
        self._konten_layout.addWidget(lbl_titolo)
        if not events:
            vuoto = QLabel("Belum ada agenda pada tanggal ini.")
            vuoto.setObjectName("scheduleEmptyStateBody")
            self._konten_layout.addWidget(vuoto)
            return
        for a in events:
            self._konten_layout.addWidget(self._buat_kartu_agenda(a))

    def _pilih_tanggal(self, d):
        self._tanggal_terpilih = d
        self._render()

    def _render_hari(self, agenda):
        header = QLabel(format_tanggal_label(self._tanggal_fokus))
        header.setObjectName("sectionTitle")
        self._konten_layout.addWidget(header)

        hari_items = [a for a in agenda
                      if HARI_INDO_KE_INDEX.get(a.get("hari")) == self._tanggal_fokus.weekday()]
        if not hari_items:
            kosong = QLabel("Belum ada agenda untuk hari ini.")
            kosong.setObjectName("scheduleEmptyStateBody")
            self._konten_layout.addWidget(kosong)
            btn = QPushButton("+ Tambah Jadwal")
            btn.setObjectName("btnPrimary")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(self.tambah_jadwal_untuk)
            self._konten_layout.addWidget(btn, 0, Qt.AlignmentFlag.AlignLeft)
            return
        for a in hari_items:
            self._konten_layout.addWidget(self._buat_kartu_agenda(a))

    def _render_minggu(self, agenda):
        per_hari = {}
        for a in agenda:
            if a.get("hari") in HARI_INDO:
                per_hari.setdefault(a["hari"], []).append(a)

        # Le date della settimana che contiene _tanggal_fokus: 7 date CONSECUTIVE
        # (Mai mescolare due settimane diverse).
        for tanggal in semana_dates(self._tanggal_fokus):
            hari = HARI_INDO[tanggal.weekday()]
            items = per_hari.get(hari, [])
            header = QLabel(f"{format_tanggal_label(tanggal)} \u00b7 {len(items)} agenda")
            header.setObjectName("sectionTitle")
            self._konten_layout.addWidget(header)
            if not items:
                kosong = QLabel("Tidak ada agenda.")
                kosong.setObjectName("scheduleEmptyStateBody")
                self._konten_layout.addWidget(kosong)
                continue
            for a in items:
                self._konten_layout.addWidget(self._buat_kartu_agenda(a))

    def _buat_kartu_agenda(self, agenda):
        card = QFrame()
        card.setObjectName("cardAgenda")

        h = QHBoxLayout(card)
        h.setContentsMargins(14, 12, 14, 12)
        h.setSpacing(16)

        kiri = QVBoxLayout()
        kiri.setSpacing(4)

        jam_txt = agenda.get("jam_awal", "--:--")
        if agenda.get("jam_akhir"):
            jam_txt += f" \u2013 {agenda['jam_akhir']}"
        if agenda.get("sumber") == "runtime":
            jam_txt += "  \u00b7 sesi ini"
        lbl_jam = QLabel(jam_txt)
        lbl_jam.setObjectName("scheduleSummaryValue")
        kiri.addWidget(lbl_jam)

        lbl_mapel = QLabel((agenda.get("mata_pelajaran") or "Mapel").upper())
        lbl_mapel.setObjectName("kelasMapel")
        kiri.addWidget(lbl_mapel)

        info = agenda.get("nama_kelas", "Kelas")
        if agenda.get("semester"):
            info += f" \u00b7 {agenda['semester']}"
        lbl_kelas = QLabel(info)
        lbl_kelas.setObjectName("kelasMeta")
        kiri.addWidget(lbl_kelas)

        if agenda.get("ruang"):
            lbl_ruang = QLabel(f"Ruang {agenda['ruang']}")
            lbl_ruang.setObjectName("sectionCaption")
            kiri.addWidget(lbl_ruang)

        h.addLayout(kiri)
        h.addStretch()

        kanan = QVBoxLayout()
        kanan.setSpacing(6)
        btn = QPushButton("Mulai Mengajar")
        btn.setObjectName("btnPrimary")
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setFixedHeight(38)
        btn.clicked.connect(lambda _=False, a=agenda: self._mulai_mengajar(a))
        kanan.addWidget(btn)
        h.addLayout(kanan)

        return card

    # ============================================================
    # SUMMARY, FILTER, STATUS
    # ============================================================
    def _perbarui_summary(self, agenda):
        total_kelas = len(self.dataset_kelas)
        terjadwal = len([
            k for k in self.dataset_kelas
            if parse_jadwal_free_text(k.get("jadwal")) or self._jadwal_ekstra.get(k.get("id"))
        ])
        hari_ini_nama = HARI_INDO[datetime.now().weekday()]
        agenda_hari_ini = len([a for a in agenda if a.get("hari") == hari_ini_nama])
        mapel_unik = set()
        for a in agenda:
            if a.get("mata_pelajaran"):
                mapel_unik.add(a["mata_pelajaran"])

        mapping = {
            "Kelas Terjadwal": f"{terjadwal} / {total_kelas}",
            "Agenda Hari Ini": str(agenda_hari_ini),
            "Total Agenda": str(len(agenda)),
            "Mapel Aktif": str(len(mapel_unik)),
        }
        for cap, val in mapping.items():
            lbl = self._summary_labels.get(cap)
            if lbl is not None:
                lbl.setText(val)

    def _perbarui_combo_filter(self):
        cb = self._combo_filter
        if cb is None:
            return
        cb.blockSignals(True)
        pilihan_saat_ini = cb.currentData()
        cb.clear()
        cb.addItem("Semua Kelas", None)
        for k in self.dataset_kelas:
            cb.addItem(
                f"{k.get('nama_kelas', 'Kelas')} \u00b7 {k.get('mata_pelajaran', '')}",
                k.get("id"))
        if pilihan_saat_ini is not None:
            idx = cb.findData(pilihan_saat_ini)
            if idx >= 0:
                cb.setCurrentIndex(idx)
        cb.blockSignals(False)

    def _kosongkan_konten(self):
        lay = self._konten_layout
        if lay is None:
            return
        while lay.count():
            item = lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
            else:
                sub = item.layout()
                if sub is not None:
                    while sub.count():
                        si = sub.takeAt(0)
                        sw_ = si.widget()
                        if sw_ is not None:
                            sw_.deleteLater()

    def _tampilkan_status(self, teks, error=False, cta=False):
        if self._konten_layout is None:
            return
        self._kosongkan_konten()
        lbl = QLabel(teks)
        lbl.setObjectName("scheduleEmptyStateBody")
        lbl.setWordWrap(True)
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._konten_layout.addWidget(lbl)
        if error:
            btn = QPushButton("Coba Lagi")
            btn.setObjectName("btnSecondary")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(self.muat_halaman_jadwal)
            self._konten_layout.addWidget(btn, 0, Qt.AlignmentFlag.AlignCenter)
        elif cta:
            btn = QPushButton("+ Tambah Jadwal")
            btn.setObjectName("btnPrimary")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(self.tambah_jadwal_untuk)
            self._konten_layout.addWidget(btn, 0, Qt.AlignmentFlag.AlignCenter)

    # ============================================================
    # NAVIGASI & MODE
    # ============================================================
    def _set_mode(self, mode: str):
        """Switch fra Hari / Minggu / Bulan.

        In mode Bulan: tombol prev/next sposta di MESE, Hari ini torna al mese corrente.
        """
        self._mode_minggu = (mode == "minggu")
        self._mode_bulan = (mode == "bulan")
        for b, m in ((self._btn_toggle_hari, "hari"),
                     (self._btn_toggle_minggu, "minggu"),
                     (self._btn_toggle_bulan, "bulan")):
            if b is None:
                continue
            b.setObjectName("chipBtn" if m == mode else "btnSecondary")
            b.style().unpolish(b)
            b.style().polish(b)
        for b in (self._btn_prev, self._btn_next):
            if b is not None:
                b.setEnabled(True)
        if self._btn_today is not None:
            self._btn_today.setEnabled(True)
        self._render()

    def _hari_sebelumnya(self):
        if self._mode_bulan:
            self._bayangan_bulan(-1)
            return
        step = 7 if self._mode_minggu else 1
        self._tanggal_fokus = self._tanggal_fokus - timedelta(days=step)
        self._hari_fokus = self._tanggal_fokus.weekday()
        self._render()

    def _hari_berikutnya(self):
        if self._mode_bulan:
            self._bayangan_bulan(1)
            return
        step = 7 if self._mode_minggu else 1
        self._tanggal_fokus = self._tanggal_fokus + timedelta(days=step)
        self._hari_fokus = self._tanggal_fokus.weekday()
        self._render()

    def _hari_ini(self):
        today = datetime.now().date()
        self._tanggal_fokus = today
        self._hari_fokus = today.weekday()
        if self._mode_bulan:
            self._tanggal_terpilih = today
        self._render()

    def _bayangan_bulan(self, delta: int):
        """Sposta la selezione di un mese avanti/indietro."""
        y = self._tanggal_terpilih.year
        m = self._tanggal_terpilih.month + delta
        while m < 1:
            m += 12; y -= 1
        while m > 12:
            m -= 12; y += 1
        import calendar as _cal
        day = min(self._tanggal_terpilih.day, _cal.monthrange(y, m)[1])
        self._tanggal_terpilih = self._tanggal_terpilih.replace(year=y, month=m, day=day)
        self._render()

    def _on_filter_ubah(self, _index):
        cb = self._combo_filter
        if cb is None:
            return
        self._filter_kelas_id = cb.currentData()
        self._render()

    def fokus_kelas(self, class_id, _nama_kelas=None):
        """Fokuskan agenda ke satu kelas (dipanggil dari menu kartu Kelas)."""
        self._filter_kelas_id = class_id
        self._set_mode(False)
        if hasattr(self.main, "pindah_halaman"):
            self.main.pindah_halaman(2)

    # ============================================================
    # ACTION
    # ============================================================
    def _mulai_mengajar(self, agenda):
        class_id = agenda.get("id_kelas")
        if not class_id:
            return
        mc = getattr(self.main, "mengajar_ctrl", None)
        if mc is not None:
            mc.buka_kelas_spesifik(
                class_id,
                agenda.get("nama_kelas", "Kelas"),
                agenda.get("mata_pelajaran"),
                eksternal=True,
            )
        self.main.pindah_halaman(3)

    def tambah_jadwal_untuk(self, data_kelas=None):
        """Dialog 'Tambah Jadwal'. Menyimpan jadwal runtime untuk sesi ini."""
        if not self.dataset_kelas:
            self.main.show_toast("Data kelas belum tersedia. Buka menu Kelas dulu.", "info")
            return

        dlg = QDialog(self.main)
        dlg.setWindowTitle("Tambah Jadwal")
        dlg.setMinimumWidth(420)
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(22, 22, 22, 22)
        lay.setSpacing(8)

        def _field(teks, widget):
            lbl = QLabel(teks)
            lbl.setObjectName("sectionCaption")
            lay.addWidget(lbl)
            lay.addWidget(widget)

        combo_kelas = QComboBox()
        for k in self.dataset_kelas:
            combo_kelas.addItem(
                f"{k.get('nama_kelas', 'Kelas')} \u00b7 {k.get('mata_pelajaran', '')}",
                k.get("id"))
        if data_kelas and data_kelas.get("id"):
            idx = combo_kelas.findData(data_kelas.get("id"))
            if idx >= 0:
                combo_kelas.setCurrentIndex(idx)

        combo_hari = QComboBox()
        combo_hari.addItems(HARI_INDO)

        input_mulai = QLineEdit("07.00")
        input_mulai.setPlaceholderText("Contoh: 07.00")
        input_selesai = QLineEdit("08.30")
        input_selesai.setPlaceholderText("Contoh: 08.30")
        input_ruang = QLineEdit()
        input_ruang.setPlaceholderText("Contoh: Ruang 201 (opsional)")

        lbl_preview = QLabel()
        lbl_preview.setObjectName("kelasMeta")
        lbl_preview.setWordWrap(True)

        _field("KELAS *", combo_kelas)
        lay.addSpacing(4)
        _field("HARI *", combo_hari)
        lay.addSpacing(4)
        _field("JAM MULAI *", input_mulai)
        lay.addSpacing(4)
        _field("JAM SELESAI *", input_selesai)
        lay.addSpacing(4)
        _field("RUANGAN", input_ruang)
        lay.addSpacing(8)
        lay.addWidget(lbl_preview)

        lbl_catatan = QLabel(
            "Jadwal tambahan berlaku untuk sesi ini. Untuk menyimpan permanen, "
            "gunakan tombol \u201cBuat Kelas Baru\u201d dan isi kolom Jadwal.")
        lbl_catatan.setObjectName("scheduleEmptyStateBody")
        lbl_catatan.setWordWrap(True)
        lay.addWidget(lbl_catatan)

        def _update_preview(*_a):
            mul = input_mulai.text().strip()
            sel = input_selesai.text().strip()
            ok, pesan = validasi_waktu_jadwal(mul, sel)
            if not ok:
                lbl_preview.setText(pesan)
                return
            ruang = input_ruang.text().strip()
            prev = f"{combo_hari.currentText()}, {mul} \u2013 {sel}"
            if ruang:
                prev += f", Ruang {ruang}"
            lbl_preview.setText(prev)

        combo_hari.currentIndexChanged.connect(_update_preview)
        input_mulai.textChanged.connect(_update_preview)
        input_selesai.textChanged.connect(_update_preview)
        input_ruang.textChanged.connect(_update_preview)
        _update_preview()

        btn_batal = QPushButton("Batal")
        btn_batal.setObjectName("btnSecondary")
        btn_batal.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_buat = QPushButton("Buat Kelas Baru")
        btn_buat.setObjectName("btnSecondary")
        btn_buat.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_simpan = QPushButton("Simpan Jadwal")
        btn_simpan.setObjectName("btnPrimary")
        btn_simpan.setCursor(Qt.CursorShape.PointingHandCursor)

        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(btn_batal)
        row.addWidget(btn_buat)
        row.addWidget(btn_simpan)
        lay.addLayout(row)

        def _simpan():
            mul = input_mulai.text().strip().replace(".", ":")
            sel = input_selesai.text().strip().replace(".", ":")
            ok, pesan = validasi_waktu_jadwal(mul, sel)
            if not ok:
                QMessageBox.warning(dlg, "Jam Tidak Valid", pesan)
                return
            kid = combo_kelas.currentData()
            if not kid:
                return
            agenda = {
                "hari": combo_hari.currentText(),
                "jam_awal": mul,
                "jam_akhir": sel,
                "ruang": input_ruang.text().strip(),
                "sumber": "runtime",
            }
            self._jadwal_ekstra.setdefault(kid, []).append(agenda)
            dlg.accept()
            self.main.show_toast("Jadwal ditambahkan untuk sesi ini.", "success")
            self._render()

        def _buka_buat_kelas():
            dlg.accept()
            kc = getattr(self.main, "kelas_ctrl", None)
            if kc is not None:
                kc.aksi_buat_kelas()

        btn_batal.clicked.connect(dlg.reject)
        btn_simpan.clicked.connect(_simpan)
        btn_buat.clicked.connect(_buka_buat_kelas)

        dlg.exec()

    def _terima_data_kelas(self, daftar):
        self.dataset_kelas = list(daftar or [])
        try:
            self.main._kelas_cache = list(self.dataset_kelas)
        except Exception:
            pass
        self._render()

    def _gagal_muat_kelas(self, pesan):
        self.dataset_kelas = []
        self._tampilkan_status(
            "Gagal memuat jadwal. Periksa koneksi lalu coba lagi.",
            error=True,
        )