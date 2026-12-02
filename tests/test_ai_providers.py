import sys
import types
from types import SimpleNamespace

import pytest

from app.integrations import claude_ai, gemini_ai
from app.integrations.claude_ai import ClaudeResult, call_claude
from app.integrations.gemini_ai import AIResponse, GeminiClient


@pytest.fixture(autouse=True)
def _no_local_env(monkeypatch):
    monkeypatch.setattr(gemini_ai, "_load_local_env", lambda: None)
    monkeypatch.setattr(gemini_ai, "_read_key_file", lambda name: "")


def _fake_anthropic(monkeypatch, response=None, captured=None):
    """Install a stand-in 'anthropic' module whose client returns `response`."""
    mod = types.ModuleType("anthropic")
    for name in ("AuthenticationError", "PermissionDeniedError", "NotFoundError", "RateLimitError",
                 "APIStatusError", "APIConnectionError"):
        setattr(mod, name, type(name, (Exception,), {}))

    class _Messages:
        def create(self, **kwargs):
            if captured is not None:
                captured.update(kwargs)
            return response

    class Anthropic:
        def __init__(self, **kw):
            self.beta = SimpleNamespace(messages=_Messages())

    mod.Anthropic = Anthropic
    monkeypatch.setitem(sys.modules, "anthropic", mod)


def _resp(text="hello", stop="end_turn"):
    return SimpleNamespace(
        stop_reason=stop,
        model="claude-opus-5-5",
        content=[SimpleNamespace(type="thinking", thinking=""), SimpleNamespace(type="text", text=text)],
    )


def test_call_claude_success_sends_system_effort_and_fallbacks(monkeypatch):
    captured: dict = {}
    _fake_anthropic(monkeypatch, _resp("  ls -la  "), captured)
    res = call_claude("list files", "sk-ant-test", system="be terse", effort="low")
    assert res.ok and res.text == "ls -la" and res.model == "anthropic/claude-opus-5-5"
    assert captured["model"] == "claude-opus-5-5"
    assert captured["system"] == "be terse"
    assert captured["output_config"] == {"effort": "low"}
    assert captured["fallbacks"] == "default"
    assert "thinking" not in captured  # Opus 5.5 rejects disabled thinking; leave it adaptive


def test_call_claude_refusal_and_model_override(monkeypatch):
    captured: dict = {}
    _fake_anthropic(monkeypatch, _resp("", stop="refusal"), captured)
    monkeypatch.setenv("N1BROX_CLAUDE_MODEL", "claude-sonnet-5-5")
    res = call_claude("x", "k")
    assert not res.ok and "declined" in res.error
    assert captured["model"] == "claude-sonnet-5-5"


def test_call_claude_without_sdk_installed(monkeypatch):
    monkeypatch.setitem(sys.modules, "anthropic", None)  # makes `import anthropic` raise ImportError
    res = call_claude("x", "k")
    assert not res.ok and "pip install anthropic" in res.error


def test_claude_is_tried_first_then_falls_back(monkeypatch):
    calls = []
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-x")
    monkeypatch.setenv("GROQ_API_KEY", "gsk_x")
    monkeypatch.setattr(gemini_ai, "call_claude",
                        lambda p, k, **kw: calls.append(("claude", kw)) or ClaudeResult(ok=False, error="Claude down"))
    monkeypatch.setattr(GeminiClient, "_call_groq",
                        lambda self, p, k: calls.append(("groq", p)) or AIResponse(ok=True, text="ok", model="groq/m"))
    res = GeminiClient().generate("question", system="SYS", task="do")
    assert res.ok and res.model == "groq/m"
    assert calls[0] == ("claude", {"system": "SYS", "effort": "low"})
    assert calls[1] == ("groq", "SYS\n\nquestion")  # non-Claude providers get the system text inlined


def test_no_keys_message_mentions_claude(monkeypatch):
    res = GeminiClient().generate("hi")
    assert not res.ok and "claude" in res.error
