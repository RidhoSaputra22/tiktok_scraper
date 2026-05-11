"""Playwright browser setup."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from playwright.async_api import BrowserContext, Page, async_playwright


@dataclass(slots=True)
class BrowserSession:
    context: BrowserContext
    page: Page
    playwright: object

    async def close(self) -> None:
        await self.context.close()
        await self.playwright.stop()


async def open_browser(
    *,
    user_data_dir: str | Path,
    headless: bool = False,
    slow_mo_ms: int = 50,
    locale: str = "en-US",
) -> BrowserSession:
    """Open a persistent Chromium browser context.

    Persistent context keeps login/cookie state in `user_data_dir` across runs.
    The scraper does not bypass login or CAPTCHA. Use headless=False when TikTok
    asks you to manually log in or solve a challenge.
    """
    user_data = Path(user_data_dir)
    user_data.mkdir(parents=True, exist_ok=True)

    playwright = await async_playwright().start()
    context = await playwright.chromium.launch_persistent_context(
        user_data_dir=str(user_data),
        headless=headless,
        slow_mo=slow_mo_ms,
        locale=locale,
        viewport={"width": 1365, "height": 900},
        args=["--disable-dev-shm-usage"],
    )
    page = context.pages[0] if context.pages else await context.new_page()
    return BrowserSession(context=context, page=page, playwright=playwright)
