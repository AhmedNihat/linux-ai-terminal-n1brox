from pathlib import Path

from app.config import N1BroXConfig
from app.system.batch2 import extract_shell_command, is_sensitive_command


def test_config_roundtrip_and_validation(tmp_path: Path) -> None:
    f = tmp_path / "config.json"
    N1BroXConfig(user_name="  Nihat ", claude_model="claude-sonnet-5-5").save(f)
    cfg = N1BroXConfig.load(f)
    assert cfg.user_name == "Nihat"
    assert cfg.claude_model == "claude-sonnet-5-5"
    assert cfg.theme == "n1brox"
    f.write_text("{not json", encoding="utf-8")
    assert N1BroXConfig.load(f).os_name == "N1BroX"


def test_sensitive_commands_are_detected() -> None:
    for cmd in (
        "export ANTHROPIC_API_KEY=sk-ant-abc123",
        "GITHUB_TOKEN=ghp_xxx git push",
        "ai key claude sk-ant-abcdef",
        "curl -u admin:hunter2 https://x",
        "curl -H 'Authorization: Bearer abc.def' https://x",
        "mysql -uroot -psecret db",
        "git clone https://user:pw@example.com/r.git",
        "echo sk-or-v1-0123456789abcdef0123",
        "docker login --password hunter2",
    ):
        assert is_sensitive_command(cmd), cmd
    for cmd in ("ls -la", "git status", "export PATH=$PATH:~/bin", "ai fix", "grep -r password src/"):
        assert not is_sensitive_command(cmd), cmd


def test_extract_shell_command_variants() -> None:
    assert extract_shell_command("```bash\nsudo dnf install htop\n```") == "sudo dnf install htop"
    assert extract_shell_command("```bash ls -la```") == "ls -la"
    assert extract_shell_command("```ls -la```") == "ls -la"
    assert extract_shell_command("$ df -h") == "df -h"
    assert extract_shell_command("# note\nuname -r") == "uname -r"
    assert extract_shell_command("") == ""
