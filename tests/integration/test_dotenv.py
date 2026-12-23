import os

from backend.api.dotenv import load_dotenv


def test_dotenv_loads_values_without_overriding_the_shell(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text(
        "# comment\nLLM_PROVIDER=claude\nANTHROPIC_API_KEY = \"sk-test\"  \nEMPTY=\nCLAUDE_MODEL=m # note\n"
        "KEEP=file\n",
        encoding="utf-8",
    )
    for name in ("LLM_PROVIDER", "ANTHROPIC_API_KEY", "EMPTY", "CLAUDE_MODEL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("KEEP", "shell")

    assert load_dotenv(env) == 3
    assert os.environ["LLM_PROVIDER"] == "claude"
    assert os.environ["ANTHROPIC_API_KEY"] == "sk-test"
    assert os.environ["CLAUDE_MODEL"] == "m"
    assert os.environ["KEEP"] == "shell" and "EMPTY" not in os.environ
    for name in ("LLM_PROVIDER", "ANTHROPIC_API_KEY", "CLAUDE_MODEL"):
        monkeypatch.delenv(name)


def test_missing_file_is_fine(tmp_path):
    assert load_dotenv(tmp_path / "nope.env") == 0
