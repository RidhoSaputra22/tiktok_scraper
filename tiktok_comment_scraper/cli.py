"""Command-line interface."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from .exceptions import InvalidTikTokUrlError, NoCommentsFoundError, ScraperError
from .output_manager import OutputManager
from .scraper import ScrapeOptions, scrape_video_sync
from .storage import write_output


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tiktok-comment-scraper",
        description="Scrape public TikTok video comments from provided URLs using a normal Playwright browser session.",
    )
    parser.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"])

    subparsers = parser.add_subparsers(dest="command", required=True)

    scrape = subparsers.add_parser("scrape", help="Scrape comments from one TikTok video URL")
    scrape.add_argument("--url", required=True, help="TikTok video/photo URL")
    scrape.add_argument("--max-comments", type=int, default=100, help="Maximum comments to collect")
    scrape.add_argument("--output", default=None, help="Manual output path. Default: managed per-video output.")
    scrape.add_argument("--output-dir", default="output/videos", help="Managed output directory")
    scrape.add_argument("--format", default="csv", choices=["csv", "xlsx", "json", "jsonl"], help="Output format")
    scrape.add_argument("--include-replies", action="store_true", help="Include reply comments when TikTok loads them")
    scrape.add_argument("--include-raw", action="store_true", help="Include raw payload/HTML in JSON/JSONL/XLSX output")
    scrape.add_argument("--headless", action="store_true", help="Run browser in headless mode. Not recommended for first run.")
    scrape.add_argument("--user-data-dir", default=".browser-data/tiktok", help="Persistent browser profile directory")
    scrape.add_argument("--manual-wait", type=int, default=20, help="Seconds to wait for manual login/captcha after page load")
    scrape.add_argument("--idle-rounds", type=int, default=8, help="Stop after this many scroll rounds with no new comments")
    scrape.add_argument("--locale", default="en-US", help="Browser locale, e.g. en-US or id-ID")

    batch = subparsers.add_parser("batch", help="Scrape comments from URLs listed in a text file")
    batch.add_argument("--input", required=True, help="Text file containing one TikTok URL per line")
    batch.add_argument("--output-dir", default="output/videos", help="Managed output directory")
    batch.add_argument("--format", default="csv", choices=["csv", "xlsx", "json", "jsonl"])
    batch.add_argument("--max-comments", type=int, default=100)
    batch.add_argument("--include-replies", action="store_true")
    batch.add_argument("--include-raw", action="store_true")
    batch.add_argument("--headless", action="store_true")
    batch.add_argument("--user-data-dir", default=".browser-data/tiktok")
    batch.add_argument("--manual-wait", type=int, default=20)
    batch.add_argument("--idle-rounds", type=int, default=8)
    batch.add_argument("--locale", default="en-US")

    web = subparsers.add_parser("web", help="Run the Flask GUI panel")
    web.add_argument("--host", default="127.0.0.1")
    web.add_argument("--port", type=int, default=5000)
    web.add_argument("--debug", action="store_true")
    web.add_argument("--output-dir", default="output/videos", help="Managed output directory")

    return parser


def _configure_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format="%(asctime)s %(levelname)s %(name)s - %(message)s",
    )


def handle_scrape(args: argparse.Namespace) -> int:
    options = ScrapeOptions(
        url=args.url,
        max_comments=args.max_comments,
        include_replies=args.include_replies,
        headless=args.headless,
        user_data_dir=args.user_data_dir,
        manual_wait_seconds=args.manual_wait,
        idle_rounds=args.idle_rounds,
        locale=args.locale,
        include_raw=args.include_raw,
    )
    result = scrape_video_sync(options)
    if not result.comments:
        raise NoCommentsFoundError(
            "Tidak ada komentar yang berhasil dikumpulkan. Coba headful mode, tambah --manual-wait, login manual, atau kurangi pemblokiran popup/cookie."
        )
    if args.output:
        write_output(args.output, result.comments, args.format, include_raw=args.include_raw)
        print(f"OK: {len(result.comments)} komentar disimpan ke {args.output}")
        return 0

    manager = OutputManager(args.output_dir)
    record = manager.save_video_output(
        comments=result.comments,
        source_url=result.source_url,
        canonical_url=result.final_url,
        video_title=result.video_title,
        fmt=args.format,
        include_raw=args.include_raw,
    )
    duplicate_note = f" (duplikat dari {record.duplicate_of})" if record.duplicate else ""
    print(f"OK: {record.comment_count} komentar disimpan ke {record.output_file}{duplicate_note}")
    return 0


def handle_batch(args: argparse.Namespace) -> int:
    input_path = Path(args.input)
    urls = [line.strip() for line in input_path.read_text(encoding="utf-8").splitlines()]
    urls = [url for url in urls if url and not url.startswith("#")]
    if not urls:
        raise ScraperError(f"Tidak ada URL di {input_path}")

    output_dir = Path(args.output_dir)
    manager = OutputManager(output_dir)
    success = 0
    failures: list[str] = []

    for index, url in enumerate(urls, start=1):
        try:
            options = ScrapeOptions(
                url=url,
                max_comments=args.max_comments,
                include_replies=args.include_replies,
                headless=args.headless,
                user_data_dir=args.user_data_dir,
                manual_wait_seconds=args.manual_wait if index == 1 else 0,
                idle_rounds=args.idle_rounds,
                locale=args.locale,
                include_raw=args.include_raw,
            )
            result = scrape_video_sync(options)
            if not result.comments:
                raise NoCommentsFoundError("Tidak ada komentar yang berhasil dikumpulkan.")
            record = manager.save_video_output(
                comments=result.comments,
                source_url=result.source_url,
                canonical_url=result.final_url,
                video_title=result.video_title,
                fmt=args.format,
                include_raw=args.include_raw,
            )
            duplicate_note = f" (duplikat dari {record.duplicate_of})" if record.duplicate else ""
            print(f"OK: {record.comment_count} komentar dari URL #{index} -> {record.output_file}{duplicate_note}")
            success += 1
        except Exception as exc:  # keep batch running
            message = f"URL #{index} gagal: {url} ({exc})"
            print(message, file=sys.stderr)
            failures.append(message)

    if failures:
        failures_path = output_dir / "failures.txt"
        failures_path.write_text("\n".join(failures), encoding="utf-8")
        print(f"Selesai dengan {success} sukses dan {len(failures)} gagal. Detail: {failures_path}")
        return 1
    print(f"Selesai: {success} URL sukses.")
    return 0


def handle_web(args: argparse.Namespace) -> int:
    from .server import create_app

    app = create_app(output_dir=args.output_dir)
    app.run(host=args.host, port=args.port, debug=args.debug, threaded=True)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    _configure_logging(args.log_level)

    try:
        if args.command == "scrape":
            return handle_scrape(args)
        if args.command == "batch":
            return handle_batch(args)
        if args.command == "web":
            return handle_web(args)
        parser.error("Unknown command")
        return 2
    except InvalidTikTokUrlError as exc:
        print(f"URL error: {exc}", file=sys.stderr)
        return 2
    except NoCommentsFoundError as exc:
        print(f"Data kosong: {exc}", file=sys.stderr)
        return 3
    except KeyboardInterrupt:
        print("Dibatalkan oleh user.", file=sys.stderr)
        return 130
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
