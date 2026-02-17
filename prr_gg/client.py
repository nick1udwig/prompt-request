from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional
from urllib import error as urllib_error
from urllib import parse as urllib_parse
from urllib import request as urllib_request

from .errors import (
    PrrApiError,
    PrrAuthError,
    PrrConfigurationError,
    PrrNetworkError,
    PrrNotFoundError,
    PrrPayloadTooLargeError,
    PrrRateLimitError,
)
from .models import Account, RequestListItem, RequestRevision, RevisionInfo

DEFAULT_BASE_URL = "https://prr.gg"
DEFAULT_API_KEY_FILE = "~/.prompt-request/.api-key"
DEFAULT_TIMEOUT_SECS = 20.0
MAX_UPLOAD_BYTES = 1_048_576

_CONTENT_TYPE_ALIASES = {
    "text/markdown": "text/markdown",
    "text/x-markdown": "text/markdown",
    "markdown": "text/markdown",
    "md": "text/markdown",
    "application/x-ndjson": "application/x-ndjson",
    "application/jsonl": "application/x-ndjson",
    "application/jsonlines": "application/x-ndjson",
    "jsonl": "application/x-ndjson",
    "ndjson": "application/x-ndjson",
}


def normalize_content_type(content_type: str) -> str:
    key = content_type.strip().lower()
    if key in _CONTENT_TYPE_ALIASES:
        return _CONTENT_TYPE_ALIASES[key]
    raise ValueError(
        "Unsupported content type. Use text/markdown or application/x-ndjson "
        "(aliases: markdown, md, jsonl, ndjson)."
    )


def detect_content_type(path: str | os.PathLike[str]) -> Optional[str]:
    suffix = Path(path).suffix.lower()
    if suffix in {".md", ".markdown"}:
        return "text/markdown"
    if suffix in {".jsonl", ".ndjson"}:
        return "application/x-ndjson"
    return None


def _expand_path(path: str | os.PathLike[str]) -> str:
    return os.path.abspath(os.path.expanduser(str(path)))


def _retry_after(headers: Mapping[str, str]) -> Optional[int]:
    value = headers.get("retry-after")
    if value is None:
        return None
    try:
        return int(value)
    except ValueError:
        return None


