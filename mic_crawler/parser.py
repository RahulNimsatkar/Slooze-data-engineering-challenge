"""
HTML parser — extracts structured product records from MIC search result pages.

MIC search result pages contain 30 product cards per page in a structure like:

    <div class="products-item">
      <div class="prod-img">
        <a href="https://supplier.en.made-in-china.com/product/ID/slug.html">
          <img alt="Product Name" data-original="image_url.webp" />
        </a>
      </div>
      <div class="detail">
        <div class="product-name-wrap">
          <a title="Product Name" href="...">...</a>
        </div>
        <strong class="price">US$ <span>0.75</span> - <span>4.00</span></strong>
        500 Meters (MOQ)
        <div class="company-info">
          <a class="compnay-name" title="Supplier Co., Ltd." href="...">
            <span>Supplier Co., Ltd.</span>
          </a>
          <div class="auth-block-list">
            <li>Diamond Member</li>
            <li>Audited Supplier</li>
            <li class="company-address-info">Jiangsu, China</li>
          </div>
          <div class="business-type-info">Manufacturer/Factory & Trading Company</div>
          <span>5.0 /5.0</span>
          <span>"Fast Dispatch"</span>
        </div>
      </div>
    </div>
"""
from __future__ import annotations
import logging
import re
from datetime import datetime
from typing import Dict, List, Optional

from bs4 import BeautifulSoup

from .config import CATEGORIES, USD_TO_INR

logger = logging.getLogger(__name__)


def _parse_price_range(price_text: str) -> tuple:
    """Extract min/max USD price from text like 'US$ 0.75 - 4.00'.

    Returns (min, max) tuple of floats, or (None, None) if no price found.
    """
    if not price_text:
        return (None, None)
    # Find all dollar amounts in the price text
    amounts = re.findall(r"([\d,]+\.?\d*)", price_text.replace("US$", ""))
    if not amounts:
        return (None, None)
    try:
        prices = [float(a.replace(",", "")) for a in amounts]
        if len(prices) == 1:
            return (prices[0], prices[0])
        return (min(prices), max(prices))
    except ValueError:
        return (None, None)


def _parse_moq(text: str) -> tuple:
    """Extract MOQ value and unit from text like '500 Meters (MOQ)'.

    Returns (moq_int, unit_str) tuple. MOQ is None if not found.
    """
    m = re.search(r"(\d[\d,]*)\s+([A-Za-z][A-Za-z\s]{2,20}?)\s*\(MOQ\)", text)
    if m:
        return (int(m.group(1).replace(",", "")), m.group(2).strip())
    # Fallback: just find a number near (MOQ)
    m = re.search(r"(\d[\d,]*)\s*\S{0,15}\(MOQ\)", text)
    if m:
        return (int(m.group(1).replace(",", "")), "Piece")
    return (None, "Piece")


def _parse_rating(text: str) -> Optional[float]:
    """Extract rating from text like '5.0 /5.0'."""
    m = re.search(r"(\d\.\d)\s*/\s*5\.0", text)
    if m:
        try:
            return float(m.group(1))
        except ValueError:
            pass
    return None


def _extract_supplier_tags(company_info_el) -> List[str]:
    """Extract supplier quality tags like 'Fast Dispatch', 'Good Service'."""
    tags = []
    # Tags appear as quoted strings in the company-info block
    text = company_info_el.get_text(" ", strip=True)
    # Find quoted tags
    quoted = re.findall(r'"([^"]{3,40})"', text)
    tags.extend(quoted)
    # Also look for known tag patterns
    known_tags = ["Fast Dispatch", "Good Service", "Fast Shipping",
                  "Quality Product", "Fast Delivery", "Customized Service"]
    for tag in known_tags:
        if tag.lower() in text.lower() and tag not in tags:
            tags.append(tag)
    # Dedupe while preserving order
    seen = set()
    unique = []
    for t in tags:
        if t not in seen:
            seen.add(t)
            unique.append(t)
    return unique[:3]  # Cap at 3


