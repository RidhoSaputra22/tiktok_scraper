"""TikTok comment scraping workflow."""

from __future__ import annotations

import asyncio
import logging
import random
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from playwright.async_api import Page, Response
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from .browser import open_browser
from .parser import extract_comments, extract_comments_from_rendered_html, is_comment_response_url
from .schemas import Comment
from .url_utils import extract_video_id, validate_tiktok_url

logger = logging.getLogger(__name__)
ScrapeEventCallback = Callable[[str, dict[str, Any]], None]


@dataclass(slots=True)
class ScrapeOptions:
    url: str
    max_comments: int = 100
    include_replies: bool = False
    headless: bool = False
    user_data_dir: str = ".browser-data/tiktok"
    page_timeout_ms: int = 60_000
    scroll_delay_min_ms: int = 1200
    scroll_delay_max_ms: int = 2600
    idle_rounds: int = 20
    manual_wait_seconds: int = 0
    locale: str = "en-US"
    include_raw: bool = False
    event_callback: ScrapeEventCallback | None = None


@dataclass(slots=True)
class ScrapeResult:
    """Comments plus video metadata discovered during scraping."""

    source_url: str
    final_url: str | None
    video_title: str | None
    video_id: str | None
    comments: list[Comment]


class TikTokCommentScraper:
    """Collect comments from a TikTok video URL using a normal browser session."""

    def __init__(self, options: ScrapeOptions) -> None:
        validate_tiktok_url(options.url)
        self.options = options
        self.fallback_video_id = extract_video_id(options.url)
        self.final_url: str | None = None
        self.video_title: str | None = None
        self._seen: set[str] = set()
        self._comments: list[Comment] = []

    async def run(self) -> list[Comment]:
        result = await self.run_with_result()
        return result.comments

    async def run_with_result(self) -> ScrapeResult:
        self._emit("debug", "Membuka browser.", headless=self.options.headless, locale=self.options.locale)
        session = await open_browser(
            user_data_dir=self.options.user_data_dir,
            headless=self.options.headless,
            locale=self.options.locale,
        )
        try:
            page = session.page
            page.set_default_timeout(self.options.page_timeout_ms)
            page.on("response", self._handle_response)

            logger.info("Membuka URL: %s", self.options.url)
            self._emit("debug", "Membuka URL TikTok.", url=self.options.url)
            await page.goto(self.options.url, wait_until="domcontentloaded", timeout=self.options.page_timeout_ms)
            self.final_url = page.url
            self.fallback_video_id = extract_video_id(self.final_url) or self.fallback_video_id
            self.video_title = await self._extract_video_title(page)
            self._emit(
                "debug",
                "Halaman dimuat.",
                final_url=self.final_url,
                video_title=self.video_title,
                video_id=self.fallback_video_id,
            )
            await self._maybe_wait_for_manual_step(page)
            self.final_url = page.url
            self.fallback_video_id = extract_video_id(self.final_url) or self.fallback_video_id
            self.video_title = await self._extract_video_title(page) or self.video_title
            await self._try_open_comments(page)
            await self._collect_rendered_comments(page)
            await self._scroll_until_done(page)
            await asyncio.sleep(1.5)
            await self._collect_rendered_comments(page)
            self.final_url = page.url
            self.fallback_video_id = extract_video_id(self.final_url) or self.fallback_video_id
            self.video_title = await self._extract_video_title(page) or self.video_title
            self._emit(
                "progress",
                "Scrape selesai.",
                total_comments=len(self._filtered_comments()),
                max_comments=self.options.max_comments,
            )
            return ScrapeResult(
                source_url=self.options.url,
                final_url=self.final_url,
                video_title=self.video_title,
                video_id=extract_video_id(self.final_url or "") or self.fallback_video_id,
                comments=self._filtered_comments(),
            )
        finally:
            self._emit("debug", "Browser ditutup.")
            await session.close()

    async def _maybe_wait_for_manual_step(self, page: Page) -> None:
        if self.options.manual_wait_seconds <= 0:
            return
        logger.info(
            "Manual wait aktif %s detik. Gunakan browser untuk login/selesaikan captcha bila diminta.",
            self.options.manual_wait_seconds,
        )
        self._emit("debug", "Manual wait aktif.", seconds=self.options.manual_wait_seconds)
        await page.wait_for_timeout(self.options.manual_wait_seconds * 1000)
        self._emit("debug", "Manual wait selesai.")

    async def _try_open_comments(self, page: Page) -> None:
        """Try harmless UI interactions that reveal or focus the comment panel."""
        selectors = [
            '[data-e2e="comment-icon"]',
            '[class*="DivCommentButton"]',
            '[class*="DivTabContainer"]',
            '[class="css-1xdgt83-7937d88b--DivTabContainer e1cthy8c14"]',
        ]
        for selector in selectors:
            try:
                locator = page.locator(selector).first
                if await locator.count() > 0 and await locator.is_visible(timeout=1500):
                    await locator.click(timeout=2000)
                    await page.wait_for_timeout(1500)
                    logger.info("Panel komentar dibuka dengan selector: %s", selector)
                    self._emit("debug", "Panel komentar dibuka.", selector=selector)
                    return
            except Exception:
                continue
        self._emit("debug", "Panel komentar tidak terbuka otomatis.")

    async def _scroll_until_done(self, page: Page) -> None:
        idle = 0
        last_count = 0
        round_number = 0

        while len(self._filtered_comments()) < self.options.max_comments and idle < self.options.idle_rounds:
            round_number += 1
            await self._scroll_comments_area(page)
            await page.wait_for_timeout(random.randint(self.options.scroll_delay_min_ms, self.options.scroll_delay_max_ms))
            await self._collect_rendered_comments(page)

            current_count = len(self._filtered_comments())
            logger.info("Komentar terkumpul: %s/%s", current_count, self.options.max_comments)
            if current_count <= last_count:
                idle += 1
            else:
                idle = 0
                last_count = current_count
            self._emit(
                "progress",
                "Scroll komentar berjalan.",
                round=round_number,
                idle_rounds=idle,
                total_comments=current_count,
                max_comments=self.options.max_comments,
            )

        if idle >= self.options.idle_rounds:
            logger.info("Berhenti karena tidak ada komentar baru setelah %s putaran.", idle)
            self._emit("debug", "Berhenti karena tidak ada komentar baru.", idle_rounds=idle)

    async def _scroll_comments_area(self, page: Page) -> None:
        """Scroll likely comment containers, falling back to the whole page."""
        scroll_amount = random.randint(900, 1600)
        await page.mouse.wheel(0, scroll_amount)
        script = """
        (scrollAmount) => {
          const candidates = Array.from(document.querySelectorAll('div, section, main'))
            .filter(el => {
              const style = window.getComputedStyle(el);
              const rect = el.getBoundingClientRect();
              return rect.height > 180 && rect.width > 250 &&
                     (style.overflowY === 'auto' || style.overflowY === 'scroll') &&
                     el.scrollHeight > el.clientHeight + 100;
            })
            .sort((a, b) => b.scrollHeight - a.scrollHeight);
          for (const el of candidates.slice(0, 4)) {
            el.scrollTop = Math.min(el.scrollTop + scrollAmount, el.scrollHeight);
          }
          window.scrollBy(0, scrollAmount);
        }
        """
        try:
            await page.evaluate(script, scroll_amount)
        except PlaywrightTimeoutError:
            pass

    async def _collect_rendered_comments(self, page: Page) -> None:
        """Read the rendered DOM HTML and extract currently mounted comments."""
        try:
            html = await page.content()
        except Exception as exc:
            logger.debug("Gagal membaca HTML render: %s", exc)
            return

        extracted = extract_comments_from_rendered_html(
            html,
            video_url=self.options.url,
            fallback_video_id=self.fallback_video_id,
        )
        added = self._add_comments(extracted, source="rendered_html")
        if added:
            logger.info("Komentar dari HTML render: +%s", added)
            self._emit(
                "debug",
                "Komentar baru dari HTML render.",
                added_comments=added,
                extracted_comments=len(extracted),
            )

    async def _extract_video_title(self, page: Page) -> str | None:
        script = """
        () => {
          const values = [
            document.querySelector('[data-e2e="browse-video-desc"]')?.innerText,
            document.querySelector('meta[property="og:title"]')?.content,
            document.querySelector('meta[name="twitter:title"]')?.content,
            document.querySelector('meta[name="description"]')?.content,
            document.querySelector('h1')?.innerText,
            document.title,
          ];
          for (const value of values) {
            const text = (value || '').replace(/\\s+/g, ' ').trim();
            if (text) return text;
          }
          return null;
        }
        """
        try:
            title = await page.evaluate(script)
        except Exception as exc:
            logger.debug("Gagal membaca title video: %s", exc)
            return None
        if not isinstance(title, str):
            return None
        title = " ".join(title.replace("\xa0", " ").split())
        generic_titles = {"TikTok", "TikTok - Make Your Day", "Make Your Day"}
        return None if title in generic_titles else title

    async def _handle_response(self, response: Response) -> None:
        if not is_comment_response_url(response.url):
            return
        try:
            payload: Any = await response.json()
        except Exception:
            return

        extracted = extract_comments(payload, video_url=self.options.url, fallback_video_id=self.fallback_video_id)
        added = self._add_comments(extracted, source="network")
        if added:
            logger.info("Komentar dari response network: +%s", added)
            self._emit(
                "debug",
                "Komentar baru dari response network.",
                added_comments=added,
                extracted_comments=len(extracted),
                response_url=response.url,
            )

    def _add_comments(self, comments: list[Comment], source: str) -> int:
        added = 0
        for comment in comments:
            if not self.options.include_replies and comment.is_reply:
                continue
            key = comment.comment_id or f"{comment.author_unique_id}:{comment.text[:80]}:{comment.is_reply}"
            if key in self._seen:
                continue
            self._seen.add(key)
            self._comments.append(comment)
            added += 1
            visible_comments = self._filtered_comments()
            if comment in visible_comments:
                self._emit(
                    "comment",
                    "Komentar baru terkumpul.",
                    source=source,
                    total_comments=len(visible_comments),
                    max_comments=self.options.max_comments,
                    comment=comment.to_dict(include_raw=False),
                )
        return added

    def _filtered_comments(self) -> list[Comment]:
        if self.options.include_replies:
            comments = self._comments
        else:
            comments = [comment for comment in self._comments if not comment.is_reply]
        return comments[: self.options.max_comments]

    def _emit(self, event_type: str, message: str, **data: Any) -> None:
        if self.options.event_callback is None:
            return
        payload = {
            "message": message,
            "timestamp": datetime.now().astimezone().replace(microsecond=0).isoformat(),
            **data,
        }
        try:
            self.options.event_callback(event_type, payload)
        except Exception as exc:
            logger.debug("Scrape event callback gagal: %s", exc)


async def scrape_comments(options: ScrapeOptions) -> list[Comment]:
    return await TikTokCommentScraper(options).run()


async def scrape_video(options: ScrapeOptions) -> ScrapeResult:
    return await TikTokCommentScraper(options).run_with_result()


def scrape_comments_sync(options: ScrapeOptions) -> list[Comment]:
    return asyncio.run(scrape_comments(options))


def scrape_video_sync(options: ScrapeOptions) -> ScrapeResult:
    return asyncio.run(scrape_video(options))
