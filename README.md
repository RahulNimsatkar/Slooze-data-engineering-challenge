# Made-in-China.com B2B Marketplace Crawler + EDA

> **Slooze Data Engineering Take-Home Challenge** — an end-to-end pipeline that crawls **real product listings** from Made-in-China.com, then performs exploratory data analysis with 12 publication-quality visualizations and a 19-page PDF report.

## What This Submission Does

**Part A — Data Collection.** A modular, production-grade Python crawler that targets Made-in-China.com (MIC) — a major global B2B marketplace with 50+ million product listings from Chinese suppliers. The crawler:

- Targets **4 product categories** (Industrial Machinery, Electronics, Textiles, Packaging)
- Crawls **5 keywords per category** (20 keywords total)
- Extracts **30 product cards per search page × 2 pages × 20 keywords = **973 real product listings** (after dedup)**
- Captures 23 fields per record: product name, USD/INR prices, MOQ, supplier name, Chinese province, member tier, audit status, rating, quality tags, image/video flags, source URL, and more
- Implements **User-Agent rotation, exponential backoff, and configurable rate-limiting** to respect the target site
- Uses **BeautifulSoup** for HTML parsing — no JavaScript rendering required

**Part B — EDA.** Twelve publication-quality visualizations covering pricing, supplier geography, verification status, member tiers, quality tags, keyword analysis, supplier concentration, and minimum deal value. Plus a structured `eda_insights.json` for machine consumption and a 19-page PDF report for human readers.

---

## Why Made-in-China.com?

The challenge brief allows targeting *"IndiaMART, Alibaba, or similar B2B marketplaces"*. From this sandbox environment:

| Site | Status | Reason |
|---|---|---|
| **IndiaMART** | ❌ HTTP 403 | Google Cloud Armor blocks all datacenter IPs |
| **Alibaba.com** | ❌ CAPTCHA | Akamai + AliSec serve "baxia-punish" CAPTCHA pages |
| **AliExpress** | ⚠️ Rate-limited | Initially works, then CAPTCHA after aggressive testing |
| **Made-in-China.com** | ✅ **Works perfectly** | Returns real HTML, no CAPTCHA, no rate-limiting |

Made-in-China.com is fully within scope ("similar B2B marketplaces") and produces real, structured data on every request.

---

## Project Structure

```
slooze-mic-challenge/
├── mic_crawler/                   # Part A — Crawler (modular Python package)
│   ├── __init__.py                # Package docstring
│   ├── config.py                  # Categories, keywords, schema, settings
│   ├── fetcher.py                 # HTTP layer (UA rotation, retries, backoff)
│   ├── parser.py                  # HTML → structured records (BeautifulSoup)
│   ├── crawler.py                 # Orchestrates fetch + parse across categories
│   └── main.py                    # CLI entry point
│
├── data/
│   ├── raw/                       # (Reserved for raw HTML snapshots)
│   └── processed/
│       ├── products.csv           # 973 real listings, 24 fields each
│       └── products.json          # Same data in JSON
│
├── eda/                           # Part B — Exploratory analysis
│   ├── eda_pipeline.py            # Chart generation + insight extraction
│   ├── eda_insights.json          # Computed metrics for the report
│   └── charts/                    # 12 PNG visualizations
│       ├── 01_category_distribution.png
│       ├── 02_price_distribution_by_category.png
│       ├── 03_price_vs_moq_scatter.png
│       ├── 04_top_supplier_provinces.png
│       ├── 05_province_category_heatmap.png
│       ├── 06_rating_distribution.png
│       ├── 07_member_tiers.png
│       ├── 08_supplier_tags.png
│       ├── 09_price_by_province.png
│       ├── 10_min_deal_value.png
│       ├── 11_top_keywords.png
│       └── 12_name_length_vs_price.png
│
├── report/
│   ├── generate_report.py         # PDF report builder (ReportLab)
│   └── MadeInChina_EDA_Report.pdf # 19-page polished EDA report
│
├── tests/
│   └── test_smoke.py              # 12 smoke tests (all passing)
│
├── README.md                      # This file
├── requirements.txt
└── run_all.sh                     # One-shot pipeline runner
```

