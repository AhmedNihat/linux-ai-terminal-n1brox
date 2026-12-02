"""Isolate tests from the developer's real ~/.config, keys and history."""

import os
import sys
import tempfile
from pathlib import Path

_TEST_HOME = tempfile.mkdtemp(prefix="n1brox-test-home-")
os.environ["HOME"] = _TEST_HOME
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for _var in ("ANTHROPIC_API_KEY", "GROQ_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "OPENROUTER_API_KEY", "N1BROX_CLAUDE_MODEL"):
    os.environ.pop(_var, None)

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
