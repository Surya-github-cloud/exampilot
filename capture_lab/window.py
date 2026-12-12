"""A clearly labelled demo window for studying how capture tools see display affinity."""
import platform

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import (
    QApplication, QComboBox, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget,
)

from . import affinity

MARKER = QColor(255, 0, 255)


def marker_fraction(image: QImage) -> float:
    """Share of sampled pixels that match the marker colour."""
    if image.isNull() or not image.width() or not image.height():
        return 0.0
    hits = total = 0
    for x in range(0, image.width(), max(1, image.width() // 40)):
        for y in range(0, image.height(), max(1, image.height() // 20)):
            c = image.pixelColor(x, y)
            total += 1
            hits += c.red() > 235 and c.green() < 20 and c.blue() > 235
    return hits / total


def describe(fraction: float) -> str:
    if fraction >= 0.9:
        return "marker VISIBLE in the capture"
    if fraction <= 0.1:
        return "marker NOT visible in the capture"
    return "inconclusive (window partly covered or scaled)"


class LabWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Capture Compatibility Lab - demonstration window")
        self.resize(560, 560)
        layout = QVBoxLayout(self)
        intro = QLabel(
            "This window holds no real data. Pick a mode, then try Snipping Tool, a screen "
            "recorder or a meeting app's screen share and note what each one shows."
        )
        intro.setWordWrap(True)
        self.marker = QLabel("DEMO CONTENT - harmless test marker")
        self.marker.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.marker.setFixedHeight(120)
        self.marker.setStyleSheet(
            f"background:{MARKER.name()}; color:black; font-size:16px; font-weight:bold;")
        self.mode_combo = QComboBox()
        for value, (name, text) in affinity.MODES.items():
            self.mode_combo.addItem(f"{name} - {text}", value)
        self.apply_button = QPushButton("Apply mode to this demo window")
        self.apply_button.clicked.connect(self.apply_mode)
        self.state_label = QLabel()
        self.state_label.setWordWrap(True)
        self.test_button = QPushButton("Run self-capture test (GDI screen grab)")
        self.test_button.clicked.connect(self.run_capture_test)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        for widget in (intro, self.marker, self.mode_combo, self.apply_button,
                       self.state_label, self.test_button, self.log):
            layout.addWidget(widget)
        self.note(f"System: {platform.platform()}; Windows build "
                  f"{affinity.windows_build() or 'n/a'}")
        if not affinity.is_windows():
            self.apply_button.setEnabled(False)
        self.refresh_state()

    def note(self, text: str):
        self.log.appendPlainText(text)

    def current_mode(self) -> int | None:
        return affinity.get_affinity(int(self.winId()))

    def refresh_state(self):
        mode = self.current_mode()
        name = affinity.MODES.get(mode, ("unavailable", ""))[0]
        self.state_label.setText(f"Mode reported by Windows: {name}")

    def apply_mode(self):
        mode = self.mode_combo.currentData()
        ok, message = affinity.set_affinity(int(self.winId()), mode)
        self.note(f"Set {affinity.MODES[mode][0]}: {message}")
        self.refresh_state()
        return ok

    def run_capture_test(self):
        self.raise_()
        self.activateWindow()
        QTimer.singleShot(400, self._capture)

    def _capture(self):
        screen = self.screen() or QApplication.primaryScreen()
        origin = self.marker.mapToGlobal(self.marker.rect().topLeft()) - screen.geometry().topLeft()
        shot = screen.grabWindow(0, origin.x(), origin.y(), self.marker.width(),
                                 self.marker.height()).toImage()
        fraction = marker_fraction(shot)
        name = affinity.MODES.get(self.current_mode(), ("unknown mode", ""))[0]
        self.note(f"Self-capture under {name}: {describe(fraction)} ({fraction:.0%}). "
                  "This tests one capture method only.")

    def closeEvent(self, event):
        if affinity.is_windows():
            affinity.set_affinity(int(self.winId()), affinity.WDA_NONE)
        event.accept()
