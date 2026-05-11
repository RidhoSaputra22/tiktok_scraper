"""URL helpers."""

from __future__ import annotations

import re
from urllib.parse import urlparse

from .exceptions import InvalidTikTokUrlError

_VIDEO_ID_RE = re.compile(r"/(?:video|photo)/(\d+)")
_SHORT_HOSTS = {"vm.tiktok.com", "vt.tiktok.com"}
_ALLOWED_HOST_SUFFIXES = ("tiktok.com", "tiktokv.com")


def looks_like_tiktok_url(url: str) -> bool:
    """Return True when the host is TikTok-like."""
    parsed = urlparse(url)
    host = (parsed.netloc or "").lower().split(":", 1)[0]
    return host in _SHORT_HOSTS or any(host == suffix or host.endswith(f".{suffix}") for suffix in _ALLOWED_HOST_SUFFIXES)


def extract_video_id(url: str) -> str | None:
    """Extract a TikTok video/photo ID from a canonical URL when present."""
    match = _VIDEO_ID_RE.search(url)
    return match.group(1) if match else None


def validate_tiktok_url(url: str) -> None:
    """Raise when URL does not look like a TikTok URL."""
    if not looks_like_tiktok_url(url):
        raise InvalidTikTokUrlError(f"URL tidak terlihat seperti link TikTok: {url}")
