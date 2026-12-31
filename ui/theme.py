"""
GuruPro Design System v2 -- "Modern Academic SaaS"
===================================================
Satu sumber kebenaran untuk warna, tipografi, radius, spacing, komponen.

Pemakaian:
    from ui import theme
    theme.apply(app)                # light/dark sesuai setting tersimpan
    theme.set_dark(app, True)       # ganti mode runtime + persist

Aturan penting:
- TIDAK ada properti kursor CSS di dalam QSS (larangan Qt -- "Unknown property").
  Pointer cursor diset lewat Python:
      widget.setCursor(Qt.CursorShape.PointingHandCursor)
"""

from PySide6.QtCore import QSettings
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

_ORG = "GuruPro"
_APP = "Tema"

# ------------------------------------------------------------------
# DESIGN TOKENS (spesifikasi resmi GuruPro v2)
# ------------------------------------------------------------------
# Hierarki permukaan (dark):
#   bg -> surface -> surfaceRaised -> surfaceInput
#   border -> borderStrong
# Semantic dipakai sebagai *foreground* + *soft surface* + border muted,
# bukan warna penuh yang "berteriak".
LIGHT = {
    "BG": "#F8FAFC",
    "SURFACE": "#FFFFFF",
    "SURFACE_ALT": "#F1F5F9",
    "SURFACE_RAISED": "#FFFFFF",
    "SURFACE_INPUT": "#FFFFFF",
    "TEXT": "#0F172A",
    "TEXT2": "#475569",
    "MUTED": "#64748B",
    "DISABLED": "#94A3B8",
    "BORDER": "#E2E8F0",
    "BORDER_STRONG": "#CBD5E1",
    "PRIMARY": "#2563EB",
    "PRIMARY_HOVER": "#1D4ED8",
    "PRIMARY_DEEP": "#1E40AF",
    "SOFT": "#EFF6FF",
    "ON_SOFT": "#1D4ED8",
    "SUCCESS": "#16A34A",
    "SUCCESS_SOFT": "rgba(22,163,74,0.10)",
    "WARNING": "#D97706",
    "WARNING_SOFT": "rgba(217,119,6,0.10)",
    "ERROR": "#DC2626",
    "DANGER_SOFT": "rgba(220,38,38,0.08)",
    "INFO": "#0284C7",
    "INFO_SOFT": "rgba(2,132,199,0.10)",
    "SIDEBAR_BG": "#0F172A",
    "SIDEBAR_TEXT": "#CBD5E1",
    "SIDEBAR_HOVER": "#1E293B",
}

DARK = {
    "BG": "#0B1220",
    "SURFACE": "#162238",
    "SURFACE_ALT": "#1B2940",
    "SURFACE_RAISED": "#1B2940",
    "SURFACE_INPUT": "#111B2D",
    "TEXT": "#F8FAFC",
    "TEXT2": "#CBD5E1",
    "MUTED": "#94A3B8",
    "DISABLED": "#64748B",
    "BORDER": "#2A3A52",
    "BORDER_STRONG": "#334155",
    "PRIMARY": "#3B82F6",
    "PRIMARY_HOVER": "#60A5FA",
    "PRIMARY_DEEP": "#2563EB",
    "SOFT": "#172B4D",
    "ON_SOFT": "#93C5FD",
    "SUCCESS": "#22C55E",
    "SUCCESS_SOFT": "rgba(34,197,94,0.12)",
    "WARNING": "#F59E0B",
    "WARNING_SOFT": "rgba(245,158,11,0.12)",
    "ERROR": "#EF4444",
    "DANGER_SOFT": "rgba(239,68,68,0.12)",
    "INFO": "#38BDF8",
    "INFO_SOFT": "rgba(56,189,248,0.12)",
    "SIDEBAR_BG": "#09111F",
    "SIDEBAR_TEXT": "#CBD5E1",
    "SIDEBAR_HOVER": "#162238",
}


def is_dark() -> bool:
    return QSettings(_ORG, _APP).value("dark", "false") in ("true", True)


def set_dark_flag(dark: bool) -> None:
    QSettings(_ORG, _APP).setValue("dark", "true" if dark else "false")


def palette(dark: bool | None = None) -> dict:
    """Palet aktif; dark=None berarti ikut setting tersimpan."""
    if dark is None:
        dark = is_dark()
    return dict(DARK if dark else LIGHT)