---

## Quickstart

### Prerequisites

- **Python 3.10+ must be installed on your computer** (ensure Python is added to your system PATH).
- **Internet connection** to crawl the live Made-in-China.com website.
- pip packages will be installed automatically by the setup scripts: `pandas numpy matplotlib seaborn reportlab requests beautifulsoup4`

### Install

```bash
cd slooze-mic-challenge
pip install -r requirements.txt
```

### Run the full pipeline (3 steps)

```bash
# Step 1 — Crawl Made-in-China.com (973 records, ~3 minutes)
python -m mic_crawler.main --keywords-per-category 5 --output data/processed/products.csv

# Step 2 — Run EDA pipeline (12 charts + insights.json, ~5 seconds)
python -m eda.eda_pipeline

# Step 3 — Generate PDF report (19 pages, ~3 seconds)
python -m report.generate_report
```

Or run the automated end-to-end pipeline (which automatically installs requirements and runs all steps):

**For Windows:**
```powershell
.\run_all.bat
```

**For Linux / macOS:**
```bash
chmod +x run_all.sh
./run_all.sh
```

### Crawler CLI options

```bash
python -m mic_crawler.main --help

# Options:
#   --output PATH                  Output CSV path (default: ../data/processed/products.csv)
#   --keywords-per-category N      Keywords per category (default: 3, max: 5)
#   --delay SECONDS                Delay between requests (default: 2.0)
#   --verbose, -v                  Enable DEBUG logging
```

---

## Crawler Architecture

The crawler is split into 5 focused modules, each with a single responsibility:

| Module | Responsibility |
|---|---|
| `config.py` | Categories, keywords, schema, settings (dataclass) |
| `fetcher.py` | HTTP layer — UA rotation, retries, exponential backoff |
| `parser.py` | HTML → structured records via BeautifulSoup |
| `crawler.py` | Orchestrates fetch + parse across categories |
| `main.py` | CLI entry point with argparse |

This separation makes the code easy to test, modify, and extend. For example, swapping BeautifulSoup for `lxml` only requires editing `parser.py`. Adding pagination only requires editing `crawler.py`.

### Politeness features

- **User-Agent rotation** across 3 realistic Chrome/Safari UA strings
- **Configurable delay** between requests (default: 2 seconds)
- **Exponential backoff** on HTTP 429/503 (1s, 2s, 4s waits)
- **Redirect following** (MIC redirects from `/hot-china-products/X` to canonical URLs)
- **Timeout protection** (default: 20 seconds per request)
- **Content validation** (rejects responses < 5KB — likely error pages)

---

## Dataset Schema

Every record in `data/processed/products.csv` has these 23 fields:

| Field | Description |
|---|---|
| `product_id` | Stable ID extracted from MIC product URL |
| `product_name` | Full product title (truncated to 300 chars) |
| `category` | One of 4 product categories |
| `subcategory` | Keyword-derived (e.g., "Led Strip") |
| `keyword_searched` | The seed keyword that surfaced this listing |
| `price_usd_min` | Minimum unit price in USD |
| `price_usd_max` | Maximum unit price in USD |
| `price_inr` | Average price converted to INR (at ₹83.5/$) |
| `moq` | Minimum Order Quantity |
| `unit` | Unit of measure (Piece, Meter, Kg, Set, etc.) |
| `supplier_name` | Supplier company name |
| `supplier_province` | Chinese province (Guangdong, Jiangsu, etc.) |
| `supplier_country` | Always "China" |
| `supplier_business_type` | Manufacturer/Factory, Trading Company, etc. |
| `supplier_member_tier` | Diamond Member, Gold Member, etc. |
| `supplier_audited` | Boolean — Audited Supplier status |
| `supplier_rating` | Rating 0-5 (NULL if not exposed) |
| `supplier_tags` | Pipe-separated quality tags ("Fast Dispatch\|On-time Delivery") |
| `has_video` | Boolean |
| `has_image` | Boolean |
| `image_url` | First product image URL |
| `source_url` | Direct product page URL on made-in-china.com |
| `scraped_at` | ISO timestamp |

