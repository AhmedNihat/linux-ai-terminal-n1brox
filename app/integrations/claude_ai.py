"""Anthropic Claude provider for N1BroX, built on the official ``anthropic`` SDK.

The SDK is an optional dependency: when it is not installed, ``call_claude``
returns a clear error instead of crashing the terminal.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

CLAUDE_DEFAULT_MODEL = "claude-opus-5-5"
CLAUDE_KEY_FILE = "claude_key"
_FALLBACK_BETA = "server-side-fallback-2026-07-01"


@dataclass
class ClaudeResult:
    ok: bool
    text: str = ""
    error: str = ""
    model: str = ""


def claude_model() -> str:
    """Model id, overridable with N1BROX_CLAUDE_MODEL."""
    return (os.environ.get("N1BROX_CLAUDE_MODEL") or "").strip() or CLAUDE_DEFAULT_MODEL


def call_claude(
    prompt: str,
    api_key: str,
    *,
    system: str | None = None,
    model: str | None = None,
    effort: str = "medium",
    timeout: float = 90.0,
) -> ClaudeResult:
    try:
        import anthropic
    except ImportError:
        return ClaudeResult(
            ok=False,
            error="Claude: the 'anthropic' package is not installed. Run: .venv/bin/pip install anthropic",
        )

    model_id = model or claude_model()
    client = anthropic.Anthropic(api_key=api_key, timeout=timeout)
    kwargs: dict = {
        "model": model_id,
        "max_tokens": 16000,
        "messages": [{"role": "user", "content": prompt}],
        "output_config": {"effort": effort},
        # On a policy decline, let the API re-run the request on its default fallback model.
        "betas": [_FALLBACK_BETA],
        "fallbacks": "default",
    }
    if system:
        kwargs["system"] = system

    try:
        resp = client.beta.messages.create(**kwargs)
    except anthropic.AuthenticationError:
        return ClaudeResult(ok=False, error="Claude: invalid API key (run 'ai key claude <key>').")
    except anthropic.PermissionDeniedError as e:
        return ClaudeResult(ok=False, error=f"Claude: permission denied: {e.message}")
    except anthropic.NotFoundError:
        return ClaudeResult(ok=False, error=f"Claude: model '{model_id}' not found (check 'ai model').")
    except anthropic.RateLimitError:
        return ClaudeResult(ok=False, error="Claude: rate limited, try again shortly.")
    except anthropic.APIStatusError as e:
        return ClaudeResult(ok=False, error=f"Claude HTTP {e.status_code}: {e.message}")
    except anthropic.APIConnectionError:
        return ClaudeResult(ok=False, error="Claude: network error, check your connection.")

    if resp.stop_reason == "refusal":
        return ClaudeResult(ok=False, error="Claude declined this request.")

    text = "".join(b.text for b in resp.content if b.type == "text").strip()
    if not text:
        return ClaudeResult(ok=False, error=f"Claude returned no text (stop_reason={resp.stop_reason}).")
    if resp.stop_reason == "max_tokens":
        text += "\n[truncated: reached max_tokens]"
    return ClaudeResult(ok=True, text=text, model=f"anthropic/{resp.model}")
