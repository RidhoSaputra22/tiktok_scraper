from datetime import datetime, timezone
from pathlib import Path

from tiktok_comment_scraper.output_manager import OutputManager, build_video_output_stem
from tiktok_comment_scraper.schemas import Comment


def sample_comment():
    return Comment(
        video_url="https://www.tiktok.com/@abc/video/123",
        video_id="123",
        comment_id="c1",
        parent_comment_id=None,
        text="Halo",
        author_unique_id="user_a",
        author_nickname="User A",
        author_id="u1",
        like_count=1,
        reply_count=0,
        create_time="2024-01-01T00:00:00+00:00",
        is_reply=False,
        raw={},
    )


def test_build_video_output_stem_uses_url_and_title():
    stem = build_video_output_stem(
        "https://www.tiktok.com/@abc/video/123?is_copy_url=1",
        "Judul Video TikTok | TikTok",
    )
    assert stem == "abc-video-123__judul-video-tiktok"


def test_save_video_output_adds_timestamp_for_duplicate_url(tmp_path):
    manager = OutputManager(tmp_path)
    now = datetime(2026, 5, 12, 8, 0, 0, tzinfo=timezone.utc)
    url = "https://www.tiktok.com/@abc/video/123?is_copy_url=1"
    canonical_url = "https://www.tiktok.com/@abc/video/123"

    first = manager.save_video_output(
        comments=[sample_comment()],
        source_url=url,
        canonical_url=canonical_url,
        video_title="Judul Video TikTok | TikTok",
        fmt="csv",
        now=now,
    )
    second = manager.save_video_output(
        comments=[sample_comment()],
        source_url=canonical_url,
        canonical_url=canonical_url,
        video_title="Judul Video TikTok | TikTok",
        fmt="csv",
        now=now,
    )

    assert first.run_id == "abc-video-123__judul-video-tiktok"
    assert second.duplicate
    assert second.duplicate_of == first.run_id
    assert second.run_id == "abc-video-123__judul-video-tiktok__20260512-080000"
    assert Path(first.output_file).is_file()
    assert Path(second.output_file).is_file()
    assert (tmp_path / "manifest.json").is_file()
    assert manager.url_has_record("https://www.tiktok.com/@abc/video/123")
