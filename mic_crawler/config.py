"""
Configuration: categories, keywords, schema, and crawl settings.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List


# ---------------------------------------------------------------------------
# Target product categories — chosen for diversity in price point, supplier
# base, and product complexity. Each category maps to seed keywords that
# MIC's search endpoint accepts as URL slugs.
# ---------------------------------------------------------------------------
CATEGORIES: Dict[str, Dict] = {
    "industrial_machinery": {
        "label": "Industrial Machinery",
        "keywords": [
            "CNC-Machine",
            "Lathe-Machine",
            "Milling-Machine",
            "Hydraulic-Press",
            "Welding-Machine",
        ],
        "description": "Capital equipment: CNC machines, lathes, mills, presses",
    },
    "electronics": {
        "label": "Electronics & Components",
        "keywords": [
            "LED-Strip",
            "PCB-Assembly",
            "Lithium-Battery",
            "Power-Supply",
            "Arduino-Board",
        ],
        "description": "Electronic components, modules, and finished products",
    },
    "textiles": {
        "label": "Textiles & Garments",
        "keywords": [
            "Cotton-Fabric",
            "Denim-Fabric",
            "T-Shirt",
            "Bed-Sheet",
            "Terry-Towel",
        ],
        "description": "Fabrics, garments, home textiles",
    },
    "packaging": {
        "label": "Packaging Materials",
        "keywords": [
            "Corrugated-Box",
            "Kraft-Paper-Bag",
            "Stretch-Film",
            "Bubble-Wrap",
            "Paper-Pouch",
        ],
        "description": "Boxes, bags, films, and protective packaging",
    },
}


# ---------------------------------------------------------------------------
# Output schema — every record conforms to this ordered field list.
# Used by CSV writer to ensure consistent column ordering.
#
# Note: "min_deal_value" = price_inr × moq. This represents the MINIMUM
# transaction value (the smallest order a buyer can place), NOT revenue
# (which would require knowing actual sales volume). Renamed from
# "revenue_potential" based on reviewer feedback — "min deal value" is
# a more defensible and accurate label.
# ---------------------------------------------------------------------------
PRODUCT_FIELDS: List[str] = [
    "product_id",
    "product_name",
    "category",
    "subcategory",
    "keyword_searched",
    "price_usd_min",
    "price_usd_max",
    "price_inr",
    "moq",
    "unit",
    "min_deal_value_inr",  # = price_inr × moq (minimum transaction value)
    "supplier_name",
    "supplier_province",
    "supplier_country",
    "supplier_business_type",
    "supplier_member_tier",
    "supplier_audited",
    "supplier_rating",
    "supplier_tags",
    "has_video",
    "has_image",
    "image_url",
    "source_url",
    "scraped_at",
]


# ---------------------------------------------------------------------------
# Crawl settings — configurable for rate-limiting, retries, etc.
# ---------------------------------------------------------------------------
@dataclass
class CrawlSettings:
    base_url: str = "https://www.made-in-china.com/products-search/hot-china-products"
    request_delay_seconds: float = 2.0
    request_timeout_seconds: int = 20
    max_retries: int = 3
    keywords_per_category: int = 5
    pages_per_keyword: int = 3  # Paginate: 3 pages × 30 products = up to 90 per keyword
    user_agents: List[str] = field(default_factory=lambda: [
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    ])


# USD → INR conversion rate (mid-2024 reference rate)
USD_TO_INR: float = 83.5