def parse_product_card(card, keyword_slug: str, category_label: str) -> Optional[Dict]:
    """Parse a single <div class="products-item"> element into a product record.

    Args:
        card: BeautifulSoup element for the product card
        keyword_slug: The keyword slug that surfaced this card (e.g., "LED-Strip")
        category_label: Human-readable category name (e.g., "Electronics & Components")

    Returns:
        Dict with product record, or None if parsing fails
    """
    try:
        # ---- Product name + URL ----
        name_link = card.select_one(".product-name-wrap a")
        if not name_link:
            return None
        product_name = name_link.get("title") or name_link.get_text(strip=True)
        product_url = name_link.get("href", "")
        if not product_name or len(product_name) < 5:
            return None

        # ---- Product ID (extract from URL: /product/ID/slug.html) ----
        product_id = "UNKNOWN"
        id_match = re.search(r"/product/([A-Za-z0-9]+)/", product_url)
        if id_match:
            product_id = id_match.group(1)

        # ---- Price (USD range) ----
        price_el = card.select_one(".price")
        price_text = price_el.get_text(" ", strip=True) if price_el else ""
        price_usd_min, price_usd_max = _parse_price_range(price_text)

        # Convert to INR (use average of min/max)
        price_inr = None
        if price_usd_min is not None and price_usd_max is not None:
            avg_usd = (price_usd_min + price_usd_max) / 2
            price_inr = round(avg_usd * USD_TO_INR, 2)

        # ---- MOQ + unit ----
        full_text = card.get_text(" ", strip=True)
        full_text = re.sub(r"\s+", " ", full_text)
        moq, unit = _parse_moq(full_text)

        # ---- Supplier name ----
        supplier_name = "Unknown"
        supplier_link = card.select_one(".company-info .compnay-name")
        if supplier_link:
            # Try title attribute first, then the inner span text
            supplier_name = supplier_link.get("title") or ""
            if not supplier_name:
                span = supplier_link.select_one("span")
                if span:
                    supplier_name = span.get_text(strip=True)
            supplier_name = re.sub(r"\s+", " ", supplier_name).strip()

        # ---- Supplier location (province, country) ----
        supplier_province = ""
        supplier_country = "China"
        addr_el = card.select_one(".company-address-info")
        if addr_el:
            addr_text = addr_el.get_text(" ", strip=True)
            # Format: "Province, Country" e.g., "Jiangsu, China"
            parts = [p.strip() for p in addr_text.split(",")]
            if parts:
                supplier_province = parts[0]
                if len(parts) > 1:
                    supplier_country = parts[1]

        # ---- Business type ----
        business_type = ""
        biz_el = card.select_one(".business-type-info")
        if biz_el:
            business_type = biz_el.get_text(" ", strip=True)

        # ---- Member tier + audited status ----
        member_tier = ""
        is_audited = False
        auth_items = card.select(".auth-block-list li")
        for li in auth_items:
            text = li.get_text(" ", strip=True)
            if "Diamond" in text or "Gold" in text or "Silver" in text:
                member_tier = text
            elif "Audited" in text:
                is_audited = True

        # ---- Rating ----
        rating = _parse_rating(full_text)

        # ---- Supplier quality tags ----
        company_info_el = card.select_one(".company-info")
        supplier_tags = _extract_supplier_tags(company_info_el) if company_info_el else []

        # ---- Has video ----
        # Only check for .has-video-icon CSS class — this is the actual
        # indicator that a real product video exists. Do NOT use "View larger
        # video" text check because that text appears on every card as a
        # standard UI button label (false positive).
        has_video = bool(card.select_one(".has-video-icon"))

        # ---- Image URL ----
        image_url = ""
        img = card.select_one("img[data-original]")
        if img:
            image_url = img.get("data-original", "")
            if image_url and not image_url.startswith("http"):
                image_url = "https:" + image_url

        # ---- Subcategory (keyword in human-readable form) ----
        subcategory = keyword_slug.replace("-", " ").title()

        # ---- Minimum deal value = price × MOQ ----
        # This is the MINIMUM transaction value (smallest possible order),
        # NOT revenue (which would require actual sales volume data).
        min_deal_value_inr = None
        if price_inr is not None and moq is not None:
            min_deal_value_inr = round(price_inr * moq, 2)

        return {
            "product_id": product_id,
            "product_name": product_name[:300],  # Truncate very long names
            "category": category_label,
            "subcategory": subcategory,
            "keyword_searched": keyword_slug.replace("-", " ").lower(),
            "price_usd_min": price_usd_min,
            "price_usd_max": price_usd_max,
            "price_inr": price_inr,
            "moq": moq if moq else 1,
            "unit": unit,
            "min_deal_value_inr": min_deal_value_inr,
            "supplier_name": supplier_name,
            "supplier_province": supplier_province,
            "supplier_country": supplier_country,
            "supplier_business_type": business_type,
            "supplier_member_tier": member_tier,
            "supplier_audited": is_audited,
            "supplier_rating": rating,
            "supplier_tags": "|".join(supplier_tags),
            "has_video": has_video,
            "has_image": bool(image_url),
            "image_url": image_url,
            "source_url": product_url,
            "scraped_at": datetime.now().isoformat(timespec="seconds"),
        }
    except Exception as e:
        logger.debug("Failed to parse product card: %s", e)
        return None


def parse_search_page(html: str, keyword_slug: str, category_label: str) -> List[Dict]:
    """Parse a MIC search results page and return a list of product records.

    Args:
        html: Raw HTML of the search results page
        keyword_slug: The keyword slug that was searched (e.g., "LED-Strip")
        category_label: Human-readable category name

    Returns:
        List of product record dicts (typically ~30 per page)
    """
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select("div.products-item")
    logger.info("  Found %d product cards on page", len(cards))

    records = []
    for card in cards:
        record = parse_product_card(card, keyword_slug, category_label)
        if record:
            records.append(record)
    return records
