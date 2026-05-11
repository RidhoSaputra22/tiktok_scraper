"""Managed per-video output paths and metadata."""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote, urlparse

from .schemas import Comment
from .storage import ensure_parent, write_output
from .url_utils import extract_video_id

MANIFEST_NAME = "manifest.json"
METADATA_NAME = "metadata.json"


@dataclass(slots=True)
class OutputRecord:
    """One saved scrape run."""

    run_id: str
    source_url: str
    canonical_url: str | None
    video_title: str | None
    output_format: str
    output_file: str
    output_dir: str
    comment_count: int
    created_at: str
    duplicate: bool = False
    duplicate_of: str | None = None
    include_raw: bool = False

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


class OutputManager:
    """Create stable, readable output folders while tracking used URLs."""

    def __init__(self, root: str | Path = "output/videos") -> None:
        self.root = Path(root)
        self.manifest_path = self.root / MANIFEST_NAME

    def list_records(self) -> list[OutputRecord]:
        data = _read_json(self.manifest_path)
        raw_records = data.get("records", []) if isinstance(data, dict) else []
        records: list[OutputRecord] = []
        for raw in raw_records:
            if not isinstance(raw, dict):
                continue
            try:
                records.append(OutputRecord(**raw))
            except TypeError:
                continue
        return sorted(records, key=lambda record: record.created_at, reverse=True)

    def url_has_record(self, url: str) -> bool:
        return self.find_duplicate(url) is not None

    def find_duplicate(self, source_url: str, canonical_url: str | None = None) -> OutputRecord | None:
        target_keys = {key for key in (_normalize_url_key(source_url), _normalize_url_key(canonical_url)) if key}
        if not target_keys:
            return None

        for record in self.list_records():
            record_keys = {
                key
                for key in (
                    _normalize_url_key(record.source_url),
                    _normalize_url_key(record.canonical_url),
                )
                if key
            }
            if target_keys & record_keys:
                return record
        return None

    def save_video_output(
        self,
        *,
        comments: Iterable[Comment],
        source_url: str,
        canonical_url: str | None,
        video_title: str | None,
        fmt: str,
        include_raw: bool = False,
        now: datetime | None = None,
    ) -> OutputRecord:
        comments_list = list(comments)
        fmt = fmt.lower().strip()
        now = now or datetime.now().astimezone()
        created_at = now.replace(microsecond=0).isoformat()
        timestamp = now.strftime("%Y%m%d-%H%M%S")

        duplicate = self.find_duplicate(source_url, canonical_url)
        base_stem = build_video_output_stem(canonical_url or source_url, video_title)
        stem = f"{base_stem}__{timestamp}" if duplicate else base_stem
        stem = self._available_stem(stem, timestamp)

        output_dir = self.root / stem
        output_path = output_dir / f"{stem}.{fmt}"
        metadata_path = output_dir / METADATA_NAME
        run_id = stem

        write_output(output_path, comments_list, fmt, include_raw=include_raw)
        record = OutputRecord(
            run_id=run_id,
            source_url=source_url,
            canonical_url=canonical_url,
            video_title=clean_video_title(video_title),
            output_format=fmt,
            output_file=str(output_path),
            output_dir=str(output_dir),
            comment_count=len(comments_list),
            created_at=created_at,
            duplicate=duplicate is not None,
            duplicate_of=duplicate.run_id if duplicate else None,
            include_raw=include_raw,
        )
        _write_json(metadata_path, record.to_dict())
        self._append_record(record)
        return record

    def _available_stem(self, preferred_stem: str, timestamp: str) -> str:
        stem = preferred_stem
        if not (self.root / stem).exists():
            return stem

        if not stem.endswith(timestamp):
            stem = f"{stem}__{timestamp}"
        if not (self.root / stem).exists():
            return stem

        for index in range(2, 1000):
            candidate = f"{stem}-{index}"
            if not (self.root / candidate).exists():
                return candidate
        raise RuntimeError("Tidak bisa membuat nama output unik setelah 999 percobaan.")

    def _append_record(self, record: OutputRecord) -> None:
        records = [item.to_dict() for item in self.list_records()]
        records.append(record.to_dict())
        records.sort(key=lambda item: str(item.get("created_at", "")), reverse=True)
        _write_json(self.manifest_path, {"records": records})


def build_video_output_stem(url: str, video_title: str | None = None) -> str:
    """Build a readable filename stem from the TikTok URL and title."""
    url_part = build_url_slug(url)
    title = clean_video_title(video_title)
    title_part = slugify_filename(title, max_length=90) if title else ""
    if title_part:
        return _trim_stem(f"{url_part}__{title_part}", max_length=180)
    return _trim_stem(url_part, max_length=180)


def build_url_slug(url: str) -> str:
    parsed = urlparse(url)
    parts = [unquote(part) for part in parsed.path.split("/") if part]
    username = next((part[1:] for part in parts if part.startswith("@") and len(part) > 1), "")
    video_id = extract_video_id(url) or next((part for part in reversed(parts) if part.isdigit()), "")
    media_kind = "photo" if "/photo/" in parsed.path else "video"

    if username and video_id:
        return slugify_filename(f"{username}-{media_kind}-{video_id}", max_length=90)
    if video_id:
        return slugify_filename(f"{media_kind}-{video_id}", max_length=90)
    if parts:
        host = parsed.netloc.lower().replace("www.", "")
        return slugify_filename("-".join([host, *parts]), max_length=90)
    return slugify_filename(parsed.netloc or "tiktok-video", max_length=90)


def clean_video_title(value: str | None) -> str | None:
    if not value:
        return None
    text = re.sub(r"\s+", " ", value.replace("\xa0", " ")).strip()
    text = re.sub(r"\s+\|\s+TikTok\s*$", "", text, flags=re.IGNORECASE).strip()
    text = re.sub(r"^TikTok\s*-\s*", "", text, flags=re.IGNORECASE).strip()
    if not text or text.lower() in {"make your day", "tiktok"}:
        return None
    return text


def slugify_filename(value: str, max_length: int = 120) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", ascii_text).strip("-").lower()
    slug = re.sub(r"-{2,}", "-", slug)
    if not slug:
        slug = "tiktok-video"
    return slug[:max_length].strip("-") or "tiktok-video"


def _trim_stem(value: str, max_length: int) -> str:
    if len(value) <= max_length:
        return value
    return value[:max_length].strip("-_") or "tiktok-video"


def _normalize_url_key(url: str | None) -> str | None:
    if not url:
        return None
    parsed = urlparse(url.strip())
    host = parsed.netloc.lower().split(":", 1)[0]
    path = re.sub(r"/+", "/", parsed.path).rstrip("/")
    if not host and not path:
        return None
    return f"{host}{path}"


def _read_json(path: Path) -> dict[str, object]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_json(path: Path, data: dict[str, object]) -> None:
    ensure_parent(path)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
