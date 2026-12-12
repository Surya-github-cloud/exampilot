"""Dark theme and the application icon (drawn in code, no binary assets)."""
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap

STYLE = """
QWidget { background:#14171f; color:#e8eaf0; font-family:"Segoe UI",sans-serif; font-size:10pt; }
QPlainTextEdit, QTextBrowser, QLineEdit, QListWidget, QComboBox, QSpinBox, QKeySequenceEdit {
  background:#1c202b; border:1px solid #2c3243; border-radius:8px; padding:6px;
  selection-background-color:#3d5afe; }
QPushButton { background:#262c3b; border:1px solid #343b50; border-radius:8px; padding:6px 12px; }
QPushButton:hover { background:#2f3649; }
QPushButton:disabled { color:#6b7185; }
QPushButton#primary { background:#3d5afe; border-color:#3d5afe; color:white; font-weight:600; }
QPushButton#primary:disabled { background:#2a3363; color:#8d93ad; }
QLabel#title { font-size:13pt; font-weight:700; }
QLabel#muted { color:#9aa1b5; }
QTabBar::tab { padding:6px 14px; background:#1c202b; }
QTabBar::tab:selected { background:#2f3649; }
"""


def app_icon() -> QIcon:
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#3d5afe"))
    painter.drawRoundedRect(QRectF(2, 2, 60, 60), 16, 16)
    painter.setPen(QColor("white"))
    font = QFont("Segoe UI")
    font.setPixelSize(30)
    font.setBold(True)
    painter.setFont(font)
    painter.drawText(QRectF(0, 0, 64, 64), Qt.AlignmentFlag.AlignCenter, "EP")
    painter.end()
    return QIcon(pixmap)
