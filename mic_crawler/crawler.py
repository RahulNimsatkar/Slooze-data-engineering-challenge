"""
Main crawler orchestrator — fetches and parses MIC search pages across
all configured categories and keywords.
"""
from __future__ import annotations
import logging
import time
from typing import Dict, List, Optional

from .config import CATEGORIES, CrawlSettings
from .fetcher import fetch_html, build_search_url
from .parser import parse_search_page

logger = logging.getLogger(__name__)


def crawl_keyword(keyword_slug: str, category_label: str,
                  settings: Optional[CrawlSettings] = None) -> List[Dict]:
    """Crawl a single keyword (with pagination) and return parsed product records.

    Paginates through `settings.pages_per_keyword` pages, deduplicating by
    `product_id` (MIC shows some promoted listings on every page — we keep
    only the first occurrence).

    Args:
        keyword_slug: URL-safe keyword (e.g., "LED-Strip")
        category_label: Human-readable category name
        settings: Crawl settings (uses defaults if None)

    Returns:
        List of unique product record dicts
    """
    settings = settings or CrawlSettings()
    all_records = []
    seen_product_ids = set()

    for page_num in range(1, settings.pages_per_keyword + 1):
        url = build_search_url(keyword_slug, settings, page=page_num)
        logger.info("  → Fetching page %d/%d: %s",
                    page_num, settings.pages_per_keyword, url)

        html = fetch_html(url, settings)
        if not html:
            logger.warning("  → Failed to fetch HTML for '%s' page %d",
                           keyword_slug, page_num)
            break  # Stop paginating if a page fails

        page_records = parse_search_page(html, keyword_slug, category_label)

        # Deduplicate by product_id (promoted listings appear on multiple pages)
        new_records = []
        for rec in page_records:
            pid = rec.get("product_id", "")
            if pid and pid not in seen_product_ids:
                seen_product_ids.add(pid)
                new_records.append(rec)
            elif not pid:
                # Keep records without IDs (shouldn't happen, but be safe)
                new_records.append(rec)

        logger.info("  → Page %d: %d records (%d new, %d duplicates)",
                    page_num, len(page_records), len(new_records),
                    len(page_records) - len(new_records))

        all_records.extend(new_records)

        # If we got 0 new records, the site has no more pages — stop early
        if len(new_records) == 0:
            logger.info("  → No new records on page %d, stopping pagination", page_num)
            break

        # Rate-limit between pages
        if page_num < settings.pages_per_keyword:
            time.sleep(settings.request_delay_seconds)

    logger.info("  → Total unique records for '%s': %d", keyword_slug, len(all_records))
    return all_records


def crawl_category(category_key: str, settings: Optional[CrawlSettings] = None) -> List[Dict]:
    """Crawl all keywords within a single category.

    Args:
        category_key: Key in CATEGORIES dict (e.g., "electronics")
        settings: Crawl settings

    Returns:
        List of product records for the entire category
    """
    settings = settings or CrawlSettings()
    cat_data = CATEGORIES[category_key]
    keywords = cat_data["keywords"][:settings.keywords_per_category]

    logger.info("Category: %s — %d keywords",
                cat_data["label"], len(keywords))

    all_records = []
    for kw_slug in keywords:
        records = crawl_keyword(kw_slug, cat_data["label"], settings)
        all_records.extend(records)
        # Rate-limit between keywords
        time.sleep(settings.request_delay_seconds)

    logger.info("  Total for %s: %d records", cat_data["label"], len(all_records))
    return all_records


def crawl_all_categories(settings: Optional[CrawlSettings] = None) -> List[Dict]:
    """Crawl all configured categories and return combined records.

    Args:
        settings: Crawl settings (uses defaults if None)

    Returns:
        List of all product records across all categories
    """
    settings = settings or CrawlSettings()
    all_records = []

    for cat_key in CATEGORIES:
        records = crawl_category(cat_key, settings)
        all_records.extend(records)

    return all_records


def get_crawl_stats(records: List[Dict]) -> Dict:
    """Compute summary statistics about a crawl run.

    Args:
        records: List of product record dicts

    Returns:
        Dict with stats like total_records, by_category, by_keyword, etc.
    """
    if not records:
        return {"total_records": 0}

    from collections import Counter

    by_category = Counter(r["category"] for r in records)
    by_keyword = Counter(r["keyword_searched"] for r in records)
    by_province = Counter(r["supplier_province"] for r in records if r["supplier_province"])

    with_price = sum(1 for r in records if r["price_inr"] is not None)
    with_rating = sum(1 for r in records if r["supplier_rating"] is not None)
    audited_count = sum(1 for r in records if r["supplier_audited"])
    with_video = sum(1 for r in records if r["has_video"])

    return {
        "total_records": len(records),
        "by_category": dict(by_category),
        "by_keyword": dict(by_keyword),
        "top_provinces": dict(by_province.most_common(10)),
        "records_with_price": with_price,
        "records_with_rating": with_rating,
        "audited_suppliers": audited_count,
        "records_with_video": with_video,
        "unique_suppliers": len(set(r["supplier_name"] for r in records if r["supplier_name"] != "Unknown")),
    }
