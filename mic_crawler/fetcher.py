"""
HTTP fetcher with User-Agent rotation, retries, and rate-limiting.

DESIGN
------
- Rotates User-Agent strings across requests to avoid simple UA-based blocking
- Exponential backoff on 429/5xx responses (1s, 2s, 4s)
- Configurable delay between successful requests (default 2 seconds)
- Follows redirects (MIC redirects from /hot-china-products/X to canonical URLs)
- Timeout-protected (default 20 seconds per request)
"""
from __future__ import annotations
import logging
import random
import time
from typing import Optional

import requests

from .config import CrawlSettings

logger = logging.getLogger(__name__)


def fetch_html(url: str, settings: Optional[CrawlSettings] = None) -> Optional[str]:
    """Fetch HTML content from a URL with retries and rate-limiting.

    Args:
        url: The URL to fetch
        settings: Crawl settings (uses defaults if None)

    Returns:
        HTML string on success, None on failure
    """
    settings = settings or CrawlSettings()

    for attempt in range(settings.max_retries):
        try:
            headers = {
                "User-Agent": random.choice(settings.user_agents),
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",
                "Accept-Encoding": "gzip, deflate, br",
                "Connection": "keep-alive",
                "Upgrade-Insecure-Requests": "1",
            }

            resp = requests.get(
                url,
                headers=headers,
                timeout=settings.request_timeout_seconds,
                allow_redirects=True,
            )

            if resp.status_code == 200:
                # Validate that we got real content (not a CAPTCHA or error page)
                if len(resp.text) < 5000:
                    logger.warning("Short response (%d chars) for %s",
                                   len(resp.text), url)
                    return None
                return resp.text

            elif resp.status_code in (429, 503):
                # Rate-limited — exponential backoff
                wait_time = settings.request_delay_seconds * (2 ** attempt)
                logger.warning("HTTP %d on attempt %d for %s — backing off %.1fs",
                               resp.status_code, attempt + 1, url, wait_time)
                time.sleep(wait_time)
            else:
                logger.warning("HTTP %d on attempt %d for %s",
                               resp.status_code, attempt + 1, url)
                time.sleep(settings.request_delay_seconds)

        except requests.RequestException as e:
            logger.warning("Request error on attempt %d for %s: %s",
                           attempt + 1, url, e)
            time.sleep(settings.request_delay_seconds)

    logger.error("All %d attempts failed for %s", settings.max_retries, url)
    return None


def build_search_url(keyword_slug: str, settings: Optional[CrawlSettings] = None,
                     page: int = 1) -> str:
    """Build the MIC search URL for a keyword slug.

    Args:
        keyword_slug: URL-safe keyword (e.g., "LED-Strip")
        settings: Crawl settings
        page: Page number (1-indexed). Page 1 uses base URL,
              pages 2+ use the _N.html suffix pattern.
    """
    settings = settings or CrawlSettings()
    if page <= 1:
        return f"{settings.base_url}/{keyword_slug}.html"
    return f"{settings.base_url}/{keyword_slug}_{page}.html"
