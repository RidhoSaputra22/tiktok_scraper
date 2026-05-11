import pytest
from tiktok_comment_scraper.exceptions import InvalidTikTokUrlError
from tiktok_comment_scraper.url_utils import extract_video_id, validate_tiktok_url


def test_extract_video_id():
    assert extract_video_id("https://www.tiktok.com/@abc/video/123456") == "123456"
    assert extract_video_id("https://www.tiktok.com/@abc/photo/987") == "987"
    assert extract_video_id("https://vm.tiktok.com/abc") is None


def test_validate_tiktok_url():
    validate_tiktok_url("https://www.tiktok.com/@abc/video/123")
    validate_tiktok_url("https://vm.tiktok.com/abc")
    with pytest.raises(InvalidTikTokUrlError):
        validate_tiktok_url("https://example.com/video/123")
