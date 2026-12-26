"""What someone sees when setup is missing or Discogs says no: one line, no
traceback, and never the token. The client sends it in the query string, so
the raw text of a network error holds it."""
from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import requests
from click.testing import CliRunner, Result
from discogs_client.exceptions import HTTPError

from discogs.api.client import BudgetExceeded
from discogs.cli.__main__ import cli
from discogs.wantlist_writer import push_to_wantlist, remove_from_wantlist

LEAKY = "Max retries exceeded with url: /oauth/identity?per_page=1&token=s3cret&page=2 (refused)"


@pytest.fixture(autouse=True)
def _no_env_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DISCOGS_TOKEN", raising=False)


def write_config(home: Path, text: str = '[discogs]\ntoken = "s3cret"\nusername = "u"\n') -> None:
    (home / ".discogs").mkdir()
    (home / ".discogs" / "config.toml").write_text(text)


def assert_one_clean_line(result: Result) -> None:
    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit), repr(result.exception)
    assert result.output.startswith("Error: ")
    assert "s3cret" not in result.output


@pytest.mark.parametrize("args", [["status"], ["sync"], ["export"], ["stats"], ["recommend"]])
def test_first_run_says_to_log_in(isolated_home: Path, args: list[str]) -> None:
    result = CliRunner().invoke(cli, args)
    assert_one_clean_line(result)
    assert "discogs auth set" in result.output


@pytest.mark.parametrize("text", ['[discogs]\nusername = "u"\n', "[discogs\n"])
def test_a_broken_config_is_one_line_too(isolated_home: Path, text: str) -> None:
    write_config(isolated_home, text)
    result = CliRunner().invoke(cli, ["status"])
    assert_one_clean_line(result)
    assert "config" in result.output


@pytest.mark.parametrize("error, says", [
    (requests.ConnectionError(LEAKY), "Could not reach Discogs"),
    (HTTPError("You must authenticate to access this resource.", 401), "discogs auth set"),
    (HTTPError("Internal error", 500), "500"),
    (BudgetExceeded("Daily Discogs API budget of 1500 exceeded."), "budget"),
])
def test_a_failed_sync_is_one_line(isolated_home: Path, error: Exception, says: str) -> None:
    write_config(isolated_home)
    with patch("discogs.cli.commands.sync_cmd.Syncer.sync", side_effect=error):
        result = CliRunner().invoke(cli, ["sync"])
    assert_one_clean_line(result)
    assert says in result.output


def test_a_failed_wantlist_change_does_not_record_the_token() -> None:
    # These messages are printed and written into the digest file.
    client = MagicMock()
    client.call.side_effect = requests.ConnectionError(LEAKY)
    pushed = push_to_wantlist(client, username="u", release_id=1)
    removed = remove_from_wantlist(client, username="u", release_id=1)
    for error in (pushed.error, removed.error):
        assert error is not None
        assert "s3cret" not in error
        assert "token=***&page=2" in error
