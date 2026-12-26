"""`discogs auth ...` subcommands."""
from __future__ import annotations

import json
import re
from pathlib import Path

import click


def _with_login(config: str, token: str, username: str) -> str:
    """`config` with the login in its [discogs] table and every other line kept."""
    login = f"token = {json.dumps(token, ensure_ascii=False)}\nusername = {json.dumps(username, ensure_ascii=False)}\n"
    header = re.search(r"^\[discogs\][^\n]*\n?", config, re.M)
    if header is None:
        return f"{config.rstrip()}\n\n[discogs]\n{login}".lstrip()
    rest = config[header.end():]
    next_table = re.search(r"^\[", rest, re.M)
    end = next_table.start() if next_table else len(rest)
    kept = re.sub(r"^(?:token|username)\s*=[^\n]*\n?", "", rest[:end], flags=re.M)
    return f"{config[:header.start()]}[discogs]\n{login}{kept}{rest[end:]}"


@click.group()
def auth_group() -> None:
    """Manage Discogs authentication."""


@auth_group.command("set")
def set_token() -> None:
    """Store a Discogs token in ~/.discogs/config.toml; other settings are kept."""
    token = click.prompt("Discogs personal access token", hide_input=True)
    username = click.prompt("Discogs username")

    config_dir = Path.home() / ".discogs"
    config_dir.mkdir(parents=True, exist_ok=True)
    config_path = config_dir / "config.toml"
    # Private before the token goes in, not after.
    config_path.touch(mode=0o600)
    config_path.chmod(0o600)
    config_path.write_text(_with_login(config_path.read_text(), token, username))
    click.echo(f"Saved config to {config_path}")
