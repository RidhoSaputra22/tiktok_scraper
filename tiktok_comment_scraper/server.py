"""Flask GUI for the TikTok comment scraper."""

from __future__ import annotations

import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from flask import Flask, jsonify, render_template, request, send_file, send_from_directory

from .exceptions import NoCommentsFoundError
from .output_manager import OutputManager
from .scraper import ScrapeOptions, scrape_video_sync
from .url_utils import validate_tiktok_url


@dataclass(slots=True)
class ScrapeJob:
    id: str
    url: str
    output_format: str
    max_comments: int
    status: str
    message: str
    created_at: str
    updated_at: str
    duplicate_detected: bool
    request_payload: dict[str, Any] = field(default_factory=dict)
    progress_count: int = 0
    live_comments: list[dict[str, Any]] = field(default_factory=list)
    debug_events: list[dict[str, Any]] = field(default_factory=list)
    record: dict[str, Any] | None = None
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def create_app(output_dir: str | Path = "output/videos") -> Flask:
    app = Flask(__name__)
    manager = OutputManager(output_dir)
    images_root = (Path(__file__).resolve().parent / "images").resolve()
    jobs: dict[str, ScrapeJob] = {}
    jobs_lock = threading.Lock()
    executor = ThreadPoolExecutor(max_workers=1)

    def update_job(job_id: str, **changes: Any) -> None:
        with jobs_lock:
            job = jobs[job_id]
            for key, value in changes.items():
                setattr(job, key, value)
            job.updated_at = _now_iso()

    def append_scrape_event(job_id: str, event_type: str, payload: dict[str, Any]) -> None:
        with jobs_lock:
            job = jobs.get(job_id)
            if job is None:
                return

            timestamp = str(payload.get("timestamp") or _now_iso())
            message = str(payload.get("message") or event_type)
            total_comments = _safe_int(payload.get("total_comments"))
            if total_comments is not None:
                job.progress_count = total_comments

            if event_type == "comment":
                comment = payload.get("comment")
                if isinstance(comment, dict):
                    job.live_comments.append(
                        {
                            "timestamp": timestamp,
                            "source": payload.get("source"),
                            "total_comments": job.progress_count,
                            "comment": comment,
                        }
                    )
                    job.live_comments = job.live_comments[-80:]
                    job.message = f"{job.progress_count}/{job.max_comments} komentar terkumpul."
            else:
                job.debug_events.append(
                    {
                        "timestamp": timestamp,
                        "type": event_type,
                        "message": message,
                        "data": _compact_payload(payload),
                    }
                )
                job.debug_events = job.debug_events[-120:]
                if event_type == "progress":
                    job.message = message

            job.updated_at = _now_iso()

    def run_scrape_job(
        job_id: str,
        options: ScrapeOptions,
        output_format: str,
        include_raw: bool,
    ) -> None:
        update_job(job_id, status="running", message="Browser dibuka, scrape sedang berjalan.")
        try:
            options.event_callback = lambda event_type, payload: append_scrape_event(job_id, event_type, payload)
            result = scrape_video_sync(options)
            if not result.comments:
                raise NoCommentsFoundError("Tidak ada komentar yang berhasil dikumpulkan.")

            record = manager.save_video_output(
                comments=result.comments,
                source_url=result.source_url,
                canonical_url=result.final_url,
                video_title=result.video_title,
                fmt=output_format,
                include_raw=include_raw,
            )
            message = f"Selesai: {record.comment_count} komentar disimpan."
            if record.duplicate:
                message += " Link ini sudah pernah dipakai, output baru diberi timestamp."
            update_job(
                job_id,
                status="completed",
                message=message,
                record=record.to_dict(),
                duplicate_detected=record.duplicate,
                progress_count=record.comment_count,
            )
        except Exception as exc:
            update_job(job_id, status="failed", message="Scrape gagal.", error=str(exc))

    @app.get("/")
    def index() -> str:
        return render_template("index.html")

    @app.get("/images/<path:filename>")
    def guide_image(filename: str):
        image_path = (images_root / filename).resolve()
        if not image_path.is_file() or not image_path.is_relative_to(images_root):
            return jsonify({"error": "Gambar tidak ditemukan."}), 404
        return send_from_directory(images_root, filename)

    @app.get("/api/runs")
    def list_runs():
        return jsonify({"records": [record.to_dict() for record in manager.list_records()]})

    @app.get("/api/jobs")
    def list_jobs():
        with jobs_lock:
            data = sorted(
                (job.to_dict() for job in jobs.values()),
                key=lambda item: str(item["created_at"]),
                reverse=True,
            )
        return jsonify({"jobs": data})

    @app.get("/api/jobs/<job_id>")
    def get_job(job_id: str):
        with jobs_lock:
            job = jobs.get(job_id)
            if job is None:
                return jsonify({"error": "Job tidak ditemukan."}), 404
            return jsonify(job.to_dict())

    @app.post("/api/scrape")
    def start_scrape():
        payload = _request_payload()
        try:
            url = str(payload.get("url", "")).strip()
            validate_tiktok_url(url)
            output_format = str(payload.get("format", "csv")).lower().strip()
            if output_format not in {"csv", "xlsx", "json", "jsonl"}:
                raise ValueError("Format harus csv, xlsx, json, atau jsonl.")

            include_raw = _as_bool(payload.get("include_raw"))
            max_comments = _bounded_int(payload.get("max_comments"), default=100, minimum=1, maximum=10_000)
            include_replies = _as_bool(payload.get("include_replies"))
            headless = _as_bool(payload.get("headless"))
            user_data_dir = str(payload.get("user_data_dir") or ".browser-data/tiktok")
            manual_wait_seconds = _bounded_int(payload.get("manual_wait"), default=20, minimum=0, maximum=900)
            idle_rounds = _bounded_int(payload.get("idle_rounds"), default=8, minimum=1, maximum=200)
            locale = str(payload.get("locale") or "en-US")
            options = ScrapeOptions(
                url=url,
                max_comments=max_comments,
                include_replies=include_replies,
                headless=headless,
                user_data_dir=user_data_dir,
                manual_wait_seconds=manual_wait_seconds,
                idle_rounds=idle_rounds,
                locale=locale,
                include_raw=include_raw,
            )
        except Exception as exc:
            return jsonify({"error": str(exc)}), 400

        now = _now_iso()
        job_id = uuid.uuid4().hex[:12]
        duplicate_detected = manager.url_has_record(url)
        job = ScrapeJob(
            id=job_id,
            url=url,
            output_format=output_format,
            max_comments=max_comments,
            status="pending",
            message="Masuk antrean scrape.",
            created_at=now,
            updated_at=now,
            duplicate_detected=duplicate_detected,
            request_payload={
                "url": url,
                "format": output_format,
                "max_comments": max_comments,
                "manual_wait": manual_wait_seconds,
                "idle_rounds": idle_rounds,
                "locale": locale,
                "user_data_dir": user_data_dir,
                "include_replies": include_replies,
                "include_raw": include_raw,
                "headless": headless,
            },
        )
        with jobs_lock:
            jobs[job_id] = job

        executor.submit(run_scrape_job, job_id, options, output_format, include_raw)
        return jsonify(job.to_dict()), 202

    @app.get("/download/<run_id>")
    def download_output(run_id: str):
        record = _find_record(manager, run_id)
        if record is None:
            return jsonify({"error": "Output tidak ditemukan."}), 404
        output_path = Path(record.output_file).resolve()
        root = manager.root.resolve()
        if not output_path.is_file() or not output_path.is_relative_to(root):
            return jsonify({"error": "File output tidak tersedia."}), 404
        return send_file(output_path, as_attachment=True, download_name=output_path.name)

    @app.get("/metadata/<run_id>")
    def download_metadata(run_id: str):
        record = _find_record(manager, run_id)
        if record is None:
            return jsonify({"error": "Output tidak ditemukan."}), 404
        metadata_path = Path(record.output_dir).resolve() / "metadata.json"
        root = manager.root.resolve()
        if not metadata_path.is_file() or not metadata_path.is_relative_to(root):
            return jsonify({"error": "Metadata tidak tersedia."}), 404
        return send_file(metadata_path, as_attachment=True, download_name=f"{run_id}-metadata.json")

    return app


def _request_payload() -> dict[str, Any]:
    data = request.get_json(silent=True)
    if isinstance(data, dict):
        return data
    return dict(request.form)


def _as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def _bounded_int(value: Any, *, default: int, minimum: int, maximum: int) -> int:
    if value in (None, ""):
        number = default
    else:
        number = int(value)
    if number < minimum or number > maximum:
        raise ValueError(f"Nilai harus di antara {minimum} dan {maximum}.")
    return number


def _safe_int(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _compact_payload(payload: dict[str, Any]) -> dict[str, Any]:
    compact = {key: value for key, value in payload.items() if key not in {"comment", "message", "timestamp"}}
    for key, value in list(compact.items()):
        if isinstance(value, str) and len(value) > 240:
            compact[key] = f"{value[:237]}..."
    return compact


def _find_record(manager: OutputManager, run_id: str):
    return next((record for record in manager.list_records() if record.run_id == run_id), None)


def _now_iso() -> str:
    return datetime.now().astimezone().replace(microsecond=0).isoformat()
