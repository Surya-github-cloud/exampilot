import json

from PySide6.QtGui import QKeySequence

from exampilot import config, paths, secrets_store
from exampilot.history import History
from exampilot.ui.history_dialog import HistoryDialog
from exampilot.ui.main_window import MainWindow
from exampilot.ui.settings_dialog import SettingsDialog, validate_shortcuts
from exampilot.winapi import hotkey

RAW = json.dumps({"hint": "h", "answer": "Forty two", "explanation": "e"})


def test_history_crud_and_literal_search():
    history = History()
    first = history.add("general", "m", "100% sure_thing?", RAW)
    history.add("general", "m", "'; DROP TABLE history; --", RAW)
    assert history.count() == 2
    assert [e.id for e in history.search("%")] == [first]
    assert [e.id for e in history.search("_")] == [first]
    history.delete(first)
    assert history.count() == 1
    history.clear()
    assert history.count() == 0


def test_dialog_reopen_loads_into_window(qtbot):
    window = MainWindow(config.Settings())
    qtbot.addWidget(window)
    window.history.add("general", "m", "Meaning of life?", RAW)
    dialog = HistoryDialog(window.history)
    qtbot.addWidget(dialog)
    dialog.list.setCurrentRow(0)
    dialog.reopen()
    window.load_entry(dialog.selected)
    assert "Forty two" in window.answer_view.toPlainText()
    window.shutdown()


def test_history_can_be_switched_off(qtbot):
    from exampilot.ai import prompts

    window = MainWindow(config.Settings(save_history=False))
    qtbot.addWidget(window)
    window.record("q", prompts.parse("general", RAW))
    assert window.history.count() == 0
    window.shutdown()


def test_shortcut_validation():
    ok = dict(config.DEFAULT_SHORTCUTS)
    assert validate_shortcuts(ok, "Ctrl+Alt+E") == ""
    assert "both" in validate_shortcuts(ok | {"clear": "Ctrl+O"}, "")
    assert "global" in validate_shortcuts(ok, "E")
    assert "duplicates" in validate_shortcuts(ok, "Ctrl+O")
    assert hotkey.parse("Ctrl+Alt+E") == (3, ord("E"))
    assert hotkey.parse("Alt+F4") == (1, 0x73)
    assert hotkey.parse("Shift+A") is None


def test_settings_dialog_saves_key_outside_settings_file(qtbot):
    window = MainWindow(config.Settings())
    qtbot.addWidget(window)
    dialog = SettingsDialog(window.settings)
    qtbot.addWidget(dialog)
    dialog.key_edit.setText("test-key-secret-123")
    dialog.shortcut_edits["ask"].setKeySequence(QKeySequence("F5"))
    dialog.apply()
    window.apply_settings(dialog.result_settings)
    assert window.actions_by_name["ask"].shortcut().toString() == "F5"
    assert secrets_store.get_api_key()[0] == "test-key-secret-123"
    assert "test-key-secret-123" not in paths.config_file().read_text()
    window.shutdown()
