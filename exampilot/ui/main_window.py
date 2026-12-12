"""The compact floating assistant window."""
import io
import logging
import sqlite3
import sys

from PIL import Image
from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QAction, QImage, QKeySequence
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QMainWindow, QPlainTextEdit, QPushButton, QSystemTrayIcon,
    QVBoxLayout, QWidget, QMenu, QApplication, QFileDialog,
    QCheckBox, QComboBox, QMessageBox,
)

from .. import APP_NAME, classifier, config, ocr, secrets_store
from ..ai import client, prompts
from ..ai.runner import AsyncRunner
from ..history import History
from ..winapi.hotkey import GlobalHotkey
from . import workers
from .answer_view import AnswerView
from .history_dialog import HistoryDialog
from .security_dashboard import USE_NOTICE, SecurityDashboard
from .settings_dialog import SettingsDialog
from .theme import app_icon


class MainWindow(QMainWindow):
    def __init__(self, settings: config.Settings):
        super().__init__()
        self.settings = settings
        self._quitting = False
        self._ocr_worker = None
        self.setAcceptDrops(True)
        self.answer = None
        self._pending = None  # (request id, question, kind)
        self.runner = AsyncRunner(self)
        self.runner.finished.connect(self._on_answer)
        self.runner.failed.connect(self._on_ai_failed)
        try:
            self.history = History()
        except sqlite3.Error as exc:
            logging.getLogger(__name__).error("History unavailable: %s", exc)
            self.history = None
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(app_icon())
        self.resize(460, 700)
        self._build_ui()
        self._build_tray()
        self._build_shortcuts()
        self.hotkey = GlobalHotkey(self.show_and_raise)
        QApplication.instance().installNativeEventFilter(self.hotkey)
        self.hotkey.register(settings.global_hotkey)
        self.apply_always_on_top(settings.always_on_top)

    def _build_ui(self):
        central = QWidget()
        layout = QVBoxLayout(central)

        header = QHBoxLayout()
        title = QLabel(APP_NAME)
        title.setObjectName("title")
        self.pin_button = QPushButton("Pin")
        self.pin_button.setCheckable(True)
        self.pin_button.setToolTip("Keep the window above other windows")
        self.pin_button.setChecked(self.settings.always_on_top)
        self.pin_button.toggled.connect(self._on_pin)
        self.compact_button = QPushButton("Compact")
        self.compact_button.setCheckable(True)
        self.compact_button.toggled.connect(self.set_compact)
        header.addWidget(title)
        header.addStretch()
        self.menu_button = QPushButton("Menu")
        header.addWidget(self.menu_button)
        header.addWidget(self.pin_button)
        header.addWidget(self.compact_button)
        layout.addLayout(header)

        self.body = QWidget()
        self.body_layout = QVBoxLayout(self.body)
        self.body_layout.setContentsMargins(0, 0, 0, 0)
        imports = QHBoxLayout()
        self.open_button = QPushButton("Open image")
        self.open_button.clicked.connect(self.open_image)
        self.paste_button = QPushButton("Paste screenshot")
        self.paste_button.setToolTip("Use Win+Shift+S to copy a region, then paste it here")
        self.paste_button.clicked.connect(self.paste_image)
        imports.addWidget(self.open_button)
        imports.addWidget(self.paste_button)
        self.body_layout.addLayout(imports)
        self.body_layout.addWidget(QLabel("Question (editable)"))
        self.question_edit = QPlainTextEdit()
        self.question_edit.setAcceptDrops(False)  # let the window handle dropped images
        self.question_edit.setPlaceholderText("Type or paste a question, or import a screenshot")
        self.body_layout.addWidget(self.question_edit, 2)

        controls = QHBoxLayout()
        self.type_combo = QComboBox()
        self.type_combo.addItem("Auto detect", None)
        for kind, label in classifier.LABELS.items():
            self.type_combo.addItem(label, kind)
        self.type_combo.currentIndexChanged.connect(lambda _: self._update_detected())
        self.question_edit.textChanged.connect(self._update_detected)
        self.practice_check = QCheckBox("Practice mode")
        self.practice_check.setToolTip("Show a hint first; reveal the solution when you are ready")
        self.practice_check.setChecked(self.settings.practice_mode)
        self.practice_check.toggled.connect(self._on_practice_toggled)
        controls.addWidget(self.type_combo)
        controls.addWidget(self.practice_check)
        self.body_layout.addLayout(controls)
        self.detected_label = QLabel()
        self.detected_label.setObjectName("muted")
        self.body_layout.addWidget(self.detected_label)

        actions = QHBoxLayout()
        self.ask_button = QPushButton("Ask Gemini")
        self.ask_button.setObjectName("primary")
        self.ask_button.clicked.connect(self.ask)
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self.cancel_request)
        self.clear_button = QPushButton("Clear")
        self.clear_button.clicked.connect(self.clear)
        actions.addWidget(self.ask_button, 1)
        actions.addWidget(self.cancel_button)
        actions.addWidget(self.clear_button)
        self.body_layout.addLayout(actions)

        self.practice_row = QWidget()
        practice = QHBoxLayout(self.practice_row)
        practice.setContentsMargins(0, 0, 0, 0)
        self.guess_combo = QComboBox()
        self.reveal_button = QPushButton("Reveal solution")
        self.reveal_button.clicked.connect(self.reveal)
        practice.addWidget(self.guess_combo, 1)
        practice.addWidget(self.reveal_button)
        self.practice_row.hide()
        self.body_layout.addWidget(self.practice_row)

        self.answer_view = AnswerView()
        self.body_layout.addWidget(self.answer_view, 3)
        copies = QHBoxLayout()
        self.copy_button = QPushButton("Copy answer")
        self.copy_button.clicked.connect(self.copy_answer)
        self.copy_code_button = QPushButton("Copy code")
        self.copy_code_button.clicked.connect(self.copy_code)
        self.copy_button.setEnabled(False)
        self.copy_code_button.setEnabled(False)
        copies.addStretch()
        copies.addWidget(self.copy_button)
        copies.addWidget(self.copy_code_button)
        self.body_layout.addLayout(copies)
        layout.addWidget(self.body)
        layout.addStretch(0)
        self.setCentralWidget(central)
        self.statusBar().showMessage("Ready")

    def _build_tray(self):
        self.tray = QSystemTrayIcon(app_icon(), self)
        self.tray.setToolTip(APP_NAME)
        self.tray_menu = QMenu(self)
        self.tray_menu.addAction("Show", self.show_and_raise)
        self.tray_menu.addAction("Quit", self.quit_app)
        self.tray.setContextMenu(self.tray_menu)
        self.tray.activated.connect(self._on_tray_activated)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()

    def _build_shortcuts(self):
        handlers = {
            "open_image": ("Open image", self.open_image),
            "paste_image": ("Paste screenshot", self.paste_image),
            "ask": ("Ask Gemini", self.ask_button.click),
            "cancel": ("Cancel request", self.cancel_request),
            "clear": ("Clear", self.clear),
            "copy_answer": ("Copy answer", self.copy_answer),
            "history": ("History", self.open_history),
            "settings": ("Settings", self.open_settings),
            "security": ("Security dashboard", self.open_security),
            "compact": ("Compact mode", lambda: self.set_compact(self.body.isVisible())),
        }
        self.actions_by_name = {}
        for name, (text, handler) in handlers.items():
            action = QAction(text, self)
            action.triggered.connect(lambda _=False, run=handler: run())
            self.addAction(action)
            self.actions_by_name[name] = action
        self.apply_shortcuts()
        self.menu = QMenu(self)
        for name in ("history", "settings", "security"):
            self.menu.addAction(self.actions_by_name[name])
        self.menu.addSeparator()
        self.menu.addAction("Quit", self.quit_app)
        self.menu_button.setMenu(self.menu)

    def apply_shortcuts(self):
        for name, action in self.actions_by_name.items():
            action.setShortcut(QKeySequence(self.settings.shortcuts.get(name, "")))

    def open_history(self):
        if self.history is None:
            self.statusBar().showMessage("History is unavailable. See the log file.", 8000)
            return
        dialog = HistoryDialog(self.history, self)
        if dialog.exec() and dialog.selected:
            self.load_entry(dialog.selected)

    def load_entry(self, entry):
        self.cancel_request()
        self._reset_answer()
        self.question_edit.setPlainText(entry.question)
        self.show_answer(prompts.parse(entry.kind, entry.raw_answer), entry.question)

    def open_security(self):
        SecurityDashboard(self.settings, self.history, int(self.winId()), self).exec()

    def confirm_use_notice(self) -> bool:
        """Shown once; the app only continues if the user agrees."""
        if self.settings.accepted_use_notice:
            return True
        box = QMessageBox(self)
        box.setWindowTitle("Before you start")
        box.setText(USE_NOTICE)
        agree = box.addButton("I agree", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Quit", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is not agree:
            return False
        self.settings.accepted_use_notice = True
        config.save(self.settings)
        return True

    def open_settings(self):
        dialog = SettingsDialog(self.settings, self)
        if dialog.exec():
            self.apply_settings(dialog.result_settings)

    def apply_settings(self, settings: config.Settings):
        self.settings = settings
        config.save(settings)
        self.apply_shortcuts()
        if not self.hotkey.register(settings.global_hotkey) and settings.global_hotkey \
                and sys.platform == "win32":
            self.statusBar().showMessage("The global hotkey is in use by another program.", 8000)

    def _on_tray_activated(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger,
                      QSystemTrayIcon.ActivationReason.DoubleClick):
            self.show_and_raise()

    def show_and_raise(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _on_pin(self, checked: bool):
        self.settings.always_on_top = checked
        config.save(self.settings)
        self.apply_always_on_top(checked)

    def apply_always_on_top(self, enabled: bool):
        visible = self.isVisible()
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, enabled)
        if self.pin_button.isChecked() != enabled:
            self.pin_button.setChecked(enabled)
        if visible:
            self.show()

    def set_compact(self, compact: bool):
        if compact:
            self._full_size = self.size()
            self.body.hide()
            self.statusBar().hide()
            self.setMinimumHeight(0)
            self.resize(self.width(), self.minimumSizeHint().height())
        else:
            self.body.show()
            self.statusBar().show()
            self.resize(getattr(self, "_full_size", self.size()))
        if self.compact_button.isChecked() != compact:
            self.compact_button.setChecked(compact)

    # ---- asking Gemini ---------------------------------------------------------
    def current_kind(self) -> str:
        return self.type_combo.currentData() or classifier.classify(self.question_edit.toPlainText())

    def _update_detected(self):
        text = self.question_edit.toPlainText().strip()
        label = classifier.LABELS[self.current_kind()] if text else "-"
        self.detected_label.setText(f"Type: {label}")

    def _on_practice_toggled(self, checked: bool):
        self.settings.practice_mode = checked
        config.save(self.settings)

    def ask(self):
        question = self.question_edit.toPlainText().strip()
        if not question:
            self.statusBar().showMessage("Enter or import a question first.", 5000)
            return
        key, _ = secrets_store.get_api_key()
        if not key:
            self.statusBar().showMessage("No Gemini API key. Add one in Settings.", 8000)
            return
        kind = self.current_kind()
        prompt, schema = prompts.build(question, kind)
        self._reset_answer()
        request = client.generate(key, self.settings.model, prompts.SYSTEM, prompt, schema,
                                  self.settings.timeout_seconds)
        self._pending = (self.runner.submit(request), question, kind)
        self._set_busy(True)
        self.statusBar().showMessage("Waiting for Gemini...")

    def cancel_request(self):
        if self.runner.cancel():
            self._pending = None
            self._set_busy(False)
            self.statusBar().showMessage("Cancelled.", 4000)

    def _set_busy(self, busy: bool):
        self.ask_button.setEnabled(not busy)
        self.cancel_button.setEnabled(busy)

    def _on_answer(self, request_id: int, raw: str):
        if not self._pending or self._pending[0] != request_id:
            return
        _, question, kind = self._pending
        self._pending = None
        self._set_busy(False)
        self.show_answer(prompts.parse(kind, raw), question, self.practice_check.isChecked())
        self.statusBar().showMessage("Done. AI can be wrong, so verify the result.", 8000)
        self.record(question, self.answer)

    def record(self, question: str, answer: prompts.Answer):
        if not (self.settings.save_history and self.history):
            return
        try:
            self.history.add(answer.kind, self.settings.model, question, answer.raw)
        except sqlite3.Error as exc:
            logging.getLogger(__name__).error("Could not save history: %s", exc)
            self.statusBar().showMessage("Answer shown, but history could not be saved.", 8000)

    def _on_ai_failed(self, request_id: int, error: Exception):
        if not self._pending or self._pending[0] != request_id:
            return
        self._pending = None
        self._set_busy(False)
        message = str(error) if isinstance(error, client.AIError) else (
            "Unexpected error. See the log file for details.")
        if not isinstance(error, client.AIError):
            logging.getLogger(__name__).error("Request failed", exc_info=error)
        self.statusBar().showMessage(message, 15000)
        self.answer_view.show_markdown(f"**{message}**")

    def show_answer(self, answer: prompts.Answer, question: str, practice: bool = False):
        self.answer = answer
        options = classifier.parse_options(question)
        if not (practice and answer.structured):
            self._reveal_now("")
            return
        self.guess_combo.clear()
        if answer.kind == classifier.MCQ and options and answer.correct_options:
            self.guess_combo.addItem("Choose your answer...", None)
            for label, text in options:
                self.guess_combo.addItem(f"{label}. {text}", label)
            self.guess_combo.show()
        else:
            self.guess_combo.hide()
        self.practice_row.show()
        self.answer_view.show_markdown(f"## Hint\n\n{answer.hint or 'Try it yourself first.'}")

    def reveal(self):
        verdict = ""
        guess = self.guess_combo.currentData()
        if guess:
            right = guess in self.answer.correct_options
            verdict = f"**Your answer {guess} is {'correct' if right else 'not correct'}**"
            if len(self.answer.correct_options) > 1:
                verdict += " (this question has more than one correct option)"
        self._reveal_now(verdict)

    def _reveal_now(self, verdict: str):
        self.practice_row.hide()
        body = self.answer.to_markdown()
        self.answer_view.show_markdown(f"{verdict}\n\n{body}" if verdict else body)
        self.copy_button.setEnabled(True)
        self.copy_code_button.setEnabled(bool(self.answer.code))

    def _reset_answer(self):
        self.answer = None
        self.practice_row.hide()
        self.answer_view.clear()
        self.copy_button.setEnabled(False)
        self.copy_code_button.setEnabled(False)

    def clear(self):
        self.cancel_request()
        self.question_edit.clear()
        self._reset_answer()

    def copy_answer(self):
        if self.answer and self.copy_button.isEnabled():
            QApplication.clipboard().setText(self.answer.to_markdown())

    def copy_code(self):
        if self.answer and self.copy_code_button.isEnabled():
            QApplication.clipboard().setText(self.answer.code)

    # ---- image import and OCR -------------------------------------------------
    def open_image(self):
        patterns = " ".join(f"*{ext}" for ext in ocr.SUPPORTED)
        path, _ = QFileDialog.getOpenFileName(self, "Open image", "", f"Images ({patterns})")
        if path:
            self.import_path(path)

    def import_path(self, path: str):
        self._run_ocr(lambda: ocr.load_image(path))

    def paste_image(self):
        clipboard = QApplication.clipboard()
        mime = clipboard.mimeData()
        if mime.hasImage():
            image = clipboard.image()
            if not image.isNull():
                pil = qimage_to_pil(image)
                self._run_ocr(lambda: pil)
                return
        for url in mime.urls():
            if url.isLocalFile():
                self.import_path(url.toLocalFile())
                return
        self.statusBar().showMessage("The clipboard has no image.", 5000)

    def _run_ocr(self, load):
        if self._ocr_worker is not None:
            self.statusBar().showMessage("Still reading the previous image.", 4000)
            return
        path, language = self.settings.tesseract_path, self.settings.ocr_language
        self._ocr_worker = workers.Worker(lambda: ocr.extract_text(load(), path, language))
        self._ocr_worker.signals.done.connect(self._on_ocr_done)
        self._ocr_worker.signals.failed.connect(self._on_ocr_failed)
        self.statusBar().showMessage("Reading text from image...")
        workers.start(self._ocr_worker)

    def _on_ocr_done(self, text: str):
        self._ocr_worker = None
        self.question_edit.setPlainText(text)
        self.statusBar().showMessage("Text extracted. Check it before asking.", 8000)

    def _on_ocr_failed(self, error: Exception):
        self._ocr_worker = None
        self.statusBar().showMessage(str(error), 10000)

    def dragEnterEvent(self, event):
        if any(u.isLocalFile() for u in event.mimeData().urls()):
            event.acceptProposedAction()

    def dropEvent(self, event):
        for url in event.mimeData().urls():
            if url.isLocalFile():
                self.import_path(url.toLocalFile())
                event.acceptProposedAction()
                return

    def quit_app(self):
        self._quitting = True
        self.close()
        QApplication.quit()

    def closeEvent(self, event):
        if not self._quitting and self.settings.minimize_to_tray and self.tray.isVisible():
            event.ignore()
            self.hide()
            self.tray.showMessage(APP_NAME, "Still running in the system tray.")
            return
        self.shutdown()
        self.tray.hide()
        event.accept()
        if not self._quitting:
            QApplication.quit()

    def shutdown(self):
        """Release background resources."""
        self.runner.shutdown()
        self.hotkey.unregister()
        QApplication.instance().removeNativeEventFilter(self.hotkey)


def qimage_to_pil(image: QImage) -> Image.Image:
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    pil = Image.open(io.BytesIO(bytes(buffer.data())))
    pil.load()
    return pil
