"""Media URL extraction and basic public-host validation."""

from __future__ import annotations

import ipaddress
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

_URL_PATTERN = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)
_TRAILING_PUNCTUATION = ".,!?;:)]}"
_TRACKING_KEYS = {"fbclid", "gclid", "igsh", "igshid", "s", "si"}


def sanitize_url(value: str) -> str:
    """Validate an HTTP(S) URL and remove common tracking parameters."""
    candidate = value.strip().rstrip(_TRAILING_PUNCTUATION)
    try:
        parsed = urlsplit(candidate)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError as error:
        raise ValueError("Malformed URL.") from error

    if parsed.scheme.lower() not in {"http", "https"} or not hostname:
        raise ValueError("Only absolute HTTP(S) URLs are supported.")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("URLs containing credentials are not accepted.")

    try:
        normalized_host = hostname.rstrip(".").encode("idna").decode("ascii").lower()
        address = ipaddress.ip_address(normalized_host.strip("[]"))
    except ValueError:
        address = None
        normalized_host = hostname.rstrip(".").encode("idna").decode("ascii").lower()

    if address is not None and not address.is_global:
        raise ValueError("Private and non-public IP addresses are not accepted.")
    if normalized_host in {"localhost", "localhost.localdomain"} or "." not in normalized_host:
        raise ValueError("A public domain name is required.")
    if port is not None and not 1 <= port <= 65535:
        raise ValueError("Invalid port.")

    query = [
        (key, item)
        for key, item in parse_qsl(parsed.query, keep_blank_values=True)
        if key.lower() not in _TRACKING_KEYS and not key.lower().startswith("utm_")
    ]
    return urlunsplit(
        (
            parsed.scheme.lower(),
            parsed.netloc,
            parsed.path or "/",
            urlencode(query, doseq=True),
            "",
        )
    )


def extract_valid_url(text: str) -> str | None:
    """Return the first structurally valid URL found in a message."""
    for match in _URL_PATTERN.finditer(text):
        candidate = match.group(0).partition("](")[0]
        try:
            return sanitize_url(candidate)
        except ValueError:
            continue
    return None
