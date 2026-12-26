from pathlib import Path

import pytest
from click.testing import CliRunner

from discogs.cli.__main__ import cli
from discogs.config import load_config


def test_auth_set_writes_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    runner = CliRunner()
    result = runner.invoke(
        cli, ["auth", "set"],
        input="my-secret-token\nlorenzo\n",
    )
    assert result.exit_code == 0, result.output

    config_path = tmp_path / ".discogs" / "config.toml"
    assert config_path.exists()
    contents = config_path.read_text()
    assert "my-secret-token" in contents
    assert 'username = "lorenzo"' in contents

    mode = config_path.stat().st_mode & 0o777
    assert mode == 0o600


def test_auth_set_does_not_echo_token(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    runner = CliRunner()
    result = runner.invoke(
        cli, ["auth", "set"],
        input="hunter2\nlorenzo\n",
    )
    assert "hunter2" not in result.output


def test_auth_set_keeps_the_rest_of_the_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("DISCOGS_TOKEN", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    config_path = tmp_path / ".discogs" / "config.toml"
    config_path.parent.mkdir()
    config_path.write_text(
        '# mine\n[anthropic]\napi_key = "k"\n\n'
        '[discogs]\ntoken = "old"\nusername = "old"\ndaily_api_budget = 900\n\n'
        '[llm]\ndaily_budget = 7\n'
    )
    result = CliRunner().invoke(cli, ["auth", "set"], input='ne"w\nlorenzo\n')
    assert result.exit_code == 0, result.output

    cfg = load_config()
    assert (cfg.discogs_token, cfg.discogs_username) == ('ne"w', "lorenzo")
    assert (cfg.anthropic_api_key, cfg.daily_api_budget, cfg.daily_llm_budget) == ("k", 900, 7)
    assert config_path.read_text().startswith("# mine\n")


def test_auth_set_never_leaves_the_token_readable_by_others(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    modes: list[int] = []
    real_write = Path.write_text

    def write_text(self: Path, *args: object, **kwargs: object) -> int:
        written = real_write(self, *args, **kwargs)  # type: ignore[arg-type]
        modes.append(self.stat().st_mode & 0o777)
        return written

    monkeypatch.setattr(Path, "write_text", write_text)
    CliRunner().invoke(cli, ["auth", "set"], input="t\nu\n")
    assert modes == [0o600]
