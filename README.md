# TikTok Comment Scraper

Project ini mengambil komentar dari **link video TikTok yang kamu berikan** memakai browser Playwright normal. Project ini **tidak memakai TikTok API resmi** dan **tidak berisi bypass captcha/login, proxy rotation, atau teknik menghindari proteksi TikTok**.

Jika TikTok meminta login, captcha, cookie consent, atau challenge lain, jalankan dalam mode browser terlihat dan selesaikan manual.

## Fitur

- Input satu URL TikTok atau file berisi banyak URL.
- Panel web Flask untuk menjalankan scrape dari browser.
- Panel menampilkan job queue, live comments, progress scrape, dan debug event saat scraper berjalan.
- Manajemen output per video di `output/videos`, lengkap dengan `metadata.json` dan `manifest.json`.
- Nama output memakai slug URL dan title video TikTok; kalau link yang sama dipakai lagi, output baru diberi timestamp.
- Export komentar ke CSV, Excel XLSX, JSON, atau JSONL.
- Mengambil komentar dari response network dan HTML DOM yang sudah render, jadi komentar yang sudah terlihat di panel dapat tetap diparse walau bentuk response berubah.
- Browser profile persisten di `.browser-data/tiktok`, jadi login manual dapat tersimpan untuk run berikutnya.
- Modular: parser, browser, scraper, storage, CLI terpisah.
- Aman untuk dikembangkan lanjut dengan Codex karena struktur dan aturan kerja ditulis di `docs/CODEX.md`.

## Instalasi cepat

### Linux/macOS

```bash
chmod +x run.sh
./run.sh
```

### Windows Git Bash / WSL

```bash
bash run.sh
```

### Windows CMD

```bat
run.bat
```

### Windows PowerShell

```powershell
.\run.ps1
```

Script akan otomatis membuat virtualenv, install dependency, dan install Chromium Playwright.

## Scrape satu video

```bash
./run.sh scrape \
  --url "https://www.tiktok.com/@username/video/1234567890123456789" \
  --max-comments 100 \
  --format csv
```

Windows CMD:

```bat
run.bat scrape --url "https://www.tiktok.com/@username/video/1234567890123456789" --max-comments 100 --format csv
```

Secara default output dibuat otomatis di `output/videos/<url-slug>__<title-slug>/`. Jika tetap ingin path manual, gunakan `--output output/comments.csv`.

## Scrape banyak URL

Edit `examples/urls.txt`, satu URL per baris. Lalu jalankan:

```bash
./run.sh batch --input examples/urls.txt --output-dir output/videos --max-comments 100
```

## Panel web

Jalankan server Flask:

```bash
./run.sh web --host 127.0.0.1 --port 5000
```

Buka `http://127.0.0.1:5000`, masukkan URL TikTok, lalu pantau job dan output dari tabel panel.

Saat kamu mengubah file Python, HTML, CSS, atau JS, restart server agar perubahan terbaca:

```bash
./run.sh restart-server --host 127.0.0.1 --port 5001
```

Ganti `5001` dengan port panel yang sedang kamu pakai.

Windows PowerShell:

```powershell
.\run.ps1 restart-server --host 127.0.0.1 --port 5001
```

Windows CMD:

```bat
run.bat restart-server --host 127.0.0.1 --port 5001
```

Output panel memakai folder yang sama dengan CLI:

```text
output/videos/
  manifest.json
  username-video-123__judul-video/
    username-video-123__judul-video.csv
    metadata.json
```

## Opsi penting

| Opsi | Fungsi |
|---|---|
| `--max-comments 100` | Batas maksimal komentar per video. |
| `--manual-wait 30` | Waktu tunggu setelah halaman dibuka agar kamu bisa login/captcha manual. |
| `--include-replies` | Sertakan reply jika TikTok memuatnya. Default hanya top-level comments. |
| `--include-raw` | Sertakan raw payload atau potongan HTML komentar untuk output JSON, JSONL, atau XLSX. |
| `--format csv/xlsx/json/jsonl` | Format output. |
| `--output-dir output/videos` | Folder manajemen output otomatis. |
| `--output output/comments.csv` | Path manual untuk satu run CLI. |
| `--headless` | Jalankan browser tanpa UI. Tidak disarankan untuk run pertama. |
| `--user-data-dir .browser-data/tiktok` | Lokasi browser profile persisten. |
| `--locale id-ID` | Locale browser. |

## Output CSV

Kolom default:

- `video_url`
- `video_id`
- `comment_id`
- `parent_comment_id`
- `text`
- `author_unique_id`
- `author_nickname`
- `author_id`
- `like_count`
- `reply_count`
- `create_time`
- `is_reply`

## Troubleshooting

### Tidak ada komentar terkumpul

Coba:

```bash
./run.sh scrape --url "URL" --max-comments 50 --manual-wait 60 --output output/comments.csv
```

Lalu di browser yang terbuka:

1. login jika diminta,
2. selesaikan captcha jika ada,
3. buka panel komentar jika tidak terbuka otomatis,
4. biarkan script scroll.

### Browser tidak terbuka

Jalankan install manual:

```bash
python -m playwright install chromium
```

### Data kurang lengkap

TikTok memuat komentar secara dinamis, dan komentar bisa berbeda tergantung region, login state, usia akun, koneksi, video privacy, serta UI eksperimen. Naikkan `--max-comments`, `--idle-rounds`, dan `--manual-wait`.

Scraper sekarang juga membaca HTML yang sudah render setelah panel komentar terbuka dan setelah tiap scroll. Jika komentar terlihat di browser tetapi output masih kosong, buka panel komentar secara manual saat `--manual-wait` berjalan, lalu biarkan script melanjutkan scroll.

## Batasan etis dan legal

Gunakan hanya untuk komentar yang dapat kamu akses secara sah. Jangan scraping komentar private, jangan bypass proteksi, jangan spam request, dan jangan menyimpan data personal lebih dari yang diperlukan. Lihat `docs/LEGAL_AND_SAFETY.md`.
