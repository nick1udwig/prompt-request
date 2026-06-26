# prr-gg CLI / SDK (Python, uvx)

`prr-gg` is an agent-first CLI/SDK for [https://prr.gg](https://prr.gg).
It mirrors `docs/API.md` and is designed for explicit automation behavior.
PyPI package name is also `prr-gg`.

## Install / run

Run with uvx:

```bash
uvx prr-gg --help
```

Install in a virtualenv:

```bash
pip install prr-gg
prr-gg --help
```

## Quick start

1. Create an API key (stored once at `~/.prompt-request/.api-key`):

```bash
uvx --from . prr-gg auth init
```

2. Publish a conversation file:

```bash
uvx --from . prr-gg publish transcript.md
```

3. Share raw or pretty links:

```bash
uvx --from . prr-gg link <uuid>
uvx --from . prr-gg link <uuid> --pretty
```

## Command reference

- `prr-gg auth init [--force] [--show-key]`
  - Creates an account via `POST /api/accounts`.
  - Writes key to `~/.prompt-request/.api-key`.
- `prr-gg publish <file> [--content-type ...]`
  - Creates a request via `POST /api/requests`.
- `prr-gg update <uuid> <file> [--content-type ...]`
  - Adds a new revision via `PUT /api/requests/:uuid`.
- `prr-gg list [--limit N] [--offset N]`
  - Lists account requests via `GET /api/requests`.
- `prr-gg revisions <uuid>`
  - Lists revision metadata via `GET /api/requests/:uuid/revisions`.
- `prr-gg revision <uuid> <rev>`
  - Gets one revision via `GET /api/requests/:uuid/revisions/:rev`.
- `prr-gg delete <uuid> [--rev N] --yes`
  - Deletes a full UUID or one revision.
  - Requires `--yes` to avoid accidental deletion.
- `prr-gg link <uuid> [--rev N] [--raw|--pretty]`
  - Generates links locally (no network call).

Run `prr-gg <command> --help` for per-command examples and flags.

## Global flags and env vars

CLI options can be set directly or via environment variables:

- `--base-url` or `PRR_BASE_URL` (default: `https://prr.gg`)
- `--api-key` or `PRR_API_KEY`
- `--api-key-file` or `PRR_API_KEY_FILE` (default: `~/.prompt-request/.api-key`)
- `--timeout` or `PRR_TIMEOUT` (default: `20`)
- `--json` for machine-readable output

API key resolution order:

1. `--api-key`
2. `PRR_API_KEY`
3. `--api-key-file` / `PRR_API_KEY_FILE`

## Content and limits

- Supported content types:
  - `text/markdown`
  - `application/x-ndjson`
- Allowed aliases in CLI:
  - `markdown`, `md`
  - `jsonl`, `ndjson`
- Max upload size: `1_048_576` bytes (1 MiB)

## Output contract

Human mode prints structured key/value lines plus an actionable `action:` line.

JSON mode (`--json`) returns stable object/list responses suitable for parsing.

Example:

```bash
uvx --from . prr-gg publish transcript.md --json
```

```json
{
  "uuid": "....",
  "rev": 1,
  "content_type": "text/markdown",
  "size_bytes": 123,
  "sha256": "...",
  "created_at": "...",
  "raw_url": "https://prr.gg/<uuid>?rev=1",
  "pretty_url": "https://prr.gg/h/<uuid>?rev=1"
}
```

## Error contract (agent-friendly)

Errors are emitted as:

- `error: <what failed>`
- `action: <what to do next>`

Common failure actions:

- Missing API key: run `prr-gg auth init` or pass `--api-key`.
- Rate limit (`429`): wait `Retry-After` seconds and retry.
- Invalid args: run `prr-gg <command> --help`.
- Oversized upload (`413`): reduce file below 1 MiB.

Exit codes:

- `0` success
- `2` local usage/config issues (missing args, file not found, missing key, no `--yes`)
- `3` auth error (`401`)
- `4` not found (`404`)
- `5` payload too large (`413`)
- `6` rate limit (`429`)
- `7` network/connectivity error
- `8` other API error
- `10` unexpected runtime error

## SDK usage

```python
from prr_gg import PrrClient

client = PrrClient()
client.ensure_api_key(create_if_missing=True)
res = client.publish_file("transcript.md")
print(client.pretty_url(res.uuid, rev=res.rev))
```

Key methods:

- `create_account()`
- `ensure_api_key(create_if_missing=False)`
- `publish_file(path, content_type=None)`
- `update_file(uuid, path, content_type=None)`
- `list_requests(limit=50, offset=0)`
- `list_revisions(uuid)`
- `get_revision(uuid, rev)`
- `delete(uuid, rev=None)`
- `raw_url(uuid, rev=None)`
- `pretty_url(uuid, rev=None)`
