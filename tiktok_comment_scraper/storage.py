"""Output helpers."""

from __future__ import annotations

import csv
import json
from collections.abc import Iterable
from pathlib import Path

from .schemas import Comment

OUTPUT_FIELDNAMES = [
    "video_url",
    "video_id",
    "comment_id",
    "parent_comment_id",
    "text",
    "author_unique_id",
    "author_nickname",
    "author_id",
    "like_count",
    "reply_count",
    "create_time",
    "is_reply",
]


def ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def write_json(path: str | Path, comments: Iterable[Comment], include_raw: bool = False) -> None:
    output = Path(path)
    ensure_parent(output)
    rows = [comment.to_dict(include_raw=include_raw) for comment in comments]
    output.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")


def write_jsonl(path: str | Path, comments: Iterable[Comment], include_raw: bool = False) -> None:
    output = Path(path)
    ensure_parent(output)
    with output.open("w", encoding="utf-8") as handle:
        for comment in comments:
            handle.write(json.dumps(comment.to_dict(include_raw=include_raw), ensure_ascii=False) + "\n")


def write_csv(path: str | Path, comments: Iterable[Comment]) -> None:
    output = Path(path)
    ensure_parent(output)
    rows = [comment.to_dict(include_raw=False) for comment in comments]
    with output.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=OUTPUT_FIELDNAMES)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key) for key in OUTPUT_FIELDNAMES})


def write_xlsx(path: str | Path, comments: Iterable[Comment], include_raw: bool = False) -> None:
    output = Path(path)
    ensure_parent(output)
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill
        from openpyxl.utils import get_column_letter
    except ImportError as exc:
        raise RuntimeError("Export Excel membutuhkan dependency openpyxl. Jalankan: pip install openpyxl") from exc

    fieldnames = [*OUTPUT_FIELDNAMES]
    if include_raw:
        fieldnames.append("raw")

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "comments"
    header_fill = PatternFill("solid", fgColor="E8F3F1")

    for column, fieldname in enumerate(fieldnames, start=1):
        cell = sheet.cell(row=1, column=column, value=fieldname)
        cell.font = Font(bold=True)
        cell.fill = header_fill

    for row_index, comment in enumerate(comments, start=2):
        row = comment.to_dict(include_raw=include_raw)
        for column, fieldname in enumerate(fieldnames, start=1):
            value = row.get(fieldname)
            if isinstance(value, (dict, list)):
                value = json.dumps(value, ensure_ascii=False)
            sheet.cell(row=row_index, column=column, value=value)

    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    for column, fieldname in enumerate(fieldnames, start=1):
        width = max(12, min(52, len(fieldname) + 4))
        if fieldname in {"text", "video_url"}:
            width = 52
        elif fieldname in {"author_unique_id", "author_nickname", "create_time"}:
            width = 24
        sheet.column_dimensions[get_column_letter(column)].width = width

    workbook.save(output)


def write_output(path: str | Path, comments: Iterable[Comment], fmt: str, include_raw: bool = False) -> None:
    fmt = fmt.lower().strip()
    if fmt == "csv":
        write_csv(path, comments)
    elif fmt == "json":
        write_json(path, comments, include_raw=include_raw)
    elif fmt == "jsonl":
        write_jsonl(path, comments, include_raw=include_raw)
    elif fmt in {"xlsx", "excel"}:
        write_xlsx(path, comments, include_raw=include_raw)
    else:
        raise ValueError(f"Format tidak didukung: {fmt}")
