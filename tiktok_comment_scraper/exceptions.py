"""Custom exceptions for the scraper."""


class ScraperError(Exception):
    """Base scraper error."""


class NoCommentsFoundError(ScraperError):
    """Raised when no comments were collected."""


class InvalidTikTokUrlError(ScraperError):
    """Raised when a URL does not look like a TikTok video URL."""
