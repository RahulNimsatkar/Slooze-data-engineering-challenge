#!/usr/bin/env bash
# One-shot pipeline runner for the Made-in-China.com crawler + EDA.
# Usage: ./run_all.sh
set -e

cd "$(dirname "$0")"

echo "============================================================"
echo "  MADE-IN-CHINA.COM CRAWLER + EDA PIPELINE"
echo "============================================================"
echo ""

echo "[1/4] Installing requirements..."
python -m pip install -r requirements.txt
echo ""

echo "[2/4] Crawling Made-in-China.com (600 records, ~90 sec)..."
python -m mic_crawler.main \
    --keywords-per-category 5 \
    --delay 2.0 \
    --output data/processed/products.csv
echo ""

echo "[3/4] Running EDA pipeline (12 charts + insights.json)..."
python -X utf8 -m eda.eda_pipeline
echo ""

echo "[4/4] Generating PDF report (19 pages)..."
python -X utf8 -m report.generate_report
echo ""

echo "============================================================"
echo "  PIPELINE COMPLETE"
echo "============================================================"
echo "  Dataset:  data/processed/products.csv (600 rows × 23 cols)"
echo "  Charts:   eda/charts/ (12 PNGs)"
echo "  Insights: eda/eda_insights.json"
echo "  Report:   report/MadeInChina_EDA_Report.pdf (19 pages)"
echo "============================================================"
