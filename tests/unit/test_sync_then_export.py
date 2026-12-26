"""`discogs sync` then `discogs export` is what the other media tools rely on.

Sync used to store only release ids, and export leaves out any release without
cached detail, so on a fresh machine the two together exported nothing."""
from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from click.testing import CliRunner
from discogs_client.exceptions import HTTPError

from discogs.api.client import BudgetExceeded, DiscogsClient
from discogs.cli.__main__ import cli
from discogs.models import CollectionItem, WantlistItem

NOW = datetime(2026, 1, 2, tzinfo=UTC)


@pytest.fixture
def discogs_account(isolated_home: Path, monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """An account owning releases 1 and 2 and wanting 3. Returns the ids fetched so far."""
    monkeypatch.setenv("MUSIC_DIR", str(isolated_home / "music"))
    (isolated_home / ".discogs").mkdir()
    (isolated_home / ".discogs" / "config.toml").write_text(
        '[discogs]\ntoken = "t"\nusername = "u"\n'
    )
    monkeypatch.setattr("discogs.sync.syncer.fetch_collection", lambda _c: iter(
        CollectionItem(release_id=i, folder_id=0, instance_id=i, date_added=NOW) for i in (1, 2)
    ))
    monkeypatch.setattr("discogs.sync.syncer.fetch_wantlist", lambda _c, _u: iter(
        [WantlistItem(release_id=3, date_added=NOW, notes=None)]
    ))
    fetched: list[int] = []

    def call(_self: DiscogsClient, method: str, release_id: int) -> Any:
        assert method == "release"
        fetched.append(release_id)
        return SimpleNamespace(
            id=release_id, title=f"Album {release_id}", year=1999,
            artists=[SimpleNamespace(name="Someone")], formats=[{"name": "Vinyl"}],
        )

    monkeypatch.setattr(DiscogsClient, "call", call)
    return fetched


def run(*args: str) -> str:
    result = CliRunner().invoke(cli, list(args))
    assert result.exit_code == 0, result.output
    return result.output


def exported(home: Path) -> dict[str, list[str]]:
    doc = json.loads((home / "music" / "discogs.json").read_text())
    return {half: [item["title"] for item in doc[half]] for half in ("collection", "wantlist")}


def test_everything_synced_is_exported(isolated_home: Path, discogs_account: list[int]) -> None:
    run("sync")
    output = run("export")
    assert exported(isolated_home) == {"collection": ["Album 1", "Album 2"], "wantlist": ["Album 3"]}
    assert "skipped" not in output


def test_a_second_sync_fetches_nothing_again(discogs_account: list[int]) -> None:
    run("sync")
    run("sync", "--force")
    assert sorted(discogs_account) == [1, 2, 3]


def test_scope_limits_what_is_fetched(discogs_account: list[int]) -> None:
    run("sync", "--scope", "wantlist")
    assert discogs_account == [3]


def test_a_release_deleted_from_discogs_does_not_stop_the_rest(
    isolated_home: Path, discogs_account: list[int], monkeypatch: pytest.MonkeyPatch,
) -> None:
    fetch = DiscogsClient.call

    def call(self: DiscogsClient, method: str, release_id: int) -> Any:
        if release_id == 1:
            raise HTTPError("Release not found.", 404)
        return fetch(self, method, release_id)

    monkeypatch.setattr(DiscogsClient, "call", call)
    run("sync")
    run("export")
    assert exported(isolated_home) == {"collection": ["Album 2"], "wantlist": ["Album 3"]}


def test_running_out_of_budget_keeps_what_was_fetched_and_says_how_to_go_on(
    isolated_home: Path, discogs_account: list[int], monkeypatch: pytest.MonkeyPatch,
) -> None:
    fetch = DiscogsClient.call

    def call(self: DiscogsClient, method: str, release_id: int) -> Any:
        if discogs_account:
            raise BudgetExceeded("used up")
        return fetch(self, method, release_id)

    monkeypatch.setattr(DiscogsClient, "call", call)
    output = run("sync")
    assert "2 still missing" in output
    assert "tomorrow" in output
    run("export")
    assert sum(map(len, exported(isolated_home).values())) == 1