class PrrClient:
    def __init__(
        self,
        *,
        base_url: str = DEFAULT_BASE_URL,
        api_key: Optional[str] = None,
        api_key_file: str | os.PathLike[str] = DEFAULT_API_KEY_FILE,
        timeout: float = DEFAULT_TIMEOUT_SECS,
        user_agent: str = "prr-gg/0.1.0",
    ) -> None:
        cleaned_base = base_url.strip().rstrip("/")
        if not cleaned_base:
            raise PrrConfigurationError("base_url cannot be empty")

        self.base_url = cleaned_base
        self.api_key = api_key.strip() if api_key else None
        self.api_key_file = _expand_path(api_key_file)
        self.timeout = float(timeout)
        self.user_agent = user_agent

    @staticmethod
    def read_api_key(api_key_file: str | os.PathLike[str]) -> Optional[str]:
        path = _expand_path(api_key_file)
        try:
            with open(path, "r", encoding="utf-8") as f:
                key = f.read().strip()
        except FileNotFoundError:
            return None
        if not key:
            return None
        return key

    @staticmethod
    def write_api_key(api_key: str, api_key_file: str | os.PathLike[str]) -> None:
        path = _expand_path(api_key_file)
        directory = os.path.dirname(path)
        if directory:
            os.makedirs(directory, mode=0o700, exist_ok=True)

        tmp = f"{path}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(api_key.strip())
            f.write("\n")

        os.chmod(tmp, 0o600)
        os.replace(tmp, path)

    def ensure_api_key(self, *, create_if_missing: bool = False) -> str:
        if self.api_key:
            return self.api_key

        key = self.read_api_key(self.api_key_file)
        if key:
            self.api_key = key
            return key

        if create_if_missing:
            account = self.create_account(persist_to_file=True)
            return account.api_key

        raise PrrConfigurationError(
            f"No API key found. Expected file: {self.api_key_file}. "
            "Run `prr-gg auth init` or set PRR_API_KEY."
        )

    def create_account(self, *, persist_to_file: bool = True) -> Account:
        payload = self._request_json(
            "POST",
            "/api/accounts",
            expected_statuses=(201,),
            auth=False,
        )
        account = Account.from_json(payload)
        self.api_key = account.api_key
        if persist_to_file:
            self.write_api_key(account.api_key, self.api_key_file)
        return account

    def publish_bytes(self, data: bytes, *, content_type: str) -> RequestRevision:
        if len(data) > MAX_UPLOAD_BYTES:
            raise PrrPayloadTooLargeError(
                status_code=413,
                error="payload_too_large",
                message=(
                    f"Payload is {len(data)} bytes. Max allowed is {MAX_UPLOAD_BYTES} bytes."
                ),
                retry_after=None,
                url=self._url("/api/requests"),
            )

        canonical = normalize_content_type(content_type)
        payload = self._request_json(
            "POST",
            "/api/requests",
            data=data,
            headers={"content-type": canonical},
            expected_statuses=(201,),
            auth=True,
        )
        return RequestRevision.from_json(payload)

    def publish_file(
        self,
        path: str | os.PathLike[str],
        *,
        content_type: Optional[str] = None,
    ) -> RequestRevision:
        file_path = _expand_path(path)
        with open(file_path, "rb") as f:
            data = f.read()

        canonical = normalize_content_type(content_type) if content_type else detect_content_type(file_path)
        if not canonical:
            raise PrrConfigurationError(
                "Could not infer content type from file extension. "
                "Use --content-type text/markdown or --content-type application/x-ndjson."
            )

        return self.publish_bytes(data, content_type=canonical)

    def update_file(
        self,
        uuid: str,
        path: str | os.PathLike[str],
        *,
        content_type: Optional[str] = None,
    ) -> RequestRevision:
        file_path = _expand_path(path)
        with open(file_path, "rb") as f:
            data = f.read()

        canonical = normalize_content_type(content_type) if content_type else detect_content_type(file_path)
        if not canonical:
            raise PrrConfigurationError(
                "Could not infer content type from file extension. "
                "Use --content-type text/markdown or --content-type application/x-ndjson."
            )
        if len(data) > MAX_UPLOAD_BYTES:
            raise PrrPayloadTooLargeError(
                status_code=413,
                error="payload_too_large",
                message=(
                    f"Payload is {len(data)} bytes. Max allowed is {MAX_UPLOAD_BYTES} bytes."
                ),
                retry_after=None,
                url=self._url(f"/api/requests/{urllib_parse.quote(uuid, safe='')}"),
            )

        payload = self._request_json(
            "PUT",
            f"/api/requests/{urllib_parse.quote(uuid, safe='')}",
            data=data,
            headers={"content-type": canonical},
            expected_statuses=(201,),
            auth=True,
        )
        return RequestRevision.from_json(payload)

    def list_requests(self, *, limit: int = 50, offset: int = 0) -> list[RequestListItem]:
        query = urllib_parse.urlencode({"limit": int(limit), "offset": int(offset)})
        payload = self._request_json(
            "GET",
            f"/api/requests?{query}",
            expected_statuses=(200,),
            auth=True,
        )
        return [RequestListItem.from_json(item) for item in payload]

    def list_revisions(self, uuid: str) -> list[RevisionInfo]:
        payload = self._request_json(
            "GET",
            f"/api/requests/{urllib_parse.quote(uuid, safe='')}/revisions",
            expected_statuses=(200,),
            auth=True,
        )
        return [RevisionInfo.from_json(item) for item in payload]

    def get_revision(self, uuid: str, rev: int) -> RevisionInfo:
        payload = self._request_json(
            "GET",
            f"/api/requests/{urllib_parse.quote(uuid, safe='')}/revisions/{int(rev)}",
            expected_statuses=(200,),
            auth=True,
        )
        return RevisionInfo.from_json(payload)

    def delete(self, uuid: str, *, rev: Optional[int] = None) -> None:
        path = f"/api/requests/{urllib_parse.quote(uuid, safe='')}"
        if rev is not None:
            path = f"{path}?{urllib_parse.urlencode({'rev': int(rev)})}"
        self._request_json(
            "DELETE",
            path,
            expected_statuses=(204,),
            auth=True,
        )

    def raw_url(self, uuid: str, *, rev: Optional[int] = None) -> str:
        path = f"/{urllib_parse.quote(uuid, safe='')}"
        if rev is not None:
            path = f"{path}?{urllib_parse.urlencode({'rev': int(rev)})}"
        return self._url(path)

    def pretty_url(self, uuid: str, *, rev: Optional[int] = None) -> str:
        path = f"/h/{urllib_parse.quote(uuid, safe='')}"
        if rev is not None:
            path = f"{path}?{urllib_parse.urlencode({'rev': int(rev)})}"
        return self._url(path)

    def _request_json(
        self,
        method: str,
        path: str,
        *,
        data: Optional[bytes] = None,
        headers: Optional[Mapping[str, str]] = None,
        expected_statuses: Iterable[int],
        auth: bool,
    ) -> Any:
        status, response_headers, body, url = self._request(
            method,
            path,
            data=data,
            headers=headers,
            auth=auth,
        )
        if status not in set(expected_statuses):
            raise PrrApiError(
                status_code=status,
                error="unexpected_status",
                message=(
                    f"Unexpected status {status}. Expected one of "
                    f"{sorted(set(expected_statuses))}."
                ),
                retry_after=_retry_after(response_headers),
                url=url,
            )

        if not body:
            return None

        try:
            return json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise PrrApiError(
                status_code=status,
                error="invalid_json",
                message="Server response was not valid JSON.",
                retry_after=_retry_after(response_headers),
                url=url,
            ) from exc

    def _request(
        self,
        method: str,
        path: str,
        *,
        data: Optional[bytes],
        headers: Optional[Mapping[str, str]],
        auth: bool,
    ) -> tuple[int, dict[str, str], bytes, str]:
        url = self._url(path)
        request_headers = {"accept": "application/json", "user-agent": self.user_agent}
        if headers:
            for key, value in headers.items():
                request_headers[key.lower()] = value

        if auth:
            key = self.ensure_api_key(create_if_missing=False)
            request_headers["authorization"] = f"Bearer {key}"

        req = urllib_request.Request(
            url=url,
            data=data,
            headers=request_headers,
            method=method.upper(),
        )

        try:
            with urllib_request.urlopen(req, timeout=self.timeout) as resp:
                body = resp.read()
                response_headers = {k.lower(): v for k, v in resp.headers.items()}
                return int(resp.status), response_headers, body, url
        except urllib_error.HTTPError as exc:
            body = exc.read()
            raise self._http_error_from_exception(exc, body, url) from exc
        except urllib_error.URLError as exc:
            reason = getattr(exc, "reason", str(exc))
            raise PrrNetworkError(
                f"Network error for {method.upper()} {url}: {reason}"
            ) from exc

    def _http_error_from_exception(
        self,
        exc: urllib_error.HTTPError,
        body: bytes,
        url: str,
    ) -> PrrApiError:
        status = int(exc.code)
        headers = {k.lower(): v for k, v in (exc.headers.items() if exc.headers else [])}
        retry_after = _retry_after(headers)

        parsed_error = "http_error"
        parsed_message: Optional[str] = None
        if body:
            try:
                payload = json.loads(body.decode("utf-8"))
                if isinstance(payload, dict):
                    if payload.get("error") is not None:
                        parsed_error = str(payload.get("error"))
                    if payload.get("message") is not None:
                        parsed_message = str(payload.get("message"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                text = body.decode("utf-8", errors="replace").strip()
                if text:
                    parsed_message = text[:500]

        if status == 401:
            return PrrAuthError(
                status_code=status,
                error=parsed_error,
                message=parsed_message or "Unauthorized. Check API key.",
                retry_after=retry_after,
                url=url,
            )
        if status == 404:
            return PrrNotFoundError(
                status_code=status,
                error=parsed_error,
                message=parsed_message or "Resource not found.",
                retry_after=retry_after,
                url=url,
            )
        if status == 413:
            return PrrPayloadTooLargeError(
                status_code=status,
                error=parsed_error,
                message=(
                    parsed_message
                    or f"Payload too large. Max upload size is {MAX_UPLOAD_BYTES} bytes."
                ),
                retry_after=retry_after,
                url=url,
            )
        if status == 429:
            return PrrRateLimitError(
                status_code=status,
                error=parsed_error,
                message=parsed_message or "Rate limited.",
                retry_after=retry_after,
                url=url,
            )
        return PrrApiError(
            status_code=status,
            error=parsed_error,
            message=parsed_message,
            retry_after=retry_after,
            url=url,
        )

    def _url(self, path: str) -> str:
        if not path.startswith("/"):
            path = f"/{path}"
        return f"{self.base_url}{path}"
