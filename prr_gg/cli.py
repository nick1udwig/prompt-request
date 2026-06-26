from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Sequence

from ._version import __version__
from .client import (
    DEFAULT_API_KEY_FILE,
    DEFAULT_BASE_URL,
    DEFAULT_TIMEOUT_SECS,
    MAX_UPLOAD_BYTES,
    PrrClient,
    normalize_content_type,
)
from .errors import (
    PrrApiError,
    PrrAuthError,
    PrrConfigurationError,
    PrrError,
    PrrNetworkError,
    PrrNotFoundError,
    PrrPayloadTooLargeError,
    PrrRateLimitError,
)


class AgentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        self.print_usage(sys.stderr)
        self.exit(
            2,
            (
                f"error: {message}\n"
                f"action: run `{self.prog} --help` for detailed usage and examples.\n"
            ),
        )


def _env_float(name: str, fallback: float) -> float:
    raw = os.environ.get(name)
    if raw is None:
        return fallback
    try:
        return float(raw)
    except ValueError:
        return fallback


def _positive_float(raw: str) -> float:
    try:
        value = float(raw)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("timeout must be a number of seconds") from exc
    if value <= 0:
        raise argparse.ArgumentTypeError("timeout must be greater than zero")
    return value


def _positive_int(raw: str) -> int:
    try:
        value = int(raw)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("value must be an integer") from exc
    if value < 1:
        raise argparse.ArgumentTypeError("value must be >= 1")
    return value


def _non_negative_int(raw: str) -> int:
    try:
        value = int(raw)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("value must be an integer") from exc
    if value < 0:
        raise argparse.ArgumentTypeError("value must be >= 0")
    return value


