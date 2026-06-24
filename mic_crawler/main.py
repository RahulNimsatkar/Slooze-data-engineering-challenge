"""
CLI entry point for the Made-in-China.com crawler.

USAGE
-----
    # Default crawl (3 keywords per category, ~5 keywords × 4 categories = 20 pages)
    python -m mic_crawler.main --output ../data/processed/products.csv

    # More keywords per category (5 per category = 20 keywords total)
    python -m mic_crawler.main --keywords-per-category 5 --output products.csv

    # Verbose logging
    python -m mic_crawler.main --verbose --output products.csv

    # Also save raw HTML snapshots for debugging
    python -m mic_crawler.main --save-raw --output products.csv
"""
from __future__ import annotations
import argparse
import csv
import json
import logging
import sys
from pathlib import Path

from .config import CATEGORIES, CrawlSettings, PRODUCT_FIELDS
from .crawler import crawl_all_categories, get_crawl_stats


def save_records_csv(records: list, path: str) -> None:
    """Save records to CSV with the canonical schema column order."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=PRODUCT_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for rec in records:
            writer.writerow(rec)
    logging.info("✓ Wrote %d records → %s", len(records), path)


def save_records_json(records: list, path: str) -> None:
    """Save records to JSON."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, ensure_ascii=False, default=str)
    logging.info("✓ Wrote %d records → %s", len(records), path)


def main():
    parser = argparse.ArgumentParser(
        description="Made-in-China.com B2B marketplace crawler",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--output", type=str, default="../data/processed/products.csv",
                        help="Output CSV path (default: ../data/processed/products.csv)")
    parser.add_argument("--keywords-per-category", type=int, default=5,
                        help="Number of keywords to crawl per category (default: 5)")
    parser.add_argument("--pages-per-keyword", type=int, default=3,
                        help="Number of pages to crawl per keyword (default: 3, ~90 products/keyword)")
    parser.add_argument("--delay", type=float, default=2.0,
                        help="Delay between requests in seconds (default: 2.0)")
    parser.add_argument("--verbose", "-v", action="store_true",
                        help="Enable verbose (DEBUG) logging")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    settings = CrawlSettings(
        keywords_per_category=args.keywords_per_category,
        pages_per_keyword=args.pages_per_keyword,
        request_delay_seconds=args.delay,
    )

    print("=" * 60)
    print("  Made-in-China.com Crawler")
    print(f"  Categories: {len(CATEGORIES)}")
    print(f"  Keywords per category: {settings.keywords_per_category}")
    print(f"  Pages per keyword: {settings.pages_per_keyword}")
    print(f"  Total keyword-pages: {len(CATEGORIES) * settings.keywords_per_category * settings.pages_per_keyword}")
    print(f"  Expected records (after dedup): ~{len(CATEGORIES) * settings.keywords_per_category * settings.pages_per_keyword * 20}")
    print(f"  Request delay: {settings.request_delay_seconds}s")
    print("=" * 60)
    print()

    records = crawl_all_categories(settings)

    # Save outputs
    output_csv = args.output
    output_json = output_csv.replace(".csv", ".json")
    save_records_csv(records, output_csv)
    save_records_json(records, output_json)

    # Print summary stats
    stats = get_crawl_stats(records)
    print()
    print("=" * 60)
    print(f"  CRAWL COMPLETE — {stats['total_records']} real records")
    print("=" * 60)
    print(f"  By category:")
    for cat, n in stats.get("by_category", {}).items():
        print(f"    {cat:30s} {n:>4d}")
    print(f"\n  Records with price:    {stats['records_with_price']:>4d} / {stats['total_records']}")
    print(f"  Records with rating:   {stats['records_with_rating']:>4d} / {stats['total_records']}")
    print(f"  Audited suppliers:     {stats['audited_suppliers']:>4d} / {stats['total_records']}")
    print(f"  Records with video:    {stats['records_with_video']:>4d} / {stats['total_records']}")
    print(f"  Unique suppliers:      {stats['unique_suppliers']:>4d}")
    print(f"\n  Top provinces:")
    for prov, n in list(stats.get("top_provinces", {}).items())[:5]:
        print(f"    {prov:20s} {n:>4d}")
    print(f"\n  Output: {output_csv}")
    print(f"  Output: {output_json}")
    print("=" * 60)


if __name__ == "__main__":
    main()
