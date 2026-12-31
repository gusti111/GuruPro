"""
Toast notification system -- pengganti popup QMessageBox untuk feedback
sukses/info non-blocking. Error & konfirmasi destruktif tetap memakai dialog.

Pemakaian dari window mana pun:
    from ui.toast import toast
    toast(self, "Absensi berhasil disimpan", "success")
"""

from PySide6.QtCore import (QEasingCurve, QPropertyAnimation, Qt, QTimer)
from PySide6.QtWidgets import QGraphicsOpacityEffect, QHBoxLayout, QLabel, QWidget

from ui.icons import pixmap as _icon_pixmap

_STYLE = """
QWidget#toastCard {{
    background-color: {bg};
    border-radius: 10px;
}}
QLabel#toastText {{
    background: transparent;
    color: #FFFFFF;
    font-size: 13px;
    font-weight: 600;
}}
"""

_KIND_COLOR = {"success": "#16A34A", "info": "#0284C7",
               "warning": "#D97706", "error": "#DC2626"}
_KIND_ICON = {"success": "check-circle", "info": "activity",
              "warning": "alert-triangle", "error": "x-circle"}


def toast(parent: QWidget, pesan: str, kind: str = "success",
          durasi_ms: int = 2600) -> None:
    """Tampilkan toast di kanan-atas `parent`, fade-in/out halus, auto-hilang."""
    kind = kind if kind in _KIND_COLOR else "info"
    warna = _KIND_COLOR[kind]

    card = QWidget(parent)
    card.setObjectName("toastCard")
    card.setStyleSheet(_STYLE.format(bg=warna))
    card.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    row = QHBoxLayout(card)
    row.setContentsMargins(14, 0, 18, 0)
    row.setSpacing(10)

    ic = QLabel(card)
    ic.setPixmap(_icon_pixmap(_KIND_ICON.get(kind, "activity"), "#FFFFFF", 18))
    ic.setFixedSize(18, 18)
    row.addWidget(ic)

    lbl = QLabel(pesan, card)
    lbl.setObjectName("toastText")
    row.addWidget(lbl)

    card.adjustSize()

    margin = 20
    x = max(margin, parent.width() - card.width() - margin)
    y = margin + 8

    effect = QGraphicsOpacityEffect(card)
    effect.setOpacity(0.0)
    card.setGraphicsEffect(effect)

    card.show()
    card.raise_()
    card.move(x, y)

    anim_in = QPropertyAnimation(effect, b"opacity", card)
    anim_in.setDuration(180)
    anim_in.setStartValue(0.0)
    anim_in.setEndValue(1.0)
    anim_in.setEasingCurve(QEasingCurve.Type.OutCubic)
    anim_in.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)

    def _fade_out():
        anim_out = QPropertyAnimation(effect, b"opacity", card)
        anim_out.setDuration(220)
        anim_out.setStartValue(1.0)
        anim_out.setEndValue(0.0)
        anim_out.setEasingCurve(QEasingCurve.Type.InQuad)
        anim_out.finished.connect(card.deleteLater)
        anim_out.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)

    QTimer.singleShot(durasi_ms, _fade_out)

