from pathlib import Path
import re


def search_output_lines(lines: list[str], query: str, limit: int = 30) -> list[tuple[int, str]]:
    """Return list of (1-based line_no, line_text) matching query (case-insensitive)."""
    q = query.strip().lower()
    if not q:
        return []
    matches: list[tuple[int, str]] = []
    for idx, raw in enumerate(lines, start=1):
        text = str(raw)
        if q in text.lower():
            matches.append((idx, text))
    return matches[-limit:]


def export_output_lines(lines: list[str], filename: str, cwd: str = "") -> tuple[bool, str]:
    """Save output lines to a plain-text file."""
    clean = filename.strip().strip('"').strip("'") or "n1brox-log.txt"
    base = Path(cwd) if cwd else Path.cwd()
    target = Path(clean).expanduser()
    if not target.is_absolute():
        target = (base / target).resolve()
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        content = "\n".join(str(line) for line in lines) + "\n"
        target.write_text(content, encoding="utf-8")
        return True, f"Saved {len(lines)} lines to {target}"
    except OSError as exc:
        return False, f"Failed to save log: {exc}"


_FENCE_BLOCK_RE = re.compile(r"```(?:bash|sh|shell|zsh|console)?[ \t]*\n(.*?)\n?```", re.DOTALL | re.IGNORECASE)
_FENCE_INLINE_RE = re.compile(r"```(?:(?:bash|sh|shell|zsh)\s+)?([^`\n]+?)```", re.IGNORECASE)


def extract_shell_command(ai_text: str) -> str:
    """Extract a single clean shell command from an AI response."""
    text = ai_text.strip()
    m = _FENCE_BLOCK_RE.search(text) or _FENCE_INLINE_RE.search(text)
    if m:
        text = m.group(1).strip()
    for line in text.splitlines():
        cand = line.strip().strip("`").strip()
        if not cand or cand.startswith("#"):
            continue
        if cand.startswith(("$ ", "# ")):
            cand = cand[2:].strip()
        return cand
    return ""


_SECRET_PATTERNS = [
    # NAME=value where NAME looks like a credential (export, env, inline assignment)
    re.compile(r"\b[A-Za-z0-9_]*(?:KEY|TOKEN|SECRET|PASSWORD|PASSWD|PASS|CREDENTIALS?|AUTH)[A-Za-z0-9_]*\s*=\s*\S+", re.IGNORECASE),
    re.compile(r"(?:^|\s)ai\s+key\s+\S+\s+\S+", re.IGNORECASE),
    re.compile(r"\bcurl\b.*\s(?:-u|--user)\s+\S+:\S+", re.IGNORECASE),
    re.compile(r"authorization:\s*(?:bearer|basic|token)\s+\S+", re.IGNORECASE),
    re.compile(r"(?:--password|--token|--api-key|--secret)(?:=|\s+)\S+", re.IGNORECASE),
    re.compile(r"\b(?:mysql|mariadb|mysqldump)\b.*\s-p\S+"),
    re.compile(r"\b(?:sk-ant-|sk-or-|sk-|gsk_|AIza|ghp_|gho_|github_pat_|xox[abp]-|glpat-)[A-Za-z0-9_\-]{12,}"),
    re.compile(r"://[^/\s:@]+:[^/\s@]+@"),  # credentials embedded in URLs
]


def is_sensitive_command(cmd: str) -> bool:
    """True if a command line looks like it carries a secret and must not be persisted."""
    return any(p.search(cmd) for p in _SECRET_PATTERNS)
