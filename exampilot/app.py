"""Application bootstrap."""
import logging
import sys

from PySide6.QtWidgets import QApplication

from . import APP_NAME, __version__, config
from .logging_setup import setup_logging
from .ui.main_window import MainWindow
from .ui.theme import STYLE, app_icon


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv if argv is None else argv
    setup_logging()
    log = logging.getLogger("exampilot")
    log.info("Starting %s %s", APP_NAME, __version__)
    app = QApplication.instance() or QApplication(argv)
    app.setApplicationName("ExamPilot")
    app.setWindowIcon(app_icon())
    app.setStyleSheet(STYLE)
    app.setQuitOnLastWindowClosed(False)
    window = MainWindow(config.load())
    window.show()
    if "--smoke-test" in argv:
        return smoke_test(app, window)
    if not window.confirm_use_notice():
        window.shutdown()
        return 0
    return app.exec()


def smoke_test(app: QApplication, window: MainWindow) -> int:
    """Start-up self check for packaged builds: window, history and OCR, then exit."""
    from PIL import Image, ImageDraw, ImageFont

    from . import ocr

    log = logging.getLogger("exampilot")
    app.processEvents()
    ok = window.isVisible() and window.history is not None
    if ocr.find_tesseract(window.settings.tesseract_path):
        image = Image.new("RGB", (700, 120), "white")
        ImageDraw.Draw(image).text((20, 30), "Smoke test passed", fill="black",
                                   font=ImageFont.load_default(40))
        try:
            ok = ok and "Smoke" in ocr.extract_text(image, window.settings.tesseract_path)
        except ocr.OCRError as exc:
            log.error("Smoke test OCR failed: %s", exc)
            ok = False
    else:
        log.warning("Smoke test: Tesseract not found, OCR skipped")
    log.info("Smoke test %s", "passed" if ok else "FAILED")
    window.shutdown()
    return 0 if ok else 1