_QSS = """
/* ================= BASIS ================= */
QMainWindow, QDialog {{ background-color: {BG}; }}
QWidget {{
    font-family: 'Segoe UI', 'Inter', sans-serif;
    font-size: 13px;
    color: {TEXT};
}}
QToolTip {{
    background-color: {TEXT}; color: {SURFACE};
    border: none; padding: 6px 10px; border-radius: 6px;
}}

/* ================= SIDEBAR (identitas GuruPro) ================= */
#sidebar {{
    background-color: {SIDEBAR_BG};
    border-right: 1px solid {BORDER};
}}
#sidebar QLabel {{ background: transparent; color: {SIDEBAR_TEXT}; }}
#sidebarBrand {{ color: #FFFFFF; font-size: 17px; font-weight: 800; }}
#sidebarBrandSub {{ color: {SIDEBAR_TEXT}; font-size: 10.5px; }}
#logoBadge {{
    background-color: {PRIMARY};
    color: #FFFFFF; font-size: 16px; font-weight: 800;
    border-radius: 9px;
}}
QPushButton[navBtn="true"] {{
    text-align: left;
    padding: 11px 14px 11px 15px;
    border: none;
    border-radius: 8px;
    background-color: transparent;
    color: {SIDEBAR_TEXT};
    font-size: 13.5px; font-weight: 600;
}}
QPushButton[navBtn="true"]:hover:!checked {{ background-color: {SIDEBAR_HOVER}; color: {SIDEBAR_TEXT}; }}
QPushButton[navBtn="true"]:checked {{
    background-color: {SOFT};
    color: {ON_SOFT};
    border-left: 3px solid {PRIMARY};
    padding-left: 12px;
}}
QPushButton[navBtn="logout"] {{
    text-align: left; padding: 11px 14px 11px 15px; border: none;
    border-radius: 8px; background: transparent;
    color: {ERROR}; font-size: 13.5px; font-weight: 600;
}}
QPushButton[navBtn="logout"]:hover {{ background-color: {DANGER_SOFT}; color: {ERROR}; }}
#sidebarDivider {{ background-color: {BORDER}; max-height: 1px; border: none; }}

/* ================= TOPBAR ================= */
#topbar {{
    background-color: {SURFACE};
    border-bottom: 1px solid {BORDER};
}}
#pageTitle {{ font-size: 24px; font-weight: 700; color: {TEXT}; }}
#profileChip {{
    background-color: transparent;
    border: 1px solid {BORDER};
    border-radius: 10px;
}}
#profileChip:hover {{ background-color: {SURFACE_ALT}; }}
#chipName {{ font-weight: 700; font-size: 12.5px; color: {TEXT}; background: transparent; }}
#chipSub {{ font-size: 10.5px; color: {MUTED}; background: transparent; }}

/* ================= CONTENT & KARTU ================= */
#contentArea {{ background-color: {BG}; }}
QFrame#card, QFrame#cardHadir, QFrame#cardTugas, QFrame#cardInfo {{
    background-color: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 12px;
}}
QFrame#cardHero {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                stop:0 {PRIMARY}, stop:1 {PRIMARY_DEEP});
    border-radius: 12px; border: none;
}}
#cardHero QLabel {{ color: #FFFFFF; background: transparent; }}
#greetingTitle {{ font-size: 26px; font-weight: 700; color: {TEXT}; }}
#greetingSub {{ font-size: 13px; color: {MUTED}; }}
#heroTitle {{ font-size: 28px; font-weight: 700; color: #FFFFFF; background: transparent; }}
#heroSub {{ font-size: 13px; color: rgba(255,255,255,0.85); background: transparent; }}
#heroMeta {{ font-size: 12px; color: rgba(255,255,255,0.78); background: transparent; }}
#sectionTitle {{ font-size: 16px; font-weight: 700; color: {TEXT}; }}
#sectionCaption {{ font-size: 12px; color: {MUTED}; }}
#sectionSubtitle {{ font-size: 13px; color: {MUTED}; }}
#scheduleSummaryValue {{ font-size: 22px; font-weight: 800; color: {TEXT}; background: transparent; }}
#scheduleEmptyStateBody {{ font-size: 13px; color: {MUTED}; background: transparent; }}
#quickAction {{
    background-color: rgba(255,255,255,0.12);
    border: 1px solid rgba(255,255,255,0.2);
    border-radius: 10px;
    color: #FFFFFF;
    padding: 10px 12px;
    font-size: 12.5px;
    font-weight: 600;
}}
#quickAction:hover {{ background-color: rgba(255,255,255,0.18); }}
QFrame#kelasCard {{
    background-color: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px;
}}
QFrame#kelasCard:hover {{ border-color: {PRIMARY}; }}
QFrame#kelasAccent {{ background-color: {PRIMARY}; border: none; border-radius: 6px; }}
#kelasMapel {{ font-size: 17px; font-weight: 800; color: {TEXT}; background: transparent; }}
#kelasMeta {{ font-size: 13px; font-weight: 700; color: {PRIMARY}; background: transparent; }}
#kelasJadwal {{ font-size: 12px; color: {MUTED}; background: transparent; }}
#kelasStatusChip {{
    background-color: {SUCCESS_SOFT}; color: {SUCCESS}; border: 1px solid rgba(34,197,94,0.25);
    border-radius: 999px; padding: 3px 10px; font-size: 10.5px; font-weight: 700;
}}
#kelasProgress {{
    background-color: {SURFACE_ALT}; border: 1px solid {BORDER}; border-radius: 6px;
    min-height: 8px; max-height: 8px;
}}
#kelasProgress::chunk {{ background-color: {PRIMARY}; border-radius: 6px; }}
#kelasMetricLabel {{ color: {MUTED}; font-size: 11px; font-weight: 700; background: transparent; }}
#kelasMetricValue {{ color: {TEXT}; font-size: 12px; font-weight: 700; background: transparent; }}
#kelasEmpty {{ color: {MUTED}; font-size: 13px; font-style: italic; background: transparent; }}
"""
_QSS_KOMPONEN = """
/* ================= STAT CARD ================= */
#statCard {{ background-color: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px; }}
#statIconWrap {{
    background-color: {SOFT}; border-radius: 9px;
    min-width: 34px; max-width: 34px; min-height: 34px; max-height: 34px;
}}
#statCaption {{ font-size: 11px; font-weight: 700; letter-spacing: 0.6px; color: {MUTED}; }}
#statValue {{ font-size: 24px; font-weight: 800; color: {TEXT}; }}
#statLabel {{ font-size: 12px; color: {MUTED}; }}
#statSupport {{ font-size: 12px; color: {MUTED}; }}
#lblAngkaHadir {{ font-size: 26px; font-weight: 800; color: {SUCCESS}; }}
#lblAngkaTugas {{ font-size: 26px; font-weight: 800; color: {PRIMARY}; }}

/* ================= TIMELINE & AKTIVITAS ================= */
#timelineDot {{ background-color: {PRIMARY}; border-radius: 4px; min-width: 8px; max-width: 8px; min-height: 8px; max-height: 8px; }}
#timelineLine {{ background-color: {BORDER}; max-width: 2px; }}
#timelineTime {{ color: {PRIMARY}; font-weight: 700; font-size: 12px; background: transparent; }}
#timelineTitle {{ font-weight: 600; font-size: 13px; color: {TEXT}; background: transparent; }}
#timelineSub {{ font-size: 12px; color: {MUTED}; background: transparent; }}
#timelineStatus {{
    background-color: {SOFT}; color: {ON_SOFT}; border: 1px solid rgba(37,99,235,0.16);
    border-radius: 999px; padding: 4px 8px; font-size: 10.5px; font-weight: 700;
}}
#activityText {{ font-size: 12.5px; color: {TEXT2}; background: transparent; }}
#activityTime {{ font-size: 11px; color: {MUTED}; background: transparent; }}
#emptyNote {{ color: {MUTED}; font-size: 12.5px; background: transparent; }}

/* ================= INPUT ================= */
QLineEdit, QComboBox, QSpinBox {{
    background-color: {SURFACE_INPUT};
    border: 1px solid {BORDER};
    border-radius: 10px;
    padding: 9px 12px;
    color: {TEXT};
    selection-background-color: {PRIMARY};
    selection-color: #FFFFFF;
}}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus {{
    border: 1px solid {PRIMARY};
}}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled {{
    background-color: {SURFACE_INPUT}; color: {MUTED};
}}
QLineEdit[error="true"] {{ border: 1px solid {ERROR}; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox::down-arrow {{
    image: none; border-left: 4px solid transparent;
    border-right: 4px solid transparent; border-top: 5px solid {MUTED};
    margin-right: 10px;
}}
QComboBox QAbstractItemView {{
    background-color: {SURFACE}; border: 1px solid {BORDER};
    border-radius: 8px; selection-background-color: {SOFT};
    selection-color: {ON_SOFT}; padding: 4px; outline: none;
}}
QComboBox[status="success"], QSpinBox[status="success"] {{
    background-color: {SUCCESS_SOFT};
    border: 1px solid rgba(34, 197, 94, 0.35);
    color: {SUCCESS};
}}
QComboBox[status="warning"], QSpinBox[status="warning"] {{
    background-color: {WARNING_SOFT};
    border: 1px solid rgba(245, 158, 11, 0.35);
    color: {WARNING};
}}
QComboBox[status="info"], QSpinBox[status="info"] {{
    background-color: {INFO_SOFT};
    border: 1px solid rgba(56, 189, 248, 0.35);
    color: {INFO};
}}
QComboBox[status="danger"], QSpinBox[status="danger"] {{
    background-color: {DANGER_SOFT};
    border: 1px solid rgba(239, 68, 68, 0.30);
    color: {ERROR};
}}

/* ================= TOMBOL ================= */
QPushButton {{
    border: none; border-radius: 9px; padding: 9px 16px;
    font-size: 13px; font-weight: 600; color: {TEXT};
    background-color: transparent;
}}
QPushButton#btnPrimary {{
    background-color: {PRIMARY}; color: #FFFFFF;
    padding: 11px 20px; font-weight: 700;
}}
QPushButton#btnPrimary:hover {{ background-color: {PRIMARY_HOVER}; }}
QPushButton#btnPrimary:pressed {{ background-color: {PRIMARY_DEEP}; }}
QPushButton#btnPrimary:disabled {{ background-color: {BORDER}; color: {MUTED}; }}
QPushButton#btnSecondary {{
    background-color: {SURFACE}; color: {TEXT};
    border: 1px solid {BORDER}; padding: 10px 18px;
}}
QPushButton#btnSecondary:hover {{ background-color: {SURFACE_ALT}; border-color: {MUTED}; }}
QPushButton#btnDangerSoft {{
    background-color: {DANGER_SOFT}; color: {ERROR};
    border: 1px solid rgba(239, 68, 68, 0.35); padding: 10px 18px;
}}
QPushButton#btnDangerSoft:hover {{ background-color: rgba(239, 68, 68, 0.18); }}
QPushButton#btnSuccess {{
    background-color: {SUCCESS}; color: #FFFFFF;
    padding: 11px 20px; font-weight: 700;
}}
QPushButton#btnSuccess:hover {{ background-color: #15803D; }}
QPushButton#iconBtn {{
    background-color: transparent; border: none;
    border-radius: 9px; padding: 7px;
}}
QPushButton#iconBtn:hover {{ background-color: {SURFACE_ALT}; }}
QPushButton#chipBtn {{
    background-color: {SURFACE_ALT}; color: {TEXT2};
    border: 1px solid {BORDER}; border-radius: 999px;
    padding: 6px 14px; font-size: 12px; font-weight: 700;
}}
QPushButton#chipBtn:hover {{ border-color: {PRIMARY}; color: {PRIMARY}; }}

/* ================= TABEL ================= */
QTableWidget {{
    background-color: {SURFACE}; alternate-background-color: {SURFACE_ALT};
    border: 1px solid {BORDER}; border-radius: 10px;
    gridline-color: transparent;
    selection-background-color: {SOFT}; selection-color: {ON_SOFT};
    font-size: 13px;
}}
QTableWidget::item {{ padding: 6px; border: none; border-bottom: 1px solid {BORDER}; }}
QHeaderView::section {{
    background-color: {SURFACE_RAISED}; color: {MUTED}; padding: 10px 8px;
    border: none; border-bottom: 1px solid {BORDER};
    font-weight: 700; font-size: 12px;
}}
QTableCornerButton::section {{ background-color: {SURFACE_RAISED}; border: none; }}
#tableAbsensi::item, #tableRekap::item {{ border-bottom: 1px solid {BORDER}; }}
#tableAbsensi::item:selected, #tableRekap::item:selected {{
    background-color: {SOFT}; color: {ON_SOFT};
}}

/* ================= SCROLLBAR ================= */
QScrollBar:vertical {{ background: transparent; width: 9px; margin: 4px 2px; }}
QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 4px; min-height: 36px; }}
QScrollBar::handle:vertical:hover {{ background: {MUTED}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 9px; margin: 2px 4px; }}
QScrollBar::handle:horizontal {{ background: {BORDER}; border-radius: 4px; min-width: 36px; }}
QScrollBar::handle:horizontal:hover {{ background: {MUTED}; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
QScrollArea {{ border: none; background: transparent; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}

/* ================= MENU DROPDOWN ================= */
QMenu {{
    background-color: {SURFACE}; border: 1px solid {BORDER};
    border-radius: 10px; padding: 6px;
}}
QMenu::item {{
    padding: 9px 24px 9px 14px; border-radius: 7px;
    color: {TEXT}; font-size: 13px;
}}
QMenu::item:selected {{ background-color: {SOFT}; color: {ON_SOFT}; }}
QMenu::separator {{ height: 1px; background-color: {BORDER}; margin: 5px 8px; }}

/* ================= DIALOG SISTEM ================= */
QMessageBox, QInputDialog, QFileDialog {{ background-color: {SURFACE}; }}
QMessageBox QLabel, QInputDialog QLabel {{ color: {TEXT}; font-size: 13px; }}
QMessageBox QPushButton, QInputDialog QPushButton, QFileDialog QPushButton {{
    background-color: {SURFACE_ALT}; color: {TEXT};
    border: 1px solid {BORDER}; border-radius: 8px;
    padding: 8px 18px; min-width: 70px;
}}
QMessageBox QPushButton:hover, QInputDialog QPushButton:hover {{
    background-color: {SOFT}; border-color: {PRIMARY}; color: {ON_SOFT};
}}

/* ================= STATUS BAR ================= */
QStatusBar {{
    background-color: {SURFACE}; color: {MUTED};
    border-top: 1px solid {BORDER};
}}
"""

