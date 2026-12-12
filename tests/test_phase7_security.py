from PySide6.QtWidgets import QMessageBox

from exampilot import app, config, secrets_store
from exampilot.history import History
from exampilot.ui.security_dashboard import SecurityDashboard, security_report


def test_report_never_contains_the_key():
    secrets_store.set_api_key("test-key-secret-999")
    report = security_report(config.Settings(), History(), 0)
    assert "credential store" in report["API key"]
    assert "test-key-secret-999" not in str(report)


def test_dashboard_actions(qtbot, monkeypatch):
    secrets_store.set_api_key("test-key-secret-999")
    history = History()
    history.add("general", "m", "q", "a")
    dashboard = SecurityDashboard(config.Settings(), history, 0)
    qtbot.addWidget(dashboard)
    monkeypatch.setattr(QMessageBox, "question",
                        lambda *a: QMessageBox.StandardButton.No)
    dashboard.clear_history()
    assert history.count() == 1
    monkeypatch.setattr(QMessageBox, "question",
                        lambda *a: QMessageBox.StandardButton.Yes)
    dashboard.clear_history()
    dashboard.delete_key()
    assert history.count() == 0 and secrets_store.get_api_key() == ("", "")
    assert dashboard.values["API key"].text() == "Not configured"


def test_smoke_start():
    assert app.main(["exampilot", "--smoke-test"]) == 0
