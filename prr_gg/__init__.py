"""CLI/SDK for Prompt Request (prr.gg)."""

from ._version import __version__
from .client import PrrClient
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
from .models import Account, RequestListItem, RequestRevision, RevisionInfo

__all__ = [
    "Account",
    "PrrApiError",
    "PrrAuthError",
    "PrrConfigurationError",
    "PrrClient",
    "PrrError",
    "PrrNetworkError",
    "PrrNotFoundError",
    "PrrPayloadTooLargeError",
    "PrrRateLimitError",
    "RequestListItem",
    "RequestRevision",
    "RevisionInfo",
    "__version__",
]
