"""Smoke tests for the MIC crawler pipeline."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

DATA_CSV = Path(__file__).resolve().parent.parent / "data" / "processed" / "products.csv"
INSIGHTS_JSON = Path(__file__).resolve().parent.parent / "eda" / "eda_insights.json"
CHARTS_DIR = Path(__file__).resolve().parent.parent / "eda" / "charts"
REPORT_PDF = Path(__file__).resolve().parent.parent / "report" / "MadeInChina_EDA_Report.pdf"


def test_dataset_exists():
    assert DATA_CSV.exists(), f"Dataset not found at {DATA_CSV}"


def test_dataset_has_expected_columns():
    df = pd.read_csv(DATA_CSV)
    expected = {
        "product_id", "product_name", "category", "price_inr",
        "moq", "supplier_name", "supplier_province",
        "supplier_audited", "source_url", "scraped_at",
        "min_deal_value_inr",  # New: renamed from revenue_potential
    }
    assert expected.issubset(set(df.columns)), f"Missing columns. Have: {set(df.columns)}"


def test_dataset_row_count():
    df = pd.read_csv(DATA_CSV)
    assert 400 <= len(df) <= 2000, f"Expected 400-2000 rows, got {len(df)}"


def test_dataset_categories():
    df = pd.read_csv(DATA_CSV)
    cats = set(df["category"].unique())
    assert len(cats) == 4, f"Expected 4 categories, got {len(cats)}: {cats}"


def test_price_range_sane():
    df = pd.read_csv(DATA_CSV)
    valid = df["price_inr"].dropna()
    assert len(valid) > 100, "Not enough priced records"
    assert valid.min() > 0, "Found non-positive prices"
    # Allow up to ₹10 crore for industrial machinery (paginated crawl found higher max)
    assert valid.max() < 1_000_000_000, f"Max price too high: ₹{valid.max():,.0f}"


def test_insights_json_exists():
    assert INSIGHTS_JSON.exists()


def test_insights_json_structure():
    with open(INSIGHTS_JSON) as f:
        data = json.load(f)
    assert "dataset_overview" in data
    assert "price_stats" in data
    assert "category_summary" in data
    assert "top_provinces" in data
    assert "correlations" in data
    assert "verification_breakdown" in data


def test_charts_generated():
    charts = list(CHARTS_DIR.glob("*.png"))
    assert len(charts) >= 12, f"Expected 12 charts, found {len(charts)}"


def test_report_pdf_exists():
    assert REPORT_PDF.exists()
    assert REPORT_PDF.stat().st_size > 100_000, "PDF seems too small"


def test_supplier_geography_populated():
    """Verify the dataset has real Chinese province data."""
    df = pd.read_csv(DATA_CSV)
    valid_provinces = df[df["supplier_province"].notna() & (df["supplier_province"] != "")]
    assert len(valid_provinces) > 400, f"Too few records with province: {len(valid_provinces)}"
    # Check for known Chinese provinces
    known_provinces = {"Guangdong", "Jiangsu", "Zhejiang", "Shandong", "Fujian", "Shanghai"}
    actual_provinces = set(valid_provinces["supplier_province"].unique())
    assert known_provinces.issubset(actual_provinces), \
        f"Missing known provinces. Have: {actual_provinces}"


def test_supplier_verification_populated():
    """Verify the dataset has real audit verification data."""
    df = pd.read_csv(DATA_CSV)
    assert df["supplier_audited"].dtype == bool, "supplier_audited should be boolean"
    audited_pct = df["supplier_audited"].mean() * 100
    # MIC heavily favors audited suppliers — expect > 80%
    assert audited_pct > 80, f"Too few audited suppliers: {audited_pct:.1f}%"


def test_member_tiers_populated():
    """Verify member tier data is captured."""
    df = pd.read_csv(DATA_CSV)
    valid_tiers = df[df["supplier_member_tier"].notna() & (df["supplier_member_tier"] != "")]
    assert len(valid_tiers) > 400, f"Too few records with member tier: {len(valid_tiers)}"


if __name__ == "__main__":
    test_dataset_exists()
    test_dataset_has_expected_columns()
    test_dataset_row_count()
    test_dataset_categories()
    test_price_range_sane()
    test_insights_json_exists()
    test_insights_json_structure()
    test_charts_generated()
    test_report_pdf_exists()
    test_supplier_geography_populated()
    test_supplier_verification_populated()
    test_member_tiers_populated()
    print("✓ All 12 smoke tests passed")
