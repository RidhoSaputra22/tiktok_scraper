# CODEX.md - Panduan Pengembangan Lanjut

Gunakan dokumen ini sebagai konteks ketika meminta Codex / AI coding agent mengembangkan project.

## Tujuan project

Mengambil komentar dari link video TikTok yang diberikan user menggunakan browser Playwright normal, lalu mengekspor hasil ke CSV/JSON/JSONL.

## Batasan wajib

- Jangan menambahkan TikTok API resmi.
- Jangan menambahkan bypass captcha, bypass login, stealth plugin, proxy rotation, atau teknik menghindari rate limit.
- Jangan mengambil data private atau data yang tidak terlihat oleh user di browser normal.
- Jangan mendownload video/audio.
- Jangan mengirim data komentar ke layanan eksternal tanpa izin eksplisit.

## Preferensi teknis

- Python 3.10+.
- Playwright async API.
- Modul kecil dan testable.
- Parser harus defensif karena struktur JSON TikTok sering berubah.
- Export harus stabil dan mudah diolah spreadsheet.
- Hindari dependency berat kecuali benar-benar perlu.

## Definition of Done

Sebuah perubahan dianggap selesai jika:

1. CLI tetap bisa dijalankan dengan `python -m tiktok_comment_scraper`.
2. Unit test parser dan storage lolos.
3. README diperbarui jika ada opsi CLI baru.
4. Tidak ada fitur bypass proteksi platform.
5. Output CSV tetap backward-compatible, kecuali ada alasan kuat.

## Task contoh untuk Codex

### Tambah kolom baru

> Tambahkan kolom `author_avatar_url` dari raw payload jika tersedia. Update schema, parser, storage CSV, dan unit test.

### Tambah resume batch

> Tambahkan opsi `--skip-existing` pada command batch agar URL yang output-nya sudah ada tidak di-scrape ulang.

### Tambah anonymizer

> Tambahkan command `anonymize` yang membaca CSV dan mengganti author id/username dengan hash salted lokal.

## Area yang kemungkinan sering berubah

- Selector tombol/panel komentar di `scraper._try_open_comments()`.
- Bentuk payload response komentar di `parser.py`.
- Cara TikTok memuat reply comments.

## Jangan lakukan ini

- Jangan memakai library stealth.
- Jangan menyimpan cookie/session ke repo.
- Jangan hard-code akun/password.
- Jangan membuat loop request cepat ke endpoint internal.
- Jangan mengabaikan captcha atau login prompt.
