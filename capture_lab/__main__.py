import sys

from PySide6.QtWidgets import QApplication

from capture_lab.window import LabWindow


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    window = LabWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
