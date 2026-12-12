from pathlib import Path

import pytest
from PySide6.QtGui import QColor, QImage

from capture_lab import affinity
from capture_lab.window import LabWindow, describe, marker_fraction

ROOT = Path(__file__).resolve().parents[1]


def test_marker_detection():
    image = QImage(200, 100, QImage.Format.Format_RGB32)
    image.fill(QColor(255, 0, 255))
    assert "VISIBLE" in describe(marker_fraction(image)) and marker_fraction(image) == 1.0
    image.fill(QColor("black"))
    assert "NOT visible" in describe(marker_fraction(image))
    assert marker_fraction(QImage()) == 0.0


def test_unknown_mode_rejected():
    with pytest.raises(ValueError):
        affinity.set_affinity(0, 99)


def test_lab_window_opens_and_logs(qtbot):
    window = LabWindow()
    qtbot.addWidget(window)
    window.show()
    window._capture()
    assert "Self-capture" in window.log.toPlainText()


def test_assistant_never_changes_display_affinity():
    for path in (ROOT / "exampilot").rglob("*.py"):
        source = path.read_text(encoding="utf-8")
        assert "SetWindowDisplayAffinity" not in source, path
        assert "capture_lab" not in source.replace("ExamPilotCaptureLab", ""), path
