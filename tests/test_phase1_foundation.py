import logging

from exampilot import config, paths
from exampilot.logging_setup import redact, setup_logging
from exampilot.ui.main_window import MainWindow


def test_settings_roundtrip_and_bad_values():
    settings = config.load()
    settings.model = "custom-model"
    settings.shortcuts["ask"] = "F5"
    config.save(settings)
    loaded = config.load()
    assert (loaded.model, loaded.shortcuts["ask"]) == ("custom-model", "F5")
    paths.config_file().write_text('{"timeout_seconds": "soon", "model": 3}', encoding="utf-8")
    assert config.load().model == config.DEFAULT_MODEL
    paths.config_file().write_text("not json", encoding="utf-8")
    assert config.load() == config.Settings()


def test_keys_are_redacted_even_inside_tracebacks():
    secret = "AIza" + "x" * 35
    assert secret not in redact(f"url?key={secret}")
    setup_logging()
    try:
        raise RuntimeError(secret)
    except RuntimeError:
        logging.getLogger("t").exception("failed")
    for handler in logging.getLogger().handlers:
        handler.flush()
    assert secret not in paths.log_file().read_text(encoding="utf-8")


def test_window_compact_and_pin(qtbot):
    window = MainWindow(config.Settings())
    qtbot.addWidget(window)
    window.show()
    window.set_compact(True)
    assert not window.body.isVisible()
    window.set_compact(False)
    assert window.body.isVisible()
    window.pin_button.setChecked(False)
    assert config.load().always_on_top is False