_LEGACY_MAP = """
/* Halaman lama (.ui): petakan objectName legacy ke gaya baru */
QFrame#headerFrame, QFrame#frameFilterMengajar, QFrame#frameFormInput,
QFrame#frame_3, QFrame#cardProfil, QFrame#cardSystem, QFrame#cardQrContainer,
QFrame#cardMengajar, QFrame#cardTabelLaporan {{
    background-color: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px;
}}
QFrame#frameJadwal {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                stop:0 {PRIMARY}, stop:1 {PRIMARY_DEEP});
    border-radius: 12px; border: none;
}}
QFrame#frameJadwal QLabel {{ color: #FFFFFF; background: transparent; }}
#labelDashboard, #lblJudulPageKelas, #lblJudulMengajar,
#lblJudulLaporan, #lblJudulPerangkat, #lblJudulPengaturan {{
    font-size: 21px; font-weight: 700; color: {TEXT};
}}
"""



_LEGACY_MAP2 = """
/* Angka & caption kartu statistik Laporan */
#label_9, #label_11, #label_13 {{
    font-size: 24px; font-weight: 800; color: {PRIMARY};
}}
#label_8, #label_10, #label_12 {{
    font-size: 12px; color: {MUTED};
}}
"""


_LEGACY_MAP3 = """
/* Welcome Hero (di dalam kartu gradient) */
#heroTitle {{ font-size: 20px; font-weight: 800; color: #FFFFFF; }}
#heroSub {{ font-size: 13px; color: rgba(255,255,255,0.85); }}
#heroMeta {{ font-size: 12px; color: rgba(255,255,255,0.75); }}

/* Kartu statistik */
#statCaption {{
    font-size: 11px; font-weight: 800; letter-spacing: 0.6px;
    color: {MUTED};
}}
#statSupport {{ font-size: 12px; color: {MUTED}; }}
"""

