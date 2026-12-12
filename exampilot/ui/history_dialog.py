"""Search, reopen and delete past questions."""
from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPushButton,
    QVBoxLayout,
)

from ..ai import prompts
from ..classifier import LABELS
from ..history import History
from .answer_view import AnswerView


class HistoryDialog(QDialog):
    def __init__(self, history: History, parent=None):
        super().__init__(parent)
        self.history = history
        self.selected = None  # entry the user chose to reopen
        self.setWindowTitle("Question history")
        self.resize(560, 600)
        layout = QVBoxLayout(self)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Search questions")
        self.search_edit.textChanged.connect(self.refresh)
        self.list = QListWidget()
        self.list.currentItemChanged.connect(self._preview)
        self.list.itemDoubleClicked.connect(lambda _: self.reopen())
        self.preview = AnswerView()
        buttons = QHBoxLayout()
        self.open_button = QPushButton("Reopen")
        self.open_button.clicked.connect(self.reopen)
        self.delete_button = QPushButton("Delete")
        self.delete_button.clicked.connect(self.delete_current)
        clear = QPushButton("Clear all")
        clear.clicked.connect(self.confirm_clear)
        buttons.addWidget(self.open_button)
        buttons.addWidget(self.delete_button)
        buttons.addStretch()
        buttons.addWidget(clear)
        layout.addWidget(self.search_edit)
        layout.addWidget(self.list, 1)
        layout.addWidget(self.preview, 2)
        layout.addLayout(buttons)
        self.refresh()

    def refresh(self, *_):
        self.list.clear()
        self.preview.clear()
        for entry in self.history.search(self.search_edit.text()):
            when = datetime.fromisoformat(entry.created_at).astimezone().strftime("%d %b %H:%M")
            first = entry.question.splitlines()[0][:70]
            item = QListWidgetItem(f"{when}  [{LABELS.get(entry.kind, entry.kind)}]  {first}")
            item.setData(Qt.ItemDataRole.UserRole, entry)
            self.list.addItem(item)
        self._update_buttons()

    def _entry(self):
        item = self.list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def _update_buttons(self):
        for button in (self.open_button, self.delete_button):
            button.setEnabled(self._entry() is not None)

    def _preview(self, *_):
        entry = self._entry()
        if entry:
            answer = prompts.parse(entry.kind, entry.raw_answer)
            self.preview.show_markdown(answer.to_markdown())
        self._update_buttons()

    def reopen(self):
        self.selected = self._entry()
        if self.selected:
            self.accept()

    def delete_current(self):
        entry = self._entry()
        if entry:
            self.history.delete(entry.id)
            self.refresh()

    def confirm_clear(self):
        if QMessageBox.question(self, "Clear history", "Delete all saved questions?") \
                == QMessageBox.StandardButton.Yes:
            self.history.clear()
            self.refresh()
