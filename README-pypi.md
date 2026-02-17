# prr-gg

Agent-first Python CLI/SDK for [https://prr.gg](https://prr.gg).

Use it to publish Markdown or JSONL conversation histories and generate share links.

## Install / run

Run without installing:

```bash
uvx prr-gg --help
```

Install in an environment:

```bash
pip install prr-gg
prr-gg --help
```

## Quick start

1. Create API key (saved at `~/.prompt-request/.api-key`):

```bash
prr-gg auth init
```

2. Publish:

```bash
prr-gg publish transcript.md
```

3. Share:

```bash
prr-gg link <uuid> --pretty
```

## Command overview

- `prr-gg auth init`
- `prr-gg publish <file>`
- `prr-gg update <uuid> <file>`
- `prr-gg list`
- `prr-gg revisions <uuid>`
- `prr-gg revision <uuid> <rev>`
- `prr-gg delete <uuid> [--rev N] --yes`
- `prr-gg link <uuid> [--rev N] [--raw|--pretty]`

All commands support actionable errors and machine-readable output with `--json`.

## SDK usage

```python
from prr_gg import PrrClient

client = PrrClient()
client.ensure_api_key(create_if_missing=True)
res = client.publish_file("transcript.md")
print(client.pretty_url(res.uuid, rev=res.rev))
```

Repository docs contain the complete CLI reference and operational details.
