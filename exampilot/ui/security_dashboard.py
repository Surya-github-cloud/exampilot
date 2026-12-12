"""Plain-language view of what the app stores, sends and exposes."""
from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QDialog, QFormLayout, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout,
)

from .. import config, paths, secrets_store
from ..history import History
from ..winapi.capture_status import window_capture_status

USE_NOTICE = (
    "ExamPilot AI is for practice, study, mock tests, and assessments whose rules allow AI "
    "assistance. Do not use it in an exam, interview or proctored test that forbids it. "
    "AI answers can be wrong.\n\n"
    "Questions you ask are sent to Google's Gemini API. Images are read on this PC and are "
    "not uploaded. Do not submit personal or confidential material."
)


def security_report(settings: config.Settings, history: History | None, hwnd: int) -> dict:
    _, source = secrets_store.get_api_key()
    if history is None:
        saved = "Unavailable"
    else:
        state = "on" if settings.save_history else "off"
        saved = f"{history.count()} saved question(s); saving is {state}"
    return {
        "API key": f"Loaded from {source}" if source else "Not configured",
        "Credential store": "Available" if secrets_store.backend_available() else "Unavailable",
        "History": saved,
        "Data folder": str(paths.data_dir()),
        "Sent over the network": "Question text, to Google's Gemini API, only when you ask",
        "Images": "Processed locally by Tesseract; never saved or uploaded",
        "Logs": "Errors and events; API keys are redacted, questions are not logged",
        "Screen capture": window_capture_status(hwnd),
    }


class SecurityDashboard(QDialog):
    def __init__(self, settings: config.Settings, history: History | None, hwnd: int,
                 parent=None):
        super().__init__(parent)
        self.settings, self.history, self.hwnd = settings, history, hwnd
        self.setWindowTitle("Security dashboard")
        self.resize(540, 520)
        layout = QVBoxLayout(self)
        notice = QLabel(USE_NOTICE)
        notice.setWordWrap(True)
        layout.addWidget(notice)
        form = QFormLayout()
        self.values = {}
        for name, value in security_report(settings, history, hwnd).items():
            label = QLabel(value)
            label.setWordWrap(True)
            self.values[name] = label
            form.addRow(f"{name}:", label)
        layout.addLayout(form)
        layout.addStretch()
        buttons = QHBoxLayout()
        for text, handler in (("Delete API key", self.delete_key),
                              ("Clear history", self.clear_history),
                              ("Open data folder", self.open_folder)):
            button = QPushButton(text)
            button.clicked.connect(handler)
            buttons.addWidget(button)
        layout.addLayout(buttons)

    def refresh(self):
        for name, value in security_report(self.settings, self.history, self.hwnd).items():
            self.values[name].setText(value)

    def _confirm(self, text: str) -> bool:
        return QMessageBox.question(self, "Confirm", text) == QMessageBox.StandardButton.Yes

    def delete_key(self):
        if self._confirm("Delete the stored Gemini API key?"):
            secrets_store.delete_api_key()
            self.refresh()

    def clear_history(self):
        if self.history and self._confirm("Delete all saved questions?"):
            self.history.clear()
            self.refresh()

    def open_folder(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(paths.data_dir())))