def _content_type_arg(raw: str) -> str:
    try:
        return normalize_content_type(raw)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def build_parser() -> argparse.ArgumentParser:
    description = (
        "Prompt Request CLI for https://prr.gg\n"
        "Publish Markdown/JSONL conversation histories and share links.\n"
        "Optimized for coding agents: explicit behavior, deterministic output, actionable errors."
    )
    epilog = (
        "Quick start (agents):\n"
        "  1) Create an API key and store it locally:\n"
        "       prr-gg auth init\n"
        "  2) Publish a file:\n"
        "       prr-gg publish transcript.md\n"
        "  3) Share links:\n"
        "       prr-gg link <uuid> --pretty\n\n"
        "API key location: ~/.prompt-request/.api-key\n"
        "Supported content-types: text/markdown, application/x-ndjson\n"
        f"Max upload size: {MAX_UPLOAD_BYTES} bytes (1 MiB)\n"
        "Use --json for machine-readable output."
    )

    parser = AgentParser(
        prog="prr-gg",
        description=description,
        epilog=epilog,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"prr-gg {__version__}",
    )

    api_parent = argparse.ArgumentParser(add_help=False)
    api_parent.add_argument(
        "--base-url",
        default=os.environ.get("PRR_BASE_URL", DEFAULT_BASE_URL),
        help=(
            "API base URL (env: PRR_BASE_URL). "
            f"default: {DEFAULT_BASE_URL}"
        ),
    )
    api_parent.add_argument(
        "--api-key",
        default=os.environ.get("PRR_API_KEY"),
        help="API key override (env: PRR_API_KEY).",
    )
    api_parent.add_argument(
        "--api-key-file",
        default=os.environ.get("PRR_API_KEY_FILE", DEFAULT_API_KEY_FILE),
        help=(
            "Path to API key file (env: PRR_API_KEY_FILE). "
            f"default: {DEFAULT_API_KEY_FILE}"
        ),
    )
    api_parent.add_argument(
        "--timeout",
        type=_positive_float,
        default=_env_float("PRR_TIMEOUT", DEFAULT_TIMEOUT_SECS),
        help=(
            "HTTP timeout in seconds (env: PRR_TIMEOUT). "
            f"default: {DEFAULT_TIMEOUT_SECS}"
        ),
    )
    api_parent.add_argument(
        "--json",
        action="store_true",
        help="Print JSON output for scripts and agents.",
    )

    url_parent = argparse.ArgumentParser(add_help=False)
    url_parent.add_argument(
        "--base-url",
        default=os.environ.get("PRR_BASE_URL", DEFAULT_BASE_URL),
        help=(
            "Base URL used to generate links (env: PRR_BASE_URL). "
            f"default: {DEFAULT_BASE_URL}"
        ),
    )
    url_parent.add_argument(
        "--json",
        action="store_true",
        help="Print JSON output for scripts and agents.",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    auth = subparsers.add_parser(
        "auth",
        help="API key management",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    auth_sub = auth.add_subparsers(dest="auth_command", required=True)

    auth_init = auth_sub.add_parser(
        "init",
        parents=[api_parent],
        help="Create account and store API key",
        description=(
            "Create an account via POST /api/accounts and store the API key.\n"
            "The API key is returned once and written to --api-key-file."
        ),
        epilog=(
            "Examples:\n"
            "  prr-gg auth init\n"
            "  prr-gg auth init --force\n"
            "  prr-gg auth init --show-key --json"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    auth_init.add_argument(
        "--force",
        action="store_true",
        help=(
            "Create a new account even if the key file exists. "
            "Warning: account creation is rate-limited (1/hour per IP)."
        ),
    )
    auth_init.add_argument(
        "--show-key",
        action="store_true",
        help="Include API key in stdout output (sensitive).",
    )

    publish = subparsers.add_parser(
        "publish",
        parents=[api_parent],
        help="Create a new prompt request",
        description=(
            "Upload a Markdown/JSONL file with POST /api/requests.\n"
            "Returns UUID + revision metadata + share links."
        ),
        epilog=(
            "Examples:\n"
            "  prr-gg publish transcript.md\n"
            "  prr-gg publish conversation.jsonl --content-type application/x-ndjson\n"
            "  prr-gg publish chat.txt --content-type text/markdown --json"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    publish.add_argument("file", help="Path to .md/.markdown/.jsonl/.ndjson file.")
    publish.add_argument(
        "--content-type",
        type=_content_type_arg,
        help=(
            "Override content type. Allowed: text/markdown, application/x-ndjson "
            "(aliases: markdown, md, jsonl, ndjson)."
        ),
    )

    update = subparsers.add_parser(
        "update",
        parents=[api_parent],
        help="Create a new revision for an existing UUID",
        description=(
            "Upload a new revision via PUT /api/requests/:uuid.\n"
            "UUID stays the same; revision number increments."
        ),
        epilog=(
            "Examples:\n"
            "  prr-gg update 79eb... transcript.md\n"
            "  prr-gg update 79eb... chat.jsonl --content-type application/x-ndjson"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    update.add_argument("uuid", help="Target request UUID.")
    update.add_argument("file", help="Path to new revision file.")
    update.add_argument(
        "--content-type",
        type=_content_type_arg,
        help=(
            "Override content type. Allowed: text/markdown, application/x-ndjson "
            "(aliases: markdown, md, jsonl, ndjson)."
        ),
    )

    list_cmd = subparsers.add_parser(
        "list",
        parents=[api_parent],
        help="List request UUIDs in your account",
        description="List requests via GET /api/requests?limit=&offset=",
        epilog=(
            "Example:\n"
            "  prr-gg list --limit 50 --offset 0"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    list_cmd.add_argument(
        "--limit",
        type=_positive_int,
        default=50,
        help="Page size. Server clamps to [1,100]. default: 50",
    )
    list_cmd.add_argument(
        "--offset",
        type=_non_negative_int,
        default=0,
        help="Pagination offset. default: 0",
    )

    revisions = subparsers.add_parser(
        "revisions",
        parents=[api_parent],
        help="List revision metadata for a UUID",
        description="List revisions via GET /api/requests/:uuid/revisions.",
        epilog="Example:\n  prr-gg revisions 79eb...",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    revisions.add_argument("uuid", help="Request UUID.")

    revision = subparsers.add_parser(
        "revision",
        parents=[api_parent],
        help="Get metadata for a specific revision",
        description="Get one revision via GET /api/requests/:uuid/revisions/:rev.",
        epilog="Example:\n  prr-gg revision 79eb... 3",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    revision.add_argument("uuid", help="Request UUID.")
    revision.add_argument("rev", type=_positive_int, help="Revision number (>=1).")

    delete = subparsers.add_parser(
        "delete",
        parents=[api_parent],
        help="Delete a UUID or one revision",
        description=(
            "Delete all revisions for a UUID, or one specific revision.\n"
            "This operation is irreversible."
        ),
        epilog=(
            "Examples:\n"
            "  prr-gg delete 79eb... --yes\n"
            "  prr-gg delete 79eb... --rev 3 --yes"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    delete.add_argument("uuid", help="Request UUID.")
    delete.add_argument(
        "--rev",
        type=_positive_int,
        help="Delete only this revision number.",
    )
    delete.add_argument(
        "--yes",
        action="store_true",
        help="Confirm deletion without interactive prompt.",
    )

    link = subparsers.add_parser(
        "link",
        parents=[url_parent],
        help="Generate raw/pretty share links",
        description=(
            "Build share URLs without network calls.\n"
            "Use --rev to pin a specific revision."
        ),
        epilog=(
            "Examples:\n"
            "  prr-gg link 79eb...\n"
            "  prr-gg link 79eb... --rev 2 --pretty\n"
            "  prr-gg link 79eb... --raw --json"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    link.add_argument("uuid", help="Request UUID.")
    link.add_argument("--rev", type=_positive_int, help="Revision number.")
    kind = link.add_mutually_exclusive_group()
    kind.add_argument("--pretty", action="store_true", help="Print only pretty HTML link.")
    kind.add_argument("--raw", action="store_true", help="Print only raw content link.")

    return parser


def _client_from_args(args: argparse.Namespace) -> PrrClient:
    return PrrClient(
        base_url=args.base_url,
        api_key=args.api_key,
        api_key_file=args.api_key_file,
        timeout=args.timeout,
    )


def _emit_json(payload: Any) -> None:
    print(json.dumps(payload, indent=2, sort_keys=True))


def _emit_error(message: str) -> None:
    print(f"error: {message}", file=sys.stderr)


def _emit_action(message: str) -> None:
    print(f"action: {message}", file=sys.stderr)


def _handle_error(exc: Exception) -> int:
    if isinstance(exc, PrrConfigurationError):
        message = str(exc)
        _emit_error(message)
        if "Refusing to delete without --yes" in message:
            _emit_action("re-run with --yes only after verifying UUID/revision.")
        elif "auth init" not in message:
            _emit_action("run `prr-gg --help` or `prr-gg auth init` based on the missing config.")
        return 2

    if isinstance(exc, FileNotFoundError):
        _emit_error(f"file not found: {exc.filename}")
        _emit_action("verify the path and rerun the command.")
        return 2

    if isinstance(exc, IsADirectoryError):
        _emit_error(f"expected a file but got directory: {exc.filename}")
        _emit_action("pass a path to a .md/.markdown/.jsonl/.ndjson file.")
        return 2

    if isinstance(exc, PrrAuthError):
        _emit_error(str(exc))
        _emit_action("run `prr-gg auth init` or pass `--api-key`.")
        return 3

    if isinstance(exc, PrrNotFoundError):
        _emit_error(str(exc))
        _emit_action("verify UUID/revision and ensure the API key owns that UUID.")
        return 4

    if isinstance(exc, PrrPayloadTooLargeError):
        _emit_error(str(exc))
        _emit_action(f"reduce file size below {MAX_UPLOAD_BYTES} bytes (1 MiB).")
        return 5

    if isinstance(exc, PrrRateLimitError):
        _emit_error(str(exc))
        if exc.retry_after is not None:
            _emit_action(f"wait {exc.retry_after}s and retry.")
        else:
            _emit_action("retry after a short delay.")
        return 6

    if isinstance(exc, PrrNetworkError):
        _emit_error(str(exc))
        _emit_action("check connectivity, DNS, and --base-url, then retry.")
        return 7

    if isinstance(exc, PrrApiError):
        _emit_error(str(exc))
        _emit_action("inspect status/error details and retry with corrected inputs.")
        return 8

    if isinstance(exc, PrrError):
        _emit_error(str(exc))
        _emit_action("rerun with corrected inputs or inspect logs.")
        return 9

    _emit_error(str(exc))
    _emit_action("unexpected failure; rerun with --json or inspect traceback.")
    return 10


def _command_auth_init(args: argparse.Namespace) -> int:
    client = _client_from_args(args)
    existing = PrrClient.read_api_key(args.api_key_file)
    api_key_path = str(Path(os.path.expanduser(args.api_key_file)).resolve())

    if existing and not args.force:
        if args.json:
            payload = {
                "status": "exists",
                "api_key_file": api_key_path,
                "action": "Reuse existing key. Use --force to rotate intentionally.",
            }
            if args.show_key:
                payload["api_key"] = existing
            _emit_json(payload)
        else:
            print(f"status: existing_api_key")
            print(f"api_key_file: {api_key_path}")
            if args.show_key:
                print(f"api_key: {existing}")
            print("action: reuse this key. Use `prr-gg auth init --force` to rotate.")
        return 0

    account = client.create_account(persist_to_file=True)
    if args.json:
        payload = {
            "status": "created",
            "api_key_file": api_key_path,
            "comment_for_model": account.comment_for_model,
        }
        if args.show_key:
            payload["api_key"] = account.api_key
        _emit_json(payload)
    else:
        print("status: account_created")
        print(f"api_key_file: {api_key_path}")
        if args.show_key:
            print(f"api_key: {account.api_key}")
        print("action: reuse this key for all future authenticated prr-gg commands.")
    return 0


def _command_publish(args: argparse.Namespace) -> int:
    client = _client_from_args(args)
    result = client.publish_file(args.file, content_type=args.content_type)
    payload = {
        **result.to_dict(),
        "raw_url": client.raw_url(result.uuid, rev=result.rev),
        "pretty_url": client.pretty_url(result.uuid, rev=result.rev),
    }
    if args.json:
        _emit_json(payload)
    else:
        print("status: published")
        print(f"uuid: {result.uuid}")
        print(f"rev: {result.rev}")
        print(f"content_type: {result.content_type}")
        print(f"size_bytes: {result.size_bytes}")
        print(f"sha256: {result.sha256}")
        print(f"raw_url: {payload['raw_url']}")
        print(f"pretty_url: {payload['pretty_url']}")
        print("action: share raw_url with agents, pretty_url with humans.")
    return 0


def _command_update(args: argparse.Namespace) -> int:
    client = _client_from_args(args)
    result = client.update_file(args.uuid, args.file, content_type=args.content_type)
    payload = {
        **result.to_dict(),
        "raw_url": client.raw_url(result.uuid, rev=result.rev),
        "pretty_url": client.pretty_url(result.uuid, rev=result.rev),
    }
    if args.json:
        _emit_json(payload)
    else:
        print("status: updated")
        print(f"uuid: {result.uuid}")
        print(f"rev: {result.rev}")
        print(f"content_type: {result.content_type}")
        print(f"size_bytes: {result.size_bytes}")
        print(f"sha256: {result.sha256}")
        print(f"raw_url: {payload['raw_url']}")
        print(f"pretty_url: {payload['pretty_url']}")
        print("action: distribute the new revision links if consumers need pinned history.")
    return 0


def _command_list(args: argparse.Namespace) -> int:
    client = _client_from_args(args)
    items = client.list_requests(limit=args.limit, offset=args.offset)
    if args.json:
        _emit_json([item.to_dict() for item in items])
        return 0

    if not items:
        print("status: empty")
        print("action: create your first request with `prr-gg publish <file>`.")
        return 0

    print("status: ok")
    for item in items:
        print(
            f"uuid={item.uuid} latest_rev={item.latest_rev} "
            f"latest_content_type={item.latest_content_type} "
            f"created_at={item.created_at} updated_at={item.updated_at}"
        )
    next_offset = args.offset + args.limit
    print(f"action: next page -> prr-gg list --limit {args.limit} --offset {next_offset}")
    return 0


def _command_revisions(args: argparse.Namespace) -> int:
    client = _client_from_args(args)
    revisions = client.list_revisions(args.uuid)
    if args.json:
        _emit_json([item.to_dict() for item in revisions])
        return 0

    if not revisions:
        print("status: empty")
        print("action: this UUID has no revisions.")
        return 0

    print("status: ok")
    print(f"uuid: {args.uuid}")
    for item in revisions:
        print(
            f"rev={item.rev} content_type={item.content_type} "
            f"size_bytes={item.size_bytes} sha256={item.sha256} "
            f"created_at={item.created_at}"
        )
    print("action: inspect one revision with `prr-gg revision <uuid> <rev>`.")
    return 0


def _command_revision(args: argparse.Namespace) -> int:
    client = _client_from_args(args)
    item = client.get_revision(args.uuid, args.rev)
    payload = item.to_dict()
    payload["raw_url"] = client.raw_url(args.uuid, rev=args.rev)
    payload["pretty_url"] = client.pretty_url(args.uuid, rev=args.rev)
    if args.json:
        _emit_json(payload)
        return 0

    print("status: ok")
    print(f"uuid: {args.uuid}")
    print(f"rev: {item.rev}")
    print(f"content_type: {item.content_type}")
    print(f"size_bytes: {item.size_bytes}")
    print(f"sha256: {item.sha256}")
    print(f"created_at: {item.created_at}")
    print(f"raw_url: {payload['raw_url']}")
    print(f"pretty_url: {payload['pretty_url']}")
    print("action: use raw_url/pretty_url to access this pinned revision.")
    return 0


def _command_delete(args: argparse.Namespace) -> int:
    if not args.yes:
        raise PrrConfigurationError(
            "Refusing to delete without --yes."
            " Re-run with --yes after confirming UUID/revision."
        )

    client = _client_from_args(args)
    client.delete(args.uuid, rev=args.rev)
    if args.json:
        _emit_json({"status": "deleted", "uuid": args.uuid, "rev": args.rev})
    else:
        print("status: deleted")
        print(f"uuid: {args.uuid}")
        if args.rev is not None:
            print(f"rev: {args.rev}")
        print("action: no recovery endpoint exists; republish if needed.")
    return 0


def _command_link(args: argparse.Namespace) -> int:
    client = PrrClient(base_url=args.base_url)
    raw_url = client.raw_url(args.uuid, rev=args.rev)
    pretty_url = client.pretty_url(args.uuid, rev=args.rev)

    if args.raw:
        payload: Any = {"raw_url": raw_url}
    elif args.pretty:
        payload = {"pretty_url": pretty_url}
    else:
        payload = {"raw_url": raw_url, "pretty_url": pretty_url}

    if args.json:
        _emit_json(payload)
    else:
        if "raw_url" in payload:
            print(f"raw_url: {raw_url}")
        if "pretty_url" in payload:
            print(f"pretty_url: {pretty_url}")
        print("action: share one of these links directly.")
    return 0


def run(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "auth" and args.auth_command == "init":
            return _command_auth_init(args)
        if args.command == "publish":
            return _command_publish(args)
        if args.command == "update":
            return _command_update(args)
        if args.command == "list":
            return _command_list(args)
        if args.command == "revisions":
            return _command_revisions(args)
        if args.command == "revision":
            return _command_revision(args)
        if args.command == "delete":
            return _command_delete(args)
        if args.command == "link":
            return _command_link(args)
        raise PrrConfigurationError(f"Unknown command: {args.command}")
    except Exception as exc:  # noqa: BLE001
        return _handle_error(exc)


def main(argv: Sequence[str] | None = None) -> int:
    return run(argv)


if __name__ == "__main__":
    raise SystemExit(main())