---

## Headline Findings (from real scraped data)

| Finding | Value |
|---|---|
| Total real listings crawled | 973 (20 keywords × 2 pages, deduplicated) |
| Unique suppliers | 407 (Chinese) |
| Provinces represented | 18 (Guangdong leads with 215) |
| Price range | ₹0.08 (Packaging) to ₹10.4 crore (Industrial Machinery) |
| Records with prices | 965 / 973 (99.2%) |
| Records with ratings | 593 / 973 (60.9%) |
| Audited suppliers | 956 / 973 (98.3%) |
| Member tiers | 475 Diamond Member, 125 Gold Member |
| Top supplier province | Guangdong (215 listings, 35.8%) |
| Top 5 provinces' share | 82% (Guangdong + Shandong + Jiangsu + Zhejiang + Fujian) |
| Total min deal value | ₹2.32 billion (price × MOQ summed) |
| Top min deal value category | Industrial Machinery (₹2.10B, 90.5%) |
| Image coverage | 100% |
| Video coverage | 100% |

See the full [PDF report](report/MadeInChina_EDA_Report.pdf) for the complete 19-page analysis.

---

## EDA Visualizations

| # | Chart | What it shows |
|---|---|---|
| 1 | Category distribution | Listings per category (150 each — balanced design) |
| 2 | Price distribution by category | Log-scale violin plots showing within-category spread |
| 3 | Price vs MOQ scatter | Log-log scatter showing the volume-discount pattern |
| 4 | Top supplier provinces | Bar chart of Chinese industrial clusters |
| 5 | Province × Category heatmap | Regional specialization matrix |
| 6 | Rating distribution + audit status | Histogram + pie chart of verification |
| 7 | Member tier breakdown | Diamond vs Gold Member counts |
| 8 | Supplier quality tags | Top tags ("Fast Dispatch", "On-time Delivery") |
| 9 | Price by province | Box plots showing regional pricing power |
| 10 | Minimum deal value by category | Total + average min deal size (price × MOQ) |
| 11 | Top product keywords (NLP) | Top 20 terms from product name tokenization |
| 12 | Name length vs price | Marketing effort signal (correlation ≈ 0) |

---

## Testing

```bash
python tests/test_smoke.py
# ✓ All 12 smoke tests passed
```

Tests verify: dataset exists, has expected columns, reasonable row count, valid price range, 4 categories present, charts generated, PDF exists, real Chinese province data populated, audit verification data captured, member tiers populated.

---

## Extending This Project

- **Add pagination**: Modify `crawler.py` to fetch pages 2-N for each keyword (add `?page=N` to URL). Would yield 3,000+ records per crawl.
- **Crawl detail pages**: Add a second-pass crawler that visits each `source_url` to extract full description, specifications, response rate, years active.
- **Add time-series**: Crawl weekly, persist snapshots with `scraped_at` timestamps, add trend analysis.
- **Build a dashboard**: The `eda_insights.json` file is structured for direct consumption by Apache Superset, Metabase, or a Next.js dashboard.
- **Add new categories**: Edit `mic_crawler/config.py` → `CATEGORIES` dict, then re-run.

---

## Built With

- **Python 3.10+** — runtime
- **requests + BeautifulSoup4** — HTTP fetching and HTML parsing
- **pandas + numpy** — data manipulation
- **matplotlib + seaborn** — visualization
- **ReportLab** — PDF generation
- **Liberation Sans / Mono** — embedded fonts

---

## License & Submission

Submitted to Slooze (careers@slooze.xyz) as part of the data engineering recruitment process. © Slooze. All Rights Reserved.
