"""`discogs` CLI root."""
from __future__ import annotations

from typing import Any

import click
from discogs_client.exceptions import DiscogsAPIError, HTTPError
from requests import RequestException

from discogs.api.client import BudgetExceeded, error_text
from discogs.cli.commands.apply_cmd import apply_cmd
from discogs.cli.commands.auth import auth_group
from discogs.cli.commands.diff_cmd import diff_cmd
from discogs.cli.commands.eval_cmd import eval_cmd
from discogs.cli.commands.explain_cmd import explain_cmd
from discogs.cli.commands.export_cmd import export_cmd
from discogs.cli.commands.import_spotify_cmd import import_spotify_cmd
from discogs.cli.commands.recommend import recommend_cmd
from discogs.cli.commands.stats_cmd import stats_cmd
from discogs.cli.commands.status import status_cmd
from discogs.cli.commands.sync_cmd import sync_cmd
from discogs.cli.commands.sync_spotify_cmd import sync_spotify_cmd
from discogs.cli.commands.undo_cmd import undo_cmd, undo_last_batch_cmd
from discogs.config import ConfigError


class _Cli(click.Group):
    """Turns the failures a user can act on into one line for every command."""

    def invoke(self, ctx: click.Context) -> Any:
        try:
            return super().invoke(ctx)
        except (ConfigError, BudgetExceeded) as e:
            raise click.ClickException(str(e)) from e
        except RequestException as e:
            raise click.ClickException(
                f"Could not reach Discogs ({type(e).__name__}). "
                "Check your connection and try again."
            ) from e
        except DiscogsAPIError as e:
            hint = ""
            if isinstance(e, HTTPError) and e.status_code == 401:
                hint = " Run `discogs auth set` with a current token."
            raise click.ClickException(f"Discogs said no: {error_text(e)}{hint}") from e


@click.group(cls=_Cli)
@click.version_option(package_name="discogs")
def cli() -> None:
    """Discogs collection sync and recommendation framework."""


cli.add_command(auth_group, name="auth")
cli.add_command(sync_cmd)
cli.add_command(status_cmd)
cli.add_command(recommend_cmd)
cli.add_command(apply_cmd)
cli.add_command(undo_cmd)
cli.add_command(undo_last_batch_cmd)
cli.add_command(explain_cmd)
cli.add_command(diff_cmd)
cli.add_command(stats_cmd)
cli.add_command(eval_cmd)
cli.add_command(import_spotify_cmd)
cli.add_command(export_cmd)
cli.add_command(sync_spotify_cmd)


def main() -> None:
    cli()


if __name__ == "__main__":
    main()
