import pytest
from PIL import Image, ImageDraw, ImageFont
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

from exampilot import config, ocr
from exampilot.ui.main_window import MainWindow

needs_tesseract = pytest.mark.skipif(not ocr.find_tesseract(), reason="Tesseract not installed")


def render(text, dark=False):
    background, foreground = ("#101010", "#eeeeee") if dark else ("white", "black")
    image = Image.new("RGB", (900, 220), background)
    ImageDraw.Draw(image).multiline_text(
        (30, 30), text, fill=foreground, font=ImageFont.load_default(36), spacing=14
    )
    return image


@needs_tesseract
@pytest.mark.parametrize("dark", [False, True])
def test_reads_light_and_dark_screenshots(dark):
    text = ocr.extract_text(render("Which data structure uses FIFO order?\nQueue or Stack", dark))
    assert "FIFO" in text and "Queue" in text


@needs_tesseract
def test_blank_image_reports_no_text():
    with pytest.raises(ocr.OCRError, match="No text"):
        ocr.extract_text(Image.new("RGB", (300, 100), "white"))


def test_bad_inputs_give_friendly_errors(tmp_path):
    with pytest.raises(ocr.OCRError, match="Unsupported"):
        ocr.load_image(tmp_path / "a.txt")
    broken = tmp_path / "broken.png"
    broken.write_bytes(b"nope")
    with pytest.raises(ocr.OCRError, match="Could not open"):
        ocr.load_image(broken)
    with pytest.raises(ocr.OCRError, match="not found"):
        ocr.extract_text(Image.new("RGB", (10, 10)), tesseract_path=str(tmp_path / "missing"))


@needs_tesseract
def test_file_import_fills_editor(qtbot, tmp_path):
    path = tmp_path / "q.png"
    render("What is a binary search tree?").save(path)
    window = MainWindow(config.Settings())
    qtbot.addWidget(window)
    window.import_path(str(path))
    qtbot.waitUntil(lambda: "binary" in window.question_edit.toPlainText(), timeout=20000)


def test_clipboard_without_image_is_handled(qtbot):
    window = MainWindow(config.Settings())
    qtbot.addWidget(window)
    QApplication.clipboard().setText("just text")
    window.paste_image()
    assert "no image" in window.statusBar().currentMessage()


@needs_tesseract
def test_clipboard_image_import(qtbot, tmp_path):
    path = tmp_path / "q.png"
    render("Explain dynamic programming").save(path)
    window = MainWindow(config.Settings())
    qtbot.addWidget(window)
    QApplication.clipboard().setImage(QImage(str(path)))
    window.paste_image()
    qtbot.waitUntil(lambda: "dynamic" in window.question_edit.toPlainText(), timeout=20000)
