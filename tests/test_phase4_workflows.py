import json

import pytest

from exampilot import config, secrets_store
from exampilot.ai import client, prompts
from exampilot.classifier import CODING, GENERAL, MCQ, classify, parse_options
from exampilot.ui.main_window import MainWindow

MCQ_Q = "Which structure is FIFO?\nA) Stack\nB) Queue\nC) Tree\nD) Graph"


@pytest.mark.parametrize("text,kind", [
    (MCQ_Q, MCQ),
    ("What is 2+2?\n(1) 3\n(2) 4", MCQ),
    ("Which of the following is immutable in Python?", MCQ),
    ("Given an array of integers nums, return the indices of two numbers.", CODING),
    ("Write a function to reverse a linked list.", CODING),
    ("Two Sum\nExample 1:\nInput: [1]\nConstraints:\n1 <= n <= 10", CODING),
    ("Explain the difference between a process and a thread.", GENERAL),
    ("Tell me about yourself.\n1. education\n2. projects", GENERAL),
])
def test_classification(text, kind):
    assert classify(text) == kind


def test_option_parsing_needs_a_sequence():
    assert [label for label, _ in parse_options(MCQ_Q)] == list("ABCD")
    assert parse_options("A. Turing was a mathematician.") == []


def test_coding_answer_rendering_and_syntax_check():
    data = dict(hint="h", approach="a", code="def f(:\n  pass", explanation="e",
                time_complexity="O(n)", space_complexity="O(1)", edge_cases=["empty"])
    answer = prompts.parse(CODING, json.dumps(data))
    text = answer.to_markdown()
    assert "syntax error" in text and "O(n)" in text and "empty" in text
    data["code"] = "def f():\n    return 1"
    assert prompts.parse(CODING, f"```json\n{json.dumps(data)}\n```").syntax_error() == ""


def test_malformed_reply_is_shown_raw():
    for raw in ("plain words", "[1]", '{"hint": "only"}'):
        answer = prompts.parse(MCQ, raw)
        assert not answer.structured and answer.to_markdown() == raw


@pytest.fixture
def window(qtbot, monkeypatch, fake_gemini):
    secrets_store.set_api_key("test-key-123")
    real = client.generate

    async def local(*args):
        return await real(*args, base_url=fake_gemini.url)

    monkeypatch.setattr(client, "generate", local)
    window = MainWindow(config.Settings())
    window.server = fake_gemini
    qtbot.addWidget(window)
    yield window
    window.shutdown()


def reply(**extra):
    return json.dumps(dict(hint="Think about order", correct_options=["B"], answer="Queue",
                           explanation="First in, first out") | extra)


def test_ask_end_to_end(qtbot, window):
    window.server.text = reply()
    window.question_edit.setPlainText(MCQ_Q)
    window.ask()
    assert not window.ask_button.isEnabled()
    qtbot.waitUntil(window.ask_button.isEnabled, timeout=15000)
    assert "Answer: B" in window.answer_view.toPlainText()
    assert MCQ_Q.splitlines()[0] in window.server.requests[0][2]["contents"][0]["parts"][0]["text"]


def test_practice_mode_hides_until_reveal(qtbot, window):
    window.server.text = reply()
    window.practice_check.setChecked(True)
    window.question_edit.setPlainText(MCQ_Q)
    window.ask()
    qtbot.waitUntil(window.ask_button.isEnabled, timeout=15000)
    assert "Think about order" in window.answer_view.toPlainText()
    assert "Queue" not in window.answer_view.toPlainText()
    assert not window.copy_button.isEnabled()
    window.guess_combo.setCurrentIndex(1)  # A
    window.reveal()
    assert "A is not correct" in window.answer_view.toPlainText()


def test_error_and_cancel(qtbot, window):
    window.server.status = 403
    window.question_edit.setPlainText("hello?")
    window.ask()
    qtbot.waitUntil(window.ask_button.isEnabled, timeout=15000)
    assert "API key" in window.answer_view.toPlainText()
    window.server.status, window.server.delay = 200, 1
    window.ask()
    window.cancel_request()
    assert window.ask_button.isEnabled() and window.answer is None


def test_model_html_is_not_rendered(window):
    window.answer_view.show_markdown('<img src="file:///etc/passwd"> List<int>')
    assert "<img" in window.answer_view.toPlainText()
