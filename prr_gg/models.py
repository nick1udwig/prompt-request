from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, Mapping


@dataclass(frozen=True)
class Account:
    api_key: str
    comment_for_model: str | None = None

    @classmethod
    def from_json(cls, data: Mapping[str, Any]) -> "Account":
        return cls(
            api_key=str(data["api_key"]),
            comment_for_model=(
                None if data.get("comment_for_model") is None else str(data["comment_for_model"])
            ),
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RequestRevision:
    uuid: str
    rev: int
    content_type: str
    size_bytes: int
    sha256: str
    created_at: str

    @classmethod
    def from_json(cls, data: Mapping[str, Any]) -> "RequestRevision":
        return cls(
            uuid=str(data["uuid"]),
            rev=int(data["rev"]),
            content_type=str(data["content_type"]),
            size_bytes=int(data["size_bytes"]),
            sha256=str(data["sha256"]),
            created_at=str(data["created_at"]),
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RequestListItem:
    uuid: str
    created_at: str
    updated_at: str
    latest_rev: int
    latest_content_type: str

    @classmethod
    def from_json(cls, data: Mapping[str, Any]) -> "RequestListItem":
        return cls(
            uuid=str(data["uuid"]),
            created_at=str(data["created_at"]),
            updated_at=str(data["updated_at"]),
            latest_rev=int(data["latest_rev"]),
            latest_content_type=str(data["latest_content_type"]),
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RevisionInfo:
    rev: int
    created_at: str
    content_type: str
    size_bytes: int
    sha256: str

    @classmethod
    def from_json(cls, data: Mapping[str, Any]) -> "RevisionInfo":
        return cls(
            rev=int(data["rev"]),
            created_at=str(data["created_at"]),
            content_type=str(data["content_type"]),
            size_bytes=int(data["size_bytes"]),
            sha256=str(data["sha256"]),
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
