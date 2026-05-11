"""Data models used by the scraper."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any


@dataclass(slots=True)
class Comment:
    """Normalized TikTok comment record."""

    video_url: str
    video_id: str | None
    comment_id: str | None
    parent_comment_id: str | None
    text: str
    author_unique_id: str | None
    author_nickname: str | None
    author_id: str | None
    like_count: int | None
    reply_count: int | None
    create_time: str | None
    is_reply: bool
    raw: dict[str, Any]

    def to_dict(self, include_raw: bool = False) -> dict[str, Any]:
        """Return a JSON/CSV-friendly dict."""
        data = asdict(self)
        if not include_raw:
            data.pop("raw", None)
        return data


def unix_to_iso(value: Any) -> str | None:
    """Convert TikTok unix timestamp-like values to ISO-8601 UTC."""
    if value in (None, "", 0, "0"):
        return None
    try:
        seconds = int(value)
    except (TypeError, ValueError):
        return str(value)
    try:
        return datetime.fromtimestamp(seconds, tz=timezone.utc).isoformat()
    except (OverflowError, OSError, ValueError):
        return str(value)
