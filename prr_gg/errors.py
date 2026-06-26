from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


class PrrError(Exception):
    """Base exception for the prr.gg SDK."""


class PrrConfigurationError(PrrError):
    """Raised when local configuration is missing or invalid."""


@dataclass
class PrrApiError(PrrError):
    status_code: int
    error: str
    message: Optional[str]
    retry_after: Optional[int]
    url: str

    def __str__(self) -> str:
        summary = f"HTTP {self.status_code} ({self.error}) for {self.url}"
        if self.message:
            return f"{summary}: {self.message}"
        return summary


class PrrAuthError(PrrApiError):
    pass


class PrrNotFoundError(PrrApiError):
    pass


class PrrPayloadTooLargeError(PrrApiError):
    pass


class PrrRateLimitError(PrrApiError):
    pass


class PrrNetworkError(PrrError):
    pass