_QSS_HALAMAN = """
/* ================= HALAMAN PERANGKAT ================= */
QFrame#deviceSummary {{
    background-color: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 12px;
}}
QLabel#deviceSummaryConnected, QLabel#deviceSummaryIdle, QLabel#deviceSummaryDisconnected {{
    font-size: 20px; font-weight: 800; color: {TEXT};
}}
QLabel#deviceSummaryConnected {{ color: {SUCCESS}; }}
QLabel#deviceSummaryIdle {{ color: {WARNING}; }}
QLabel#deviceSummaryDisconnected {{ color: {ERROR}; }}
QLabel#deviceSummaryCaption {{
    color: {MUTED}; font-size: 12px; font-weight: 700;
}}
QLabel#pageSubtitle {{
    color: {MUTED}; font-size: 13px; background: transparent;
}}
QFrame#deviceCard[statusTone="online"] {{ border-left: 4px solid {SUCCESS}; }}
QFrame#deviceCard[statusTone="idle"] {{ border-left: 4px solid {WARNING}; }}
QFrame#deviceCard[statusTone="disconnected"] {{ border-left: 4px solid {ERROR}; }}
QLabel#deviceName {{
    color: {TEXT}; font-size: 16px; font-weight: 800;
    background: transparent;
}}
QLabel#deviceStatus {{
    font-size: 12px; font-weight: 700; background: transparent;
}}
QLabel#deviceStatus[statusTone="online"] {{ color: {SUCCESS}; }}
QLabel#deviceStatus[statusTone="idle"] {{ color: {WARNING}; }}
QLabel#deviceStatus[statusTone="disconnected"] {{ color: {ERROR}; }}
QLabel#deviceMeta {{
    color: {MUTED}; font-size: 11px; background: transparent;
}}
QLabel#qrPlaceholder {{
    background-color: {SURFACE_ALT};
    border: 1px dashed {BORDER};
    border-radius: 10px;
    color: {MUTED};
    font-size: 13px;
    font-weight: 600;
}}
QFrame#cardQrContainer QLabel {{
    background: transparent;
}}
QFrame#deviceCard {{
    background-color: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 12px;
}}
QFrame#deviceCard:hover {{ border-color: {PRIMARY}; }}

/* ================= KARTU KELAS ================= */
QFrame#kelasCard {{
    background-color: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px;
}}
QFrame#kelasCard:hover {{ border-color: {PRIMARY}; }}
QFrame#kelasAccent {{ background-color: {PRIMARY}; border: none; }}
#kelasMapel {{ font-size: 16px; font-weight: 800; color: {TEXT}; background: transparent; }}
#kelasMeta {{ font-size: 12.5px; font-weight: 700; color: {PRIMARY}; background: transparent; }}
#kelasJadwal {{ font-size: 12px; color: {MUTED}; background: transparent; }}
#kelasEmpty {{ color: {MUTED}; font-size: 13px; font-style: italic; background: transparent; }}

/* Tombol hijau lembut (Impor siswa) */
QPushButton#btnSuccessSoft {{
    background-color: {SUCCESS_SOFT}; color: {SUCCESS};
    border: 1px solid rgba(34, 197, 94, 0.35); padding: 8px 14px;
}}
QPushButton#btnSuccessSoft:hover {{ background-color: rgba(34, 197, 94, 0.22); }}

/* ================= HALAMAN PENGATURAN (tema global, light/dark) ================= */
QWidget#pagePengaturan {{ background-color: {BG}; }}
#lblJudulPengaturan {{
    font-size: 24px; font-weight: 700; color: {TEXT};
}}
#lblSubjudulPengaturan {{
    color: {MUTED}; font-size: 13px; font-weight: 500;
    background: transparent; margin-top: -4px; margin-bottom: 4px;
}}
QFrame#cardProfil, QFrame#cardSystem {{
    background-color: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 12px;
}}
QFrame#cardProfil QLabel, QFrame#cardSystem QLabel {{
    color: {MUTED}; font-size: 12px; font-weight: 600;
    background: transparent; margin-bottom: 4px;
}}
QFrame#cardProfil QLabel#lblFotoProfilSetting {{
    background-color: {SOFT};
    border: 2px dashed {PRIMARY};
    border-radius: 40px;
    min-width: 80px; max-width: 80px;
    min-height: 80px; max-height: 80px;
    color: {ON_SOFT}; font-size: 11px; font-weight: 700;
    margin-bottom: 10px;
}}
QPushButton#btnGantiFoto {{
    background-color: transparent; color: {PRIMARY};
    border: 1px solid {PRIMARY}; border-radius: 8px;
    padding: 6px 16px; font-size: 12px; font-weight: 600;
}}
QPushButton#btnGantiFoto:hover {{ background-color: {SOFT}; }}
QPushButton#btnSimpanProfil {{
    background-color: {PRIMARY}; color: #FFFFFF;
    border-radius: 10px; padding: 11px 18px;
    font-size: 13px; font-weight: 700;
}}
QPushButton#btnSimpanProfil:hover {{ background-color: {PRIMARY_HOVER}; }}
QPushButton#btnSimpanProfil:pressed {{ background-color: {PRIMARY_DEEP}; }}
QPushButton#btnGantiPass, QPushButton#btnBackupData {{
    background-color: {SURFACE}; color: {TEXT};
    border: 1px solid {BORDER}; border-radius: 10px;
    padding: 11px 14px; font-size: 13px; font-weight: 600;
    text-align: left;
}}
QPushButton#btnGantiPass:hover, QPushButton#btnBackupData:hover {{
    background-color: {SURFACE_ALT}; border-color: {PRIMARY}; color: {ON_SOFT};
}}
QPushButton#btnResetApp {{
    background-color: {DANGER_SOFT}; color: {ERROR};
    border: 1px solid rgba(239, 68, 68, 0.35); border-radius: 10px;
    padding: 11px 14px; font-size: 13px; font-weight: 700;
    text-align: left;
}}
QPushButton#btnResetApp:hover {{
    background-color: rgba(239, 68, 68, 0.18); border-color: {ERROR}; color: {ERROR};
}}
QFrame#cardSystem QLabel#label_20 {{
    color: {MUTED}; font-size: 11px; margin-bottom: 0;
}}
QLineEdit#inputEditNama, QLineEdit#inputEditNIP, QLineEdit#inputEditMapel {{
    background-color: {SURFACE_INPUT};
    color: {TEXT}; border: 1px solid {BORDER}; border-radius: 10px;
    min-height: 38px; padding: 0 12px; font-size: 13px;
}}
QLineEdit#inputEditNIP {{
    background-color: {SURFACE_INPUT};
    color: {MUTED};
}}

/* ================= HALAMAN DASHBOARD & KELAS ================= */
QWidget#pageDashboard, QWidget#pageKelas, QWidget#pageMengajar,
QWidget#pageLaporan, QWidget#pagePerangkat {{ background-color: {BG}; }}
QStackedWidget {{ background-color: {BG}; }}
#lblJudulPageKelas {{ font-size: 21px; font-weight: 700; color: {TEXT}; }}
#inputCariKelas {{
    background-color: {SURFACE}; border: 1px solid {BORDER};
    border-radius: 12px; padding: 10px 16px; font-size: 14px;
}}
QPushButton#btnBuatKelas {{
    background-color: {PRIMARY}; color: #FFFFFF; border-radius: 12px;
    padding: 11px 22px; font-size: 13px; font-weight: 700;
}}
QPushButton#btnBuatKelas:hover {{ background-color: {PRIMARY_HOVER}; }}
QPushButton#btnBuatKelas:pressed {{ background-color: {PRIMARY_DEEP}; }}
#lblTotalKelas {{ color: {MUTED}; font-size: 12px; font-weight: 600; background: transparent; }}
#comboFilterSemester {{
    background-color: {SURFACE}; border: 1px solid {BORDER};
    border-radius: 10px; padding: 8px 14px;
}}
/* Kartu kelas dinamis + sampel legacy (.ui) */
QFrame#cardKelasSample {{
    background-color: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px;
}}
QFrame#bannerKelas {{ background-color: {SOFT}; border-top-left-radius: 12px; border-top-right-radius: 12px; }}
QFrame#bannerKelas QLabel {{ color: {ON_SOFT}; font-weight: 700; font-size: 13px; padding-left: 8px; background: transparent; }}
QLabel#lblNamaKelas {{ color: {TEXT}; font-size: 16px; font-weight: 800; background: transparent; }}
QLabel#lblJadwalKelas, QLabel#lblPengajarKelas {{ color: {MUTED}; font-size: 13px; background: transparent; }}

/* CTA hero dashboard */
QPushButton#btnMulaiKelas {{
    background-color: {PRIMARY}; color: #FFFFFF;
    border-radius: 24px; padding: 10px 28px;
    font-size: 14px; font-weight: 700;
}}
QPushButton#btnMulaiKelas:hover {{ background-color: {PRIMARY_HOVER}; }}
QPushButton#btnMulaiKelas:pressed {{ background-color: {PRIMARY_DEEP}; }}

/* ================= HALAMAN MENGAJAR / ABSENSI ================= */
#frameFilterMengajar QLabel {{ color: {MUTED}; font-weight: 700; font-size: 12px; background: transparent; }}
QPushButton#btnMulaiSesi {{
    background-color: {PRIMARY}; color: #FFFFFF; border-radius: 10px;
    padding: 11px 24px; font-weight: 700;
}}
QPushButton#btnMulaiSesi:hover {{ background-color: {PRIMARY_HOVER}; }}
QFrame#frameFormInput {{ border-left: 4px solid {PRIMARY}; }}
#frameFormInput QLabel {{ color: {MUTED}; font-size: 11px; font-weight: 700; background: transparent; }}
QPushButton#btnSimpanAbsensi {{
    background-color: {SUCCESS}; color: #FFFFFF; border-radius: 10px;
    padding: 12px 28px; font-weight: 800;
}}
QPushButton#btnSimpanAbsensi:hover {{ background-color: #059669; }}
#lblTotalHadir {{ color: {TEXT2}; font-size: 14px; font-weight: 700; background: transparent; }}
#lblSubJudulAbsen {{ color: {TEXT}; font-size: 16px; font-weight: 800; background: transparent; }}
QFrame#frame_2 {{ background: transparent; border: none; }}

/* ================= HALAMAN LAPORAN ================= */
QWidget#pageLaporan {{ background-color: {BG}; }}
QFrame#frame_3 {{
    background-color: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 12px;
}}
QFrame#lblAngkaStat1, QFrame#lblAngkaStat2, QFrame#lblAngkaStat3 {{
    background-color: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px;
}}
QFrame#lblAngkaStat1:hover, QFrame#lblAngkaStat2:hover, QFrame#lblAngkaStat3:hover {{
    border-color: {PRIMARY};
}}
QFrame#cardTabelLaporan {{
    background-color: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px;
}}
QWidget#pageLaporan QLabel#lblJudulLaporan {{
    font-size: 24px; font-weight: 700; color: {TEXT};
}}
QWidget#pageLaporan QLabel#label_6, QWidget#pageLaporan QLabel#label_7 {{
    color: {MUTED}; font-size: 12px; font-weight: 700;
}}
QFrame#cardTabelLaporan QTableWidget {{
    border: none; border-radius: 8px;
}}
QFrame#lblAngkaStat1 QLabel, QFrame#lblAngkaStat2 QLabel,
QFrame#lblAngkaStat3 QLabel {{ background: transparent; }}
QPushButton#btnTampilkan {{
    background-color: {PRIMARY}; color: #FFFFFF; border-radius: 10px;
    padding: 11px 22px; font-weight: 700;
}}
QPushButton#btnTampilkan:hover {{ background-color: {PRIMARY_HOVER}; }}
QPushButton#btnExportExcel {{
    background-color: rgba(22, 163, 74, 0.12); color: {SUCCESS};
    border: 1px solid rgba(22, 163, 74, 0.35); border-radius: 10px;
    padding: 10px 18px; font-weight: 700;
}}
QPushButton#btnExportExcel:hover {{ background-color: rgba(22, 163, 74, 0.22); }}
QPushButton#btnCetakPDF {{
    background-color: rgba(37, 99, 235, 0.10); color: {PRIMARY};
    border: 1px solid rgba(59, 130, 246, 0.35); border-radius: 10px;
    padding: 10px 18px; font-weight: 700;
}}
QPushButton#btnCetakPDF:hover {{ background-color: {SOFT}; }}
/* Aksen warna & angka statistik Laporan (biru/hijau/merah) */
QFrame#lblAngkaStat1 {{ border-left: 4px solid {PRIMARY}; }}
QFrame#lblAngkaStat2 {{ border-left: 4px solid {SUCCESS}; }}
QFrame#lblAngkaStat3 {{ border-left: 4px solid {ERROR}; }}
QFrame#lblAngkaStat1 QLabel#label_9,
QFrame#lblAngkaStat2 QLabel#label_11,
QFrame#lblAngkaStat3 QLabel#label_13 {{
    font-size: 26px; font-weight: 800;
}}
QFrame#lblAngkaStat1 QLabel#label_9 {{ color: {PRIMARY}; }}
QFrame#lblAngkaStat2 QLabel#label_11 {{ color: {SUCCESS}; }}
QFrame#lblAngkaStat3 QLabel#label_13 {{ color: {ERROR}; }}

/* ================= JADWAL: MONTH VIEW CALENDAR ================= */
QPushButton#dayCell {{
    background-color: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 10px;
    color: {TEXT};
    font-size: 12.5px;
    font-weight: 600;
    text-align: center;
    padding: 4px;
}}
QPushButton#dayCell:hover {{
    border-color: {PRIMARY}; color: {PRIMARY_HOVER};
}}
QPushButton#dayCellSelected {{
    background-color: {SOFT};
    border: 1px solid {PRIMARY};
    border-radius: 10px;
    color: {ON_SOFT};
    font-weight: 800;
    text-align: center;
    padding: 4px;
}}
/* Kartu agenda Jadwal: jam + mapel + konteks + aksi satu baris rapi */
QFrame#cardAgenda {{
    background-color: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 12px;
}}
QFrame#cardAgenda:hover {{ border-color: {PRIMARY}; }}
#cardAgenda QLabel {{
    color: {TEXT2}; background: transparent;
}}
#cardAgenda QLabel#scheduleSummaryValue {{
    color: {PRIMARY}; font-size: 14px; font-weight: 700;
    background: transparent;
}}
#cardAgenda QLabel#kelasMapel {{
    color: {TEXT}; font-size: 15px; font-weight: 800;
    background: transparent;
}}
#cardAgenda QLabel#kelasMeta {{
    color: {MUTED}; font-size: 12px; font-weight: 700;
    background: transparent;
}}
#cardAgenda QLabel#sectionCaption {{
    color: {MUTED}; font-size: 11px;
    background: transparent;
}}
QFrame#cardAgenda QPushButton#btnPrimary {{
    background-color: {PRIMARY}; color: #FFFFFF;
    border-radius: 9px; padding: 8px 16px; font-size: 12px; font-weight: 700;
}}
QFrame#cardAgenda QPushButton#btnPrimary:hover {{ background-color: {PRIMARY_HOVER}; }}
"""


def build_stylesheet(dark: bool | None = None) -> str:
    """Gabungkan seluruh stylesheet dengan palet aktif."""
    p = palette(dark)
    return (
        _QSS.format(**p)
        + _QSS_KOMPONEN.format(**p)
        + _LEGACY_MAP.format(**p)
        + _LEGACY_MAP2.format(**p)
        + _LEGACY_MAP3.format(**p)
        + _QSS_HALAMAN.format(**p)
    )


def apply(app: QApplication, dark: bool | None = None) -> None:
    """Terapkan tema lengkap (aman dipanggil ulang saat ganti mode)."""
    try:
        app.setStyle("Fusion")
    except Exception:
        pass
    app.setFont(QFont("Segoe UI", 10))
    if dark is not None:
        set_dark_flag(dark)
    app.setStyleSheet(build_stylesheet())


def set_dark(app: QApplication, dark: bool) -> None:
    """Ganti mode gelap/terang secara runtime."""
    set_dark_flag(dark)
    apply(app)


def toggle(app: QApplication) -> bool:
    """Balik mode; kembalikan status dark terbaru."""
    baru = not is_dark()
    set_dark(app, baru)
    return baru
