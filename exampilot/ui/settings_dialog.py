"""Settings, API key management and shortcut editing."""
import copy

from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout,
    QKeySequenceEdit, QLabel, QLineEdit, QMessageBox, QPushButton, QSpinBox, QTabWidget, QVBoxLayout,
    QWidget,
)

from .. import config, ocr, secrets_store
from ..winapi import hotkey

SHORTCUT_LABELS = {
    "open_image": "Open image", "paste_image": "Paste screenshot", "ask": "Ask Gemini",
    "cancel": "Cancel request", "clear": "Clear", "copy_answer": "Copy answer",
    "history": "History", "settings": "Settings", "compact": "Compact mode",
}


def validate_shortcuts(shortcuts: dict, global_hotkey: str) -> str:
    """Return a problem description, or '' if the shortcuts are usable."""
    seen = {}
    for name, sequence in shortcuts.items():
        if not sequence:
            continue
        key = QKeySequence(sequence).toString()
        if key in seen:
            return f"{key} is assigned to both {seen[key]} and {SHORTCUT_LABELS[name]}."
        seen[key] = SHORTCUT_LABELS[name]
    if global_hotkey:
        if not hotkey.parse(global_hotkey):
            return "The global hotkey needs Ctrl or Alt plus a letter, digit or F1-F12."
        if QKeySequence(global_hotkey).toString() in seen:
            return "The global hotkey duplicates an in-app shortcut."
    return ""


class SettingsDialog(QDialog):
    def __init__(self, settings: config.Settings, parent=None):
        super().__init__(parent)
        self.result_settings = copy.deepcopy(settings)
        self.setWindowTitle("Settings")
        self.resize(500, 460)
        layout = QVBoxLayout(self)
        tabs = QTabWidget()
        tabs.addTab(self._ai_tab(settings), "Gemini")
        tabs.addTab(self._general_tab(settings), "General")
        tabs.addTab(self._shortcut_tab(settings), "Shortcuts")
        layout.addWidget(tabs)
        self.error_label = QLabel()
        self.error_label.setWordWrap(True)
        layout.addWidget(self.error_label)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save
                                   | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.apply)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _ai_tab(self, settings):
        tab = QWidget()
        form = QFormLayout(tab)
        self.key_edit = QLineEdit()
        self.key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.key_edit.setPlaceholderText("Paste a new key to replace the stored one")
        self.key_status = QLabel()
        remove = QPushButton("Remove stored key")
        remove.clicked.connect(self.remove_key)
        self.model_edit = QLineEdit(settings.model)
        self.timeout_spin = QSpinBox()
        self.timeout_spin.setRange(10, 600)
        self.timeout_spin.setSuffix(" s")
        self.timeout_spin.setValue(settings.timeout_seconds)
        form.addRow("API key", self.key_edit)
        form.addRow("", self.key_status)
        form.addRow("", remove)
        form.addRow("Model", self.model_edit)
        form.addRow("Timeout", self.timeout_spin)
        self._update_key_status()
        return tab

    def _general_tab(self, settings):
        tab = QWidget()
        form = QFormLayout(tab)
        path_row = QHBoxLayout()
        self.tesseract_edit = QLineEdit(settings.tesseract_path)
        self.tesseract_edit.setPlaceholderText(ocr.find_tesseract() or "Not found - choose file")
        browse = QPushButton("Browse")
        browse.clicked.connect(self._browse)
        path_row.addWidget(self.tesseract_edit)
        path_row.addWidget(browse)
        self.language_edit = QLineEdit(settings.ocr_language)
        self.history_check = QCheckBox("Save question history on this PC")
        self.history_check.setChecked(settings.save_history)
        self.tray_check = QCheckBox("Closing the window keeps the app in the tray")
        self.tray_check.setChecked(settings.minimize_to_tray)
        form.addRow("Tesseract", path_row)
        form.addRow("OCR language", self.language_edit)
        form.addRow(self.history_check)
        form.addRow(self.tray_check)
        return tab

    def _shortcut_tab(self, settings):
        tab = QWidget()
        form = QFormLayout(tab)
        self.shortcut_edits = {}
        for name, label in SHORTCUT_LABELS.items():
            edit = QKeySequenceEdit(QKeySequence(settings.shortcuts.get(name, "")))
            edit.setMaximumSequenceLength(1)
            edit.setClearButtonEnabled(True)
            self.shortcut_edits[name] = edit
            form.addRow(label, edit)
        self.hotkey_edit = QKeySequenceEdit(QKeySequence(settings.global_hotkey))
        self.hotkey_edit.setMaximumSequenceLength(1)
        self.hotkey_edit.setClearButtonEnabled(True)
        form.addRow("Show window (global)", self.hotkey_edit)
        reset = QPushButton("Restore defaults")
        reset.clicked.connect(self.restore_shortcuts)
        form.addRow("", reset)
        return tab

    def restore_shortcuts(self):
        for name, edit in self.shortcut_edits.items():
            edit.setKeySequence(QKeySequence(config.DEFAULT_SHORTCUTS[name]))
        self.hotkey_edit.setKeySequence(QKeySequence(config.Settings().global_hotkey))

    def _browse(self):
        path, _ = QFileDialog.getOpenFileName(self, "Locate tesseract.exe")
        if path:
            self.tesseract_edit.setText(path)

    def _update_key_status(self):
        _, source = secrets_store.get_api_key()
        self.key_status.setText(f"Key loaded from: {source}" if source else "No key configured")

    def remove_key(self):
        secrets_store.delete_api_key()
        self._update_key_status()

    def apply(self):
        shortcuts = {n: e.keySequence().toString() for n, e in self.shortcut_edits.items()}
        global_hotkey = self.hotkey_edit.keySequence().toString()
        problem = validate_shortcuts(shortcuts, global_hotkey)
        model = self.model_edit.text().strip()
        if not problem and not model:
            problem = "Model name cannot be empty."
        if problem:
            self.error_label.setText(problem)
            return
        new_key = self.key_edit.text().strip()
        if new_key:
            if secrets_store.set_api_key(new_key) == "session":
                QMessageBox.warning(self, "Key not saved",
                                    "No credential store is available, so the key will be "
                                    "kept only until you quit.")
            self.key_edit.clear()
        s = self.result_settings
        s.model, s.timeout_seconds = model, self.timeout_spin.value()
        s.tesseract_path = self.tesseract_edit.text().strip()
        s.ocr_language = self.language_edit.text().strip() or "eng"
        s.save_history = self.history_check.isChecked()
        s.minimize_to_tray = self.tray_check.isChecked()
        s.shortcuts, s.global_hotkey = shortcuts, global_hotkey
        self.accept()
