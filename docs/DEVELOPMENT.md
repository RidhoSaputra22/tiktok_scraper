# Development Guide

## Setup manual

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m playwright install chromium
```

Windows PowerShell:

```powershell
python -m venv .venv
. .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m playwright install chromium
```

## Jalankan CLI lokal

```bash
python -m tiktok_comment_scraper scrape --url "URL" --max-comments 50 --output output/comments.csv
```

## Test

```bash
pytest
```

## Lint

```bash
ruff check .
```

## Struktur modul

- `browser.py`: setup Playwright persistent browser.
- `scraper.py`: workflow buka URL, scroll, dengarkan response jaringan.
- `parser.py`: ekstraksi komentar dari payload JSON TikTok yang berubah-ubah dan HTML DOM yang sudah render.
- `schemas.py`: model data komentar.
- `storage.py`: export CSV/JSON/JSONL.
- `cli.py`: command-line interface.
- `url_utils.py`: validasi dan ekstraksi video ID.

## Strategi parser

Parser JSON mencari dict yang memiliki pola komentar: ID, teks, dan data user. Parser HTML membaca DOM yang sudah render dari Playwright, mencari wrapper komentar, lalu mengambil username, teks komentar, like count, reply count, dan waktu yang terlihat bila tersedia. Ini lebih tahan terhadap perubahan struktur dibanding hard-code satu path JSON saja.

Jika TikTok mengubah payload:

1. Jalankan dengan `--log-level DEBUG`.
2. Tambahkan sample payload anonim ke test fixture.
3. Update `parser.extract_comments()` atau `parser.extract_comments_from_rendered_html()` dan tambahkan unit test.
4. Jangan menambahkan bypass captcha/proxy/stealth.
