import csv
import json

from openpyxl import load_workbook
from tiktok_comment_scraper.schemas import Comment
from tiktok_comment_scraper.storage import write_csv, write_jsonl, write_xlsx


def sample_comment():
    return Comment(
        video_url="url",
        video_id="v1",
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
        raw={"secret": "raw"},
    )


def test_write_csv(tmp_path):
    output = tmp_path / "comments.csv"
    write_csv(output, [sample_comment()])
    with output.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert rows[0]["text"] == "Halo"
    assert "raw" not in rows[0]


def test_write_jsonl_with_raw(tmp_path):
    output = tmp_path / "comments.jsonl"
    write_jsonl(output, [sample_comment()], include_raw=True)
    row = json.loads(output.read_text(encoding="utf-8").strip())
    assert row["raw"] == {"secret": "raw"}


def test_write_xlsx(tmp_path):
    output = tmp_path / "comments.xlsx"
    write_xlsx(output, [sample_comment()], include_raw=True)
    workbook = load_workbook(output)
    sheet = workbook["comments"]
    assert sheet["A1"].value == "video_url"
    assert sheet["E2"].value == "Halo"
    assert sheet["M1"].value == "raw"
    assert json.loads(sheet["M2"].value) == {"secret": "raw"}
