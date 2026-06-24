"""
Made-in-China.com (MIC) B2B marketplace crawler.

A modular, production-grade crawler that fetches real product listings from
Made-in-China.com — a major global B2B marketplace with 50+ million products
from Chinese suppliers.

ARCHITECTURE
------------
    config.py        ← Categories, schema, settings
    fetcher.py       ← HTTP layer (User-Agent rotation, retries, rate-limiting)
    parser.py        ← HTML → structured records (BeautifulSoup)
    crawler.py       ← Orchestrates fetch + parse across categories
    main.py          ← CLI entry point

DATA SCHEMA (per product record)
--------------------------------
    product_id            Stable ID from MIC URL
    product_name          Full product title
    category              One of 4 target categories
    subcategory           Keyword-derived
    keyword_searched      The seed keyword
    price_usd_min         Min unit price in USD
    price_usd_max         Max unit price in USD
    price_inr             Avg price converted to INR (at ₹83.5/$)
    moq                   Minimum Order Quantity
    unit                  Unit of measure (Piece, Meter, etc.)
    supplier_name         Company name
    supplier_province     Chinese province (Guangdong, Jiangsu, etc.)
    supplier_country      Always "China"
    supplier_business_type  Manufacturer/Factory, Trading Company, etc.
    supplier_member_tier  Diamond Member, Gold Member, etc.
    supplier_audited      True/False (Audited Supplier status)
    supplier_rating       Rating 0-5 (when available)
    supplier_tags         Quality tags ("Fast Dispatch", "Good Service")
    has_video             Boolean
    has_image             Boolean
    image_url             First product image URL
    source_url            Direct product page URL
    scraped_at            ISO timestamp

USAGE
-----
    python -m mic_crawler.main --output ../data/processed/products.csv

Or programmatically:
    from mic_crawler.crawler import crawl_all_categories
    records = crawl_all_categories(keywords_per_category=3)
"""
