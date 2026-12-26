# discogs

[![CI](https://github.com/gr8monk3ys/discogs/actions/workflows/ci.yml/badge.svg)](https://github.com/gr8monk3ys/discogs/actions/workflows/ci.yml)

A CLI for the Discogs API: sync your collection and wantlist into a local cache, export them for other tools, and get release recommendations from them.

## Install

Requires [uv](https://docs.astral.sh/uv/) (install: `curl -LsSf https://astral.sh/uv/install.sh | sh`).

```bash
git clone <this-repo>
cd discogs
uv sync
```

`uv sync` creates `.venv/`, installs runtime + dev dependencies from `uv.lock`, and installs the `discogs` CLI in editable mode. Prefix commands with `uv run` (e.g. `uv run discogs status`), or activate the venv with `source .venv/bin/activate`.

## Quickstart

```bash
# 1. Save your Discogs personal access token + username
discogs auth set
# Prompts (token is hidden):
#   Discogs personal access token: ********
#   Discogs username: lorenzo

# 2. Sync collection + wantlist into ~/.discogs/cache.db. The first run makes one
#    API call per release, about one a second; later runs fetch only new releases.
discogs sync

# 3. Check status
discogs status

# 4. Write ~/.music/discogs.json for other tools to read
discogs export
```

Get a personal access token at <https://www.discogs.com/settings/developers>.

## Recommendations

After your first sync:

```bash
discogs recommend
# Wrote digest: ~/.discogs/digests/2026-05-08-183045-recommendations.md
```

Open the digest to review the top picks. Each pick lists the seed artist that surfaced it, the label, format, community stats, and styles. Picks are scored on nine sub-scores; without influence expansion (below) the influence one is 0, so scores run `[0, 0.85]`.

With an Anthropic API key configured, two extra stages run by default:

- **Stage 1.5 — Influence expansion**: For your top 20 seed artists, Claude lists 5–10 artists who influenced them. We resolve each name to a Discogs ID via search and add the resolved set to the seed pool with a decayed weight. Cached for 90 days per artist.
- **Stage 4 — Editorial notes**: For the top 50 candidates, Claude writes 2–3 sentence notes explaining why each release matters (with a confidence tag). High-confidence notes get a small score boost; low-confidence ones get a small penalty.

Disable either with `--no-influences` / `--no-enrich`. With both on, scores run `[0, 1]`.

## Config

`~/.discogs/config.toml`:

```toml
[discogs]
token = "..."
username = "lorenzo"
daily_api_budget = 1500         # optional, the default

[anthropic]
api_key = "sk-..."

[llm]
daily_budget = 100
influences_model = "claude-haiku-4-5-20251001"
enrich_model = "claude-haiku-4-5-20251001"

[cache]
path = "~/.discogs/cache.db"   # optional override

[spotify]                       # optional, `discogs sync-spotify` thresholds
wantlist_min_affinity = 0.6
wantlist_min_liked = 4
```

Only `[discogs] token` and `username` are required. `discogs auth set` writes those two and keeps the rest. Env overrides: `DISCOGS_TOKEN`, `ANTHROPIC_API_KEY`.

## Commands

| Command | Purpose |
|---|---|
| `discogs auth set` | Save token to `~/.discogs/config.toml` (chmod 600) |
| `discogs sync [--scope collection\|wantlist\|both] [--force]` | Sync into local cache, with the details of any release not cached yet. 24h TTL by default. |
| `discogs status` | Show username, cache size, last sync, API budget |
| `discogs recommend [--max-recs 25] [--budget 800] [--scope collection\|wantlist\|both\|spotify\|all] [--no-influences] [--no-enrich] [--allow-rerecommend]` | Generate top-N picks; writes a markdown digest under `~/.discogs/digests/`. With Claude influence expansion + editorial notes when an Anthropic key is configured. Dry-run by default; pass `--apply` to also push to your wantlist. |
| `discogs recommend --apply [--yes]` | Generate picks AND push to wantlist. First-ever apply requires interactive confirm; `--yes` bypasses for scripts. |
| `discogs apply <run-display-id> [--yes]` | Apply a previously-generated run's picks to your wantlist. |
| `discogs undo-last-batch [--yes]` | Remove the most recently applied batch from your wantlist. |
| `discogs undo <run-display-id> [--yes]` | Remove a specific run's applied picks from your wantlist. |
| `discogs explain <release-id>` | Show the sub-score breakdown for a recommended release, plus which runs surfaced it. |
| `discogs diff <run-A> <run-B>` | Compare two runs' picks: added, dropped, and rescored releases (by display id). |
| `discogs stats [--scope ...] [--top 10]` | Era / style / label distribution of your library (reads the cache, no API calls). |
| `discogs import-spotify [--file F] [--limit 200] [--refresh]` | Resolve the artists in your Spotify library to Discogs ones, so `recommend --scope spotify` or `--scope all` can seed from them. |
| `discogs sync-spotify [--limit 50] [--apply [--yes]]` | Plan wantlist changes from the Spotify library: favourites to add, owned records to prune. Dry-run by default; writes a digest and a run so `apply <id>` / `undo <id>` work. |
| `discogs export [--out PATH]` | Write the cached collection and wantlist to `$MUSIC_DIR/discogs.json` (default `~/.music/`) for other tools to read. No API calls. |
| `discogs eval [--holdout 18] [--k 50] [--seed 42] [--offline]` | Measure recommendation quality: hide part of your wantlist, recommend over the rest, report recall@k + MRR. |

## Spotify → wantlist

`discogs sync-spotify` reads the `music-library.json` that `spotifyforge export
library` writes (from `$MUSIC_DIR`, default `~/.music/`, falling back to
`~/.spotifyforge/`). Albums with `affinity ≥ 0.6` and at least 4 liked tracks
(`[spotify] wantlist_min_affinity` / `wantlist_min_liked` in config) that are
neither owned nor wanted are resolved to a Discogs master by normalised artist +
title; anything matching zero or several masters is listed as unresolved and
never guessed. Wantlist entries whose master is now in the collection are
proposed for pruning. Every run is dry by default: read the digest under
`~/.discogs/digests/`, then `discogs apply <id>` for the additions or re-run
with `--apply` to also remove the prunes. Run `discogs sync` first so
the collection it compares against is current.

## Evaluating recommendation quality

The recommender's scoring is a weighted blend of nine sub-scores. To check whether
those weights actually surface things you want, `discogs eval` uses your **wantlist
as ground truth**: it hides a random sample of it, recommends over everything else,
and measures how many hidden items resurface.

```bash
discogs eval                 # online: fills cache gaps as needed (bounded by --budget)
discogs eval --offline       # cache-only, zero network; reachability limited to cached graph
```

It reports `recall@k` (hidden items in the top-k), `MRR` (how near the top), and
`reachable` (hidden items that appeared anywhere — recall can't exceed this, so a low
`reachable` is a graph-coverage problem, not a scoring one). The eval runs against a
temp copy of the cache; your real `~/.discogs/cache.db` is never modified. To tune the
scoring weights, treat `recall@k` as the fitness function and A/B different weight
vectors against the same `--seed`. The metric itself lives in
`compute_recall_metrics` (`src/discogs/eval/heldout.py`) — change it there if you
define "good" differently (e.g. nDCG, or recency-weighted recall).

## Development

```bash
make check                    # lint + types + tests, what CI runs
uv run pytest                 # unit + integration (cassettes)
uv run ruff check src/ tests/ # lint
uv run mypy src/              # types
```

Optional commit hook: `uvx pre-commit install` (runs ruff and mypy via `.pre-commit-config.yaml`).

To add a runtime dep: `uv add <pkg>`. To add a dev-only dep: `uv add --group dev <pkg>`. Both update `pyproject.toml` and `uv.lock` atomically.

See `docs/superpowers/specs/` for the full design and `docs/superpowers/plans/` for the implementation plan.

## Apply / Undo

The full review-then-commit flow:

    discogs recommend                      # writes digest, no wantlist changes
    less ~/.discogs/digests/2026-05-09-...md  # review picks
    discogs apply 2026-05-09-091125        # commits to wantlist (first time prompts y/N)
    discogs undo-last-batch                 # if you change your mind

Or the one-shot variant:

    discogs recommend --apply --yes

Picks are tracked in `recommendation_history`; the same release is never re-recommended across runs (unless you pass `--allow-rerecommend`).
