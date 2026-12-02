import os
import stat

import pytest

pytest.importorskip("PyQt6")
from PyQt6.QtWidgets import QApplication  # noqa: E402

import gui  # noqa: E402


@pytest.fixture(scope="module")
def win():
    app = QApplication.instance() or QApplication([])
    w = gui.N1BroXDesktopWindow()
    yield w
    w.close()
    app.processEvents()


def test_ai_clis_hand_off_unless_print_mode(win):
    assert win._is_tui_command("claude")
    assert win._is_tui_command("claude --continue")
    assert win._is_tui_command("codex")
    assert not win._is_tui_command('claude -p "what is my kernel"')
    assert not win._is_tui_command("claude --version")
    assert not win._is_tui_command("git diff | claude -p review")
    assert not win._is_tui_command("ls -la")


def test_state_survives_clicking_between_tabs(win):
    first = win._current_tab()
    win._add_new_tab()
    second = win._current_tab()
    win.tab_widget.setCurrentIndex(win._tabs.index(first))
    win._on_ai_finished("do", "```bash\nuname -r\n```", True, "anthropic/claude-opus-5-5", first)
    win._last_cmd = "lss"
    assert win.pending_ai_cmd == "uname -r"
    win.tab_widget.setCurrentIndex(win._tabs.index(second))
    assert win.pending_ai_cmd == "" and win._last_cmd == ""
    win.tab_widget.setCurrentIndex(win._tabs.index(first))
    # both were wiped by a plain tab click before the fix
    assert win.pending_ai_cmd == "uname -r"
    assert win._last_cmd == "lss"
    win._execute("n")
    assert first["pending_ai_cmd"] == ""
    win._close_tab_by_ref(second)


def test_ai_reply_goes_to_the_tab_that_asked(win):
    first = win._current_tab()
    win._add_new_tab()
    other = win._current_tab()
    win._on_ai_finished("do", "df -h", True, "", first)  # `first` is in the background now
    assert first["pending_ai_cmd"] == "df -h"
    assert win.pending_ai_cmd == ""
    assert "df -h" in first["view"].toPlainText()
    assert "Proposed command" not in other["view"].toPlainText()
    win._close_tab_by_ref(other)
    assert win.pending_ai_cmd == "df -h"
    win._execute("n")


def test_ai_key_saved_0600_and_kept_out_of_history(win):
    win.input_box.setText("ai key claude sk-ant-test-0123456789")
    win._on_submit()
    kp = gui.DEFAULT_CONFIG_DIR / "claude_key"
    assert kp.read_text().strip() == "sk-ant-test-0123456789"
    assert stat.S_IMODE(os.stat(kp).st_mode) == 0o600
    assert all("sk-ant" not in h for h in win.input_box.history)
    win._execute("ai key delete claude")
    assert not kp.exists()
